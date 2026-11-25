"""
get_disposable_virtual_card (label 37)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards
Status:     done
"""

NAME = 'get_disposable_virtual_card'
LABEL = 37
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with getting a disposable virtual card.'


from tools.common import Decline, audit, customer_cards, order_card

DAILY_LIMIT = 5


def prompt(db, customer_id, message):
    if len(customer_cards(db, customer_id, "type = 'disposable' AND status = 'active'")) >= DAILY_LIMIT:
        return Decline(f"You already have {DAILY_LIMIT} disposable cards, the daily limit. Try again tomorrow.")
    return "Create a disposable virtual card? It's free, works for one online payment, and then its details change."


def run(db, customer_id, message):
    new = order_card(db, customer_id, "disposable")
    audit(db, customer_id, NAME, "create_disposable_card", new["id"])
    db.commit()
    return f"Done. Your disposable card ending {new['last4']} is ready in the app."
