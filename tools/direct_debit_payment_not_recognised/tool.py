"""
direct_debit_payment_not_recognised (label 28)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     direct_debits,disputes
Status:     done
"""

NAME = 'direct_debit_payment_not_recognised'
LABEL = 28
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with a direct debit payment that the user does not recognize.'


from tools.common import Decline, audit, day, existing_dispute, money, open_dispute, pick


def _debit(db, customer_id, message):
    rows = db.execute(
        """SELECT d.* FROM direct_debits d JOIN accounts a ON a.id = d.account_id
           WHERE a.customer_id = ? AND d.status IN ('collected', 'pending') ORDER BY d.mandate_set_up, d.created_at DESC""",
        (customer_id,),
    ).fetchall()
    unauthorised = [d for d in rows if not d["mandate_set_up"]]
    return pick(rows, message, ["merchant"]) or (unauthorised[0] if len(unauthorised) == 1 else None)


def prompt(db, customer_id, message):
    d = _debit(db, customer_id, message)
    if d is None:
        return Decline("I couldn't find a direct debit matching that. Tell me the name as it appears on your statement.")
    if existing_dispute(db, customer_id, [d["id"]]):
        return Decline(f"You've already claimed the {d['merchant']} direct debit; we're looking into it.")
    return (f"Cancel the {d['merchant']} direct debit ({money(d['amount_minor'], d['currency'])} on {day(d['created_at'])}) "
            "and claim it back under the Direct Debit Guarantee?")


def run(db, customer_id, message):
    d = _debit(db, customer_id, message)
    if d is None:
        return "I couldn't find that direct debit, so nothing was changed."
    db.execute("UPDATE direct_debits SET status = 'cancelled' WHERE id = ?", (d["id"],))
    dispute = open_dispute(db, customer_id, "direct_debit", d["id"], "unrecognised")
    audit(db, customer_id, NAME, "cancel_direct_debit_and_claim", dispute)
    db.commit()
    return (f"Done. The {d['merchant']} direct debit is cancelled and claim {dispute} is open. "
            f"Under the Direct Debit Guarantee you'll get {money(d['amount_minor'], d['currency'])} back within 10 working days.")
