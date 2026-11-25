"""
card_linking (label 13)

Area:       Cards, Payments & ATM
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     cards
Status:     done
"""

NAME = 'card_linking'
LABEL = 13
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with linking or connecting a card to an account.'


from tools.common import Decline, audit, find_card, primary_account


def _plan(db, customer_id, message):
    card = find_card(db, customer_id, message, "status NOT IN ('terminated', 'blocked', 'expired')")
    return card, primary_account(db, customer_id)


def prompt(db, customer_id, message):
    card, account = _plan(db, customer_id, message)
    if card is None:
        return Decline("I can't find a card to link. Tell me the last 4 digits of the card.")
    if card["account_id"] == account["id"]:
        return Decline(f"Your card ending {card['last4']} is already linked to your {account['currency']} account.")
    return f"Link your card ending {card['last4']} to your {account['currency']} account? Payments will then come from that account."


def run(db, customer_id, message):
    card, account = _plan(db, customer_id, message)
    if card is None:
        return "I couldn't find that card, so nothing was changed."
    db.execute("UPDATE cards SET account_id = ? WHERE id = ? AND customer_id = ?", (account["id"], card["id"], customer_id))
    audit(db, customer_id, NAME, "link_card", f"{card['id']}->{account['id']}")
    db.commit()
    return f"Done. Your card ending {card['last4']} is now linked to your {account['currency']} account."
