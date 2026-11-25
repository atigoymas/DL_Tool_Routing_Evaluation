"""
change_pin (label 21)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards
Status:     done
"""

NAME = 'change_pin'
LABEL = 21
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with changing a card PIN.'


import re

from tools.common import Decline, audit, find_card


def _new_pin(message):
    match = re.search(r"pin(?: number)?(?: to| as)? (\d{4})(?!\d)", message, re.IGNORECASE)
    return match.group(1) if match else None


def _card(db, customer_id, message):
    return find_card(db, customer_id, message, "type = 'physical' AND status IN ('active', 'frozen') AND pin IS NOT NULL")


def prompt(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return Decline("You don't have an active physical card with a PIN.")
    if _new_pin(message) is None:
        return Decline("Tell me the new 4-digit PIN, for example \"change my PIN to 1234\". Never share your current PIN.")
    return f"Change the PIN for your card ending {card['last4']}? The new PIN works straight away for chip and ATM payments."


def run(db, customer_id, message):
    card, pin = _card(db, customer_id, message), _new_pin(message)
    if card is None or pin is None:
        return "I couldn't change your PIN. Please try again with the new 4-digit PIN."
    db.execute("UPDATE cards SET pin = ?, pin_attempts_left = 3 WHERE id = ? AND customer_id = ?", (pin, card["id"], customer_id))
    audit(db, customer_id, NAME, "change_pin", card["id"])  # never log the PIN itself
    db.commit()
    return f"Done. The PIN for your card ending {card['last4']} has been changed."
