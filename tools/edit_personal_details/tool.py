"""
edit_personal_details (label 30)

Area:       Core Banking & Accounts
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     customers
Status:     done
"""

NAME = 'edit_personal_details'
LABEL = 30
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with changing personal details on the account.'


import re

from tools.common import Decline, audit

PATTERNS = {
    "address": r"address (?:to|is now|is) (.+)",
    "phone": r"(?:phone|number) (?:number )?(?:to|is now|is) (\+?[\d ]{7,})",
}


def _change(message):
    for field, pattern in PATTERNS.items():
        match = re.search(pattern, message, re.IGNORECASE)
        if match:
            return field, match.group(1).strip().rstrip(".")
    return None, None


def prompt(db, customer_id, message):
    field, value = _change(message)
    if field is None:
        return Decline(
            "I can update your address or phone number. Tell me the new details, for example "
            "\"change my address to 5 New Road, London\". Changing your legal name needs a new identity check."
        )
    current = db.execute(f"SELECT {field} FROM customers WHERE id = ?", (customer_id,)).fetchone()[0]
    return f"Change your {field} from \"{current}\" to \"{value}\"?"


def run(db, customer_id, message):
    field, value = _change(message)
    if field is None:
        return "I couldn't find the new details in your message, so nothing was changed."
    db.execute(f"UPDATE customers SET {field} = ? WHERE id = ?", (value, customer_id))
    audit(db, customer_id, NAME, f"update_{field}", value)
    db.commit()
    return f"Done. Your {field} is now {value}."
