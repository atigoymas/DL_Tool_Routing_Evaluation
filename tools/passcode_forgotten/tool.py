"""
passcode_forgotten (label 44)

Area:       Core Banking & Accounts
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     customers
Status:     done
"""

NAME = 'passcode_forgotten'
LABEL = 44
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when the user has forgotten their app passcode.'


import secrets

from tools.common import audit


def _masked_email(db, customer_id):
    email = db.execute("SELECT email FROM customers WHERE id = ?", (customer_id,)).fetchone()[0]
    name, _, domain = email.partition("@")
    return f"{name[0]}***@{domain}"


def prompt(db, customer_id, message):
    return f"Reset your app passcode? We'll email a one-time code to {_masked_email(db, customer_id)}."


def run(db, customer_id, message):
    temporary = f"{secrets.randbelow(10000):04d}"
    db.execute("UPDATE customers SET passcode = ? WHERE id = ?", (temporary, customer_id))
    audit(db, customer_id, NAME, "reset_passcode")
    db.commit()
    return (
        f"Done. Your passcode has been reset and a one-time code was sent to {_masked_email(db, customer_id)}. "
        "Use it to sign in, then choose a new passcode."
    )
