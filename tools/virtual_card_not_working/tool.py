"""
virtual_card_not_working (label 72)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     cards,card_payments
Status:     done
"""

NAME = 'virtual_card_not_working'
LABEL = 72
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a virtual card is not working.'


from tools.common import TODAY, customer_cards, day, money

def _problems(card):
    problems = {
        "frozen": "is frozen. You can unfreeze it in the app.",
        "blocked": "is blocked and can't be used. Order a replacement.",
        "expired": "has expired.",
        "inactive": "hasn't been activated yet.",
        "ordered": "hasn't arrived yet.",
    }
    found = []
    if card["status"] in problems:
        found.append(problems[card["status"]])
    elif card["expiry"] < TODAY[:7]:
        found.append("has expired.")
    if card["pin"] is not None and card["pin_attempts_left"] == 0:
        found.append("Its PIN is blocked after 3 wrong attempts; you can unblock it in the app.")
    if card["type"] == "physical" and card["status"] == "active" and not card["contactless_enabled"]:
        found.append("Contactless is turned off.")
    return found


def _last_decline(db, card_id):
    return db.execute(
        "SELECT * FROM card_payments WHERE card_id = ? AND status = 'declined' ORDER BY created_at DESC LIMIT 1",
        (card_id,),
    ).fetchone()


def lookup(db, customer_id, message):
    lines = []
    for card in customer_cards(db, customer_id, "type IN ('virtual', 'disposable') AND status != 'terminated'"):
        problems = _problems(card)
        if problems:
            lines.append(f"Your virtual card ending {card['last4']} " + " ".join(problems))
            decline = _last_decline(db, card["id"])
            if decline:
                lines.append(f"That's why your {money(decline['amount_minor'], decline['currency'])} payment to "
                             f"{decline['merchant']} on {day(decline['created_at'])} was declined.")
    if not lines:
        return ("Your virtual cards are active. They work online, and in shops only through Apple Pay or Google Pay.")
    return "\n".join(lines)
