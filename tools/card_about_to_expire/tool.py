"""
card_about_to_expire (label 9)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards
Status:     done
"""

NAME = 'card_about_to_expire'
LABEL = 9
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about a card that is approaching its expiration date.'


from tools.common import Decline, audit, customer_cards, order_card

EXPIRY_WINDOW = "2027-01"  # cards expiring within about two months of the demo date


def _expiring(db, customer_id):
    cards = customer_cards(
        db, customer_id,
        "type = 'physical' AND status IN ('active', 'frozen') AND expiry <= ? "
        "AND NOT EXISTS (SELECT 1 FROM cards r WHERE r.replaces_card_id = cards.id)",
        (EXPIRY_WINDOW,),
    )
    return cards[0] if cards else None


def prompt(db, customer_id, message):
    card = _expiring(db, customer_id)
    if card is None:
        return Decline("None of your cards expire in the next two months. We send a replacement automatically "
                       "about a month before a card expires.")
    return (f"Your card ending {card['last4']} expires at the end of {card['expiry']}. Order a free replacement now? "
            "Your current card keeps working until it expires.")


def run(db, customer_id, message):
    card = _expiring(db, customer_id)
    if card is None:
        return "None of your cards need replacing yet."
    new = order_card(db, customer_id, "physical", replaces=card)
    audit(db, customer_id, NAME, "order_replacement", new["id"])
    db.commit()
    return (f"Done. Your replacement card ending {new['last4']} should arrive by {new['estimated_delivery']}. "
            f"Activate it when it arrives; your card ending {card['last4']} works until then.")
