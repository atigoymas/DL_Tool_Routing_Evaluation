"""
contactless_not_working (label 23)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards,card_payments
Status:     done
"""

NAME = 'contactless_not_working'
LABEL = 23
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when contactless payments are not working.'


from tools.common import Decline, audit, find_card


def _card(db, customer_id, message):
    return find_card(db, customer_id, message, "type = 'physical' AND status = 'active' AND contactless_enabled = 0")


def prompt(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return Decline("Contactless is already on for your cards. It can still fail for payments over GBP 100, "
                       "or after several contactless payments in a row; paying once with chip and PIN resets this.")
    return f"Contactless is turned off on your card ending {card['last4']}. Turn it on?"


def run(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return "Contactless is already on."
    db.execute("UPDATE cards SET contactless_enabled = 1 WHERE id = ? AND customer_id = ?", (card["id"], customer_id))
    audit(db, customer_id, NAME, "enable_contactless", card["id"])
    db.commit()
    return f"Done. Contactless is on for your card ending {card['last4']}. Payments up to GBP 100 will work."
