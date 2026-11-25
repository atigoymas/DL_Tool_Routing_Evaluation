"""
getting_spare_card (label 39)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards,card_deliveries,fees
Status:     done
"""

NAME = 'getting_spare_card'
LABEL = 39
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with getting an additional card for the same account.'


from tools.common import TODAY, add_days, audit, money, new_id, order_card, primary_account


def _fee(db):
    return db.execute("SELECT fixed_minor FROM fees WHERE code = 'spare_card'").fetchone()[0]


def prompt(db, customer_id, message):
    return (f"Order a spare physical card for the same account? It costs {money(_fee(db), 'GBP')} "
            f"and should arrive by {add_days(TODAY, 5)}.")


def run(db, customer_id, message):
    fee = _fee(db)
    account = primary_account(db, customer_id)
    new = order_card(db, customer_id, "physical", spare=True)
    db.execute("UPDATE accounts SET balance_minor = balance_minor - ? WHERE id = ?", (fee, account["id"]))
    db.execute(
        "INSERT INTO statement_charges VALUES (?, ?, 'Spare card fee', ?, 'GBP', 'spare_card', 'card', ?, ?)",
        (new_id("charge"), account["id"], fee, new["id"], f"{TODAY}T09:00:00Z"),
    )
    audit(db, customer_id, NAME, "order_spare_card", new["id"])
    db.commit()
    return (f"Done. Your spare card ending {new['last4']} should arrive by {new['estimated_delivery']}. "
            f"The {money(fee, 'GBP')} fee has been taken from your account.")
