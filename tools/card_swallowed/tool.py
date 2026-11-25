"""
card_swallowed (label 18)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     atm_withdrawals,cards
Status:     done
"""

NAME = 'card_swallowed'
LABEL = 18
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = "Help when an ATM has retained the user's card."


from tools.common import Decline, audit, day, find_card, order_card, set_card_status


def _card(db, customer_id, message):
    retained = db.execute(
        """SELECT c.*, w.created_at AS retained_at, a.name AS atm FROM atm_withdrawals w
           JOIN cards c ON c.id = w.card_id JOIN atm_locations a ON a.id = w.atm_id
           WHERE c.customer_id = ? AND w.status = 'card_retained' AND c.status NOT IN ('blocked', 'terminated')
           ORDER BY w.created_at DESC LIMIT 1""",
        (customer_id,),
    ).fetchone()
    return retained or find_card(db, customer_id, message, "type = 'physical' AND status IN ('active', 'frozen')")


def prompt(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return Decline("I can't find a physical card that an ATM could have kept.")
    where = f" (kept by the ATM at {card['atm']} on {day(card['retained_at'])})" if "atm" in card.keys() else ""
    return f"Block your card ending {card['last4']}{where} and order a free replacement?"


def run(db, customer_id, message):
    card = _card(db, customer_id, message)
    if card is None:
        return "I couldn't find that card, so nothing was changed."
    set_card_status(db, customer_id, card["id"], "blocked")
    new = order_card(db, customer_id, "physical", replaces=card)
    audit(db, customer_id, NAME, "block_and_replace", f"{card['id']}->{new['id']}")
    db.commit()
    return (f"Done. Your card ending {card['last4']} is blocked. Your new card ending {new['last4']} "
            f"should arrive by {new['estimated_delivery']}.")
