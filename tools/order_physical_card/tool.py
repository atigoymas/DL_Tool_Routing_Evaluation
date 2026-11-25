"""
order_physical_card (label 43)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards,card_deliveries
Status:     done
"""

NAME = 'order_physical_card'
LABEL = 43
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with ordering a physical card.'


from tools.common import TODAY, add_days, audit, order_card


def prompt(db, customer_id, message):
    return f"Order a new physical card? It's free and should arrive by {add_days(TODAY, 5)}."


def run(db, customer_id, message):
    new = order_card(db, customer_id, "physical")
    audit(db, customer_id, NAME, "order_physical_card", new["id"])
    db.commit()
    return (f"Done. Your new card ending {new['last4']} should arrive by {new['estimated_delivery']}. "
            "Activate it when it arrives.")
