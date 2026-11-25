"""
transaction_charged_twice (label 63)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     card_payments,disputes
Status:     done
"""

NAME = 'transaction_charged_twice'
LABEL = 63
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when the same transaction appears to have been charged twice.'


from datetime import datetime

from tools.common import Decline, audit, day, existing_dispute, money, open_dispute, pick

WINDOW_SECONDS = 600


def _time(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))


def _duplicates(db, customer_id):
    rows = db.execute(
        """SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.status = 'completed' ORDER BY p.created_at""",
        (customer_id,),
    ).fetchall()
    pairs = []
    for i, first in enumerate(rows):
        for second in rows[i + 1:]:
            if (first["card_id"], first["merchant"], first["amount_minor"]) == (second["card_id"], second["merchant"], second["amount_minor"]) \
                    and (_time(second["created_at"]) - _time(first["created_at"])).total_seconds() <= WINDOW_SECONDS:
                pairs.append((first, second))
    return pairs


def _pair(db, customer_id, message):
    pairs = _duplicates(db, customer_id)
    match = pick([second for _, second in pairs], message, ["merchant"])
    for pair in pairs:
        if match is not None and pair[1]["id"] == match["id"]:
            return pair
    return pairs[0] if len(pairs) == 1 else None


def prompt(db, customer_id, message):
    pair = _pair(db, customer_id, message)
    if pair is None:
        return Decline("I can't see any duplicate charges. If one of the charges is pending, it's usually a "
                       "temporary authorisation that disappears within a few days.")
    first, second = pair
    if existing_dispute(db, customer_id, [first["id"], second["id"]]):
        return Decline(f"You've already disputed the duplicate charge at {second['merchant']}; we're looking into it.")
    return (f"You were charged {money(second['amount_minor'], second['currency'])} twice at {second['merchant']} on "
            f"{day(second['created_at'])} ({first['created_at'][11:19]} and {second['created_at'][11:19]}). "
            "Open a dispute to get the duplicate charge back?")


def run(db, customer_id, message):
    pair = _pair(db, customer_id, message)
    if pair is None:
        return "I couldn't find the duplicate charge, so no dispute was opened."
    second = pair[1]
    dispute = open_dispute(db, customer_id, "card_payment", second["id"], "duplicate")
    audit(db, customer_id, NAME, "open_duplicate_dispute", dispute)
    db.commit()
    return (f"Done. Dispute {dispute} is open for the duplicate {money(second['amount_minor'], second['currency'])} "
            f"charge at {second['merchant']}. We'll update you within 10 working days.")
