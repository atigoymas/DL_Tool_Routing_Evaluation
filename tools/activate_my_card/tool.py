"""
activate_my_card (label 0)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards,card_deliveries
Status:     done
"""

NAME = 'activate_my_card'
LABEL = 0
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with activating a new or replacement card.'


from tools.common import Decline, audit, customer_cards, find_card, set_card_status


def _card(db, customer_id, message):
    return find_card(db, customer_id, message, "status = 'inactive'")


def prompt(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        on_the_way = customer_cards(db, customer_id, "status = 'ordered'")
        if on_the_way:
            return Decline(f"Your card ending {on_the_way[0]['last4']} hasn't been delivered yet, so it can't be activated. "
                           "You can activate it as soon as it arrives.")
        return Decline("You don't have any cards waiting to be activated.")
    return f"Activate your card ending {card['last4']}? Only do this if the card is in your hands."


def run(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return "There's no card waiting to be activated."
    set_card_status(db, customer_id, card["id"], "active")
    audit(db, customer_id, NAME, "activate_card", card["id"])
    db.commit()
    return f"Done. Your card ending {card['last4']} is active and ready to use."
