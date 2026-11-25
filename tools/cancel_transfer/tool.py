"""
cancel_transfer (label 8)

Area:       Transfers, Deposits & FX
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     transfers
Status:     done
"""

NAME = 'cancel_transfer'
LABEL = 8
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with cancelling or stopping a transfer.'


from tools.common import Decline, audit, day, money, pick


def _outgoing(db, customer_id):
    return db.execute(
        """SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.direction = 'outgoing'
           ORDER BY t.status != 'pending', t.created_at DESC""",
        (customer_id,),
    ).fetchall()


def _transfer(db, customer_id, message):
    rows = _outgoing(db, customer_id)
    match = pick(rows, message, ["counterparty", "reference"])
    if match:
        return match
    pending = [t for t in rows if t["status"] == "pending"]
    return pending[0] if len(pending) == 1 else None


def prompt(db, customer_id, message):
    t = _transfer(db, customer_id, message)
    if t is None:
        pending = [r for r in _outgoing(db, customer_id) if r["status"] == "pending"]
        if not pending:
            return Decline("You don't have any pending transfers to cancel.")
        return Decline("Which transfer would you like to cancel? You have pending transfers to "
                       + ", ".join(f"{r['counterparty']} ({money(r['amount_minor'], r['currency'])})" for r in pending) + ".")
    if t["status"] != "pending":
        when = day(t["completed_at"] or t["created_at"])
        extra = " Ask the recipient to send the money back." if t["status"] == "completed" else ""
        return Decline(f"Your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} was "
                       f"{t['status']} on {when}, so it can't be cancelled.{extra}")
    return f"Cancel your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} (reference \"{t['reference']}\")?"


def run(db, customer_id, message):
    t = _transfer(db, customer_id, message)
    if t is None or t["status"] != "pending":
        return "That transfer can no longer be cancelled."
    db.execute("UPDATE transfers SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (t["id"],))
    audit(db, customer_id, NAME, "cancel_transfer", t["id"])
    db.commit()
    return f"Done. Your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} is cancelled and the money stays in your account."
