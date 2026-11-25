"""
lost_or_stolen_card (label 41)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards
Status:     done
"""

NAME = 'lost_or_stolen_card'
LABEL = 41
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a card has been lost or stolen.'

from tools.common import audit


def _active_physical_card(db, customer_id):
    return db.execute(
        "SELECT id, last4 FROM cards WHERE customer_id = ? AND type = 'physical' AND status = 'active' LIMIT 1",
        (customer_id,),
    ).fetchone()


def prompt(db, customer_id, message):
    card = _active_physical_card(db, customer_id)
    return f"Freeze your card ending {card['last4']}? You can unfreeze it if you find it." if card else None


def run(db, customer_id, message):
    card = _active_physical_card(db, customer_id)
    if card is None:
        return "There's no active card to freeze."
    db.execute("UPDATE cards SET status = 'frozen' WHERE id = ? AND customer_id = ?", (card["id"], customer_id))
    audit(db, customer_id, NAME, "freeze_card", card["id"])
    db.commit()
    return f"Done. Your card ending {card['last4']} is frozen, so nobody can use it."
