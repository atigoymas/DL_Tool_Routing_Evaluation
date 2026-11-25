"""
card_not_working (label 14)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     cards,card_payments
Status:     done
"""

NAME = 'card_not_working'
LABEL = 14
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a card is not working during normal use.'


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
    for card in customer_cards(db, customer_id, "status != 'terminated'"):
        problems = _problems(card)
        if problems:
            lines.append(f"Your card ending {card['last4']}: " + " ".join(problems))
        decline = _last_decline(db, card["id"])
        if decline:
            lines.append(f"Its last declined payment was {money(decline['amount_minor'], decline['currency'])} at "
                         f"{decline['merchant']} on {day(decline['created_at'])}: {decline['decline_reason']}.")
    if not lines:
        return ("Your cards look fine: none are frozen, blocked or expired. If a payment still fails, "
                "tell me which one and I'll check why it was declined.")
    return "\n".join(lines)
