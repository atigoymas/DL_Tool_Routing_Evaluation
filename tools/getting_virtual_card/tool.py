"""
getting_virtual_card (label 40)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards
Status:     done
"""

NAME = 'getting_virtual_card'
LABEL = 40
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with getting a virtual card.'


from tools.common import audit, order_card


def prompt(db, customer_id, message):
    return "Create a free virtual card for online payments and mobile wallets?"


def run(db, customer_id, message):
    new = order_card(db, customer_id, "virtual")
    audit(db, customer_id, NAME, "create_virtual_card", new["id"])
    db.commit()
    return f"Done. Your virtual card ending {new['last4']} is ready to use in the app."
