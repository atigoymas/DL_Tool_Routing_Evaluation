"""
verify_top_up (label 71)

Area:       Transfers, Deposits & FX
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     top_ups
Status:     done
"""

NAME = 'verify_top_up'
LABEL = 71
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with verifying a top-up or the card used to top up.'


import re

from tools.common import Decline, audit, money


def _waiting(db, customer_id):
    return db.execute(
        """SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.status = 'awaiting_verification' ORDER BY t.created_at DESC LIMIT 1""",
        (customer_id,),
    ).fetchone()


def _code(message):
    match = re.search(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9]*\d)([A-Za-z0-9]{4})(?![A-Za-z0-9])", message)
    return match.group(1).upper() if match else None


def prompt(db, customer_id, message):
    top_up = _waiting(db, customer_id)
    if top_up is None:
        return Decline("You don't have any top-ups waiting for verification.")
    code = _code(message)
    if code is None:
        return Decline(f"Enter the 4-character code from your card statement to verify the top-up of "
                       f"{money(top_up['amount_minor'], top_up['currency'])} from {top_up['source']}, e.g. \"my code is AB12\".")
    return f"Verify your top-up of {money(top_up['amount_minor'], top_up['currency'])} from {top_up['source']} with code {code}?"


def run(db, customer_id, message):
    top_up = _waiting(db, customer_id)
    if top_up is None:
        return "There's no top-up waiting for verification."
    if _code(message) != top_up["verification_code"]:
        audit(db, customer_id, NAME, "verify_top_up_failed", top_up["id"])
        db.commit()
        return "That code doesn't match the one on your card statement, so the top-up wasn't verified."
    db.execute("UPDATE top_ups SET status = 'completed' WHERE id = ?", (top_up["id"],))
    db.execute("UPDATE accounts SET balance_minor = balance_minor + ? WHERE id = ?", (top_up["amount_minor"], top_up["account_id"]))
    audit(db, customer_id, NAME, "verify_top_up", top_up["id"])
    db.commit()
    return f"Done. Your card is verified and {money(top_up['amount_minor'], top_up['currency'])} has been added to your balance."
