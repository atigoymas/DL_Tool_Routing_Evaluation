"""
pin_blocked (label 49)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards
Status:     done
"""

NAME = 'pin_blocked'
LABEL = 49
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a card PIN has been blocked.'


from tools.common import Decline, audit, find_card


def _card(db, customer_id, message):
    return find_card(db, customer_id, message, "pin IS NOT NULL AND pin_attempts_left = 0 AND status IN ('active', 'frozen')")


def prompt(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return Decline("Your PIN isn't blocked. If you've forgotten it, you can change it in the app.")
    return (f"Unblock the PIN on your card ending {card['last4']}? "
            "Then use the card once at any ATM with your current PIN to finish.")


def run(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return "Your PIN isn't blocked."
    db.execute("UPDATE cards SET pin_attempts_left = 3 WHERE id = ? AND customer_id = ?", (card["id"], customer_id))
    audit(db, customer_id, NAME, "unblock_pin", card["id"])
    db.commit()
    return f"Done. The PIN on your card ending {card['last4']} is unblocked."
