"""
compromised_card (label 22)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards,fraud_reports
Status:     done
"""

NAME = 'compromised_card'
LABEL = 22
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when card details may have been compromised or used by someone else.'


from tools.common import Decline, audit, find_card, order_card, set_card_status


def _card(db, customer_id, message):
    return find_card(db, customer_id, message, "status IN ('active', 'frozen') AND type != 'disposable'")


def prompt(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return Decline("You don't have an active card to block.")
    return (f"Block your card ending {card['last4']} and order a free replacement with new details? "
            "Any payments you don't recognise can then be reported as fraud.")


def run(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return "You don't have an active card to block."
    set_card_status(db, customer_id, card["id"], "blocked")
    new = order_card(db, customer_id, "physical" if card["type"] == "physical" else "virtual", replaces=card)
    audit(db, customer_id, NAME, "block_and_replace", f"{card['id']}->{new['id']}")
    db.commit()
    arrival = f" It should arrive by {new['estimated_delivery']}." if new["estimated_delivery"] else " It's ready in the app."
    return f"Done. Your card ending {card['last4']} is blocked. Your new card ends in {new['last4']}.{arrival}"
