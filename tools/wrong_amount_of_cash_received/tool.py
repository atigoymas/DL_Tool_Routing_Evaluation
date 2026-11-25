"""
wrong_amount_of_cash_received (label 75)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     atm_withdrawals,disputes
Status:     done
"""

NAME = 'wrong_amount_of_cash_received'
LABEL = 75
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when an ATM dispensed a different amount of cash than requested.'


from tools.common import Decline, audit, day, existing_dispute, money, open_dispute, pick


def _withdrawal(db, customer_id, message):
    rows = db.execute("""SELECT w.*, c.last4, a.name AS atm, a.city, a.country FROM atm_withdrawals w
           JOIN cards c ON c.id = w.card_id JOIN atm_locations a ON a.id = w.atm_id
           WHERE c.customer_id = ? AND w.status = 'completed' AND w.dispensed_minor < w.requested_minor ORDER BY w.created_at DESC""", (customer_id,)).fetchall()
    return pick(rows, message, ["atm", "city"]) or (rows[0] if len(rows) == 1 else None)


def prompt(db, customer_id, message):
    w = _withdrawal(db, customer_id, message)
    if w is None:
        return Decline("I can't see a withdrawal where the ATM gave you less cash than you asked for. Tell me where it happened.")
    if existing_dispute(db, customer_id, [w["id"]]):
        return Decline("You've already raised a claim for that withdrawal; we're looking into it.")
    missing = w["requested_minor"] - w["dispensed_minor"]
    return (f"The ATM at {w['atm']}, {w['city']} gave you {money(w['dispensed_minor'], w['atm_currency'])} on "
            f"{day(w['created_at'])}, but {money(w['requested_minor'], w['atm_currency'])} was taken. "
            f"Raise a claim for the missing {money(missing, w['atm_currency'])}?")


def run(db, customer_id, message):
    w = _withdrawal(db, customer_id, message)
    if w is None:
        return "I couldn't find that withdrawal, so no claim was raised."
    dispute = open_dispute(db, customer_id, "atm_withdrawal", w["id"], "wrong_amount")
    audit(db, customer_id, NAME, "open_cash_claim", dispute)
    db.commit()
    missing = w["requested_minor"] - w["dispensed_minor"]
    return (f"Done. Claim {dispute} is open for the missing {money(missing, w['atm_currency'])}. "
            "The ATM operator checks its cash count, which usually takes up to 10 working days.")
