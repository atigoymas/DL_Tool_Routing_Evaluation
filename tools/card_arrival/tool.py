"""
card_arrival (label 11)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     card_deliveries
Status:     done
"""

NAME = 'card_arrival'
LABEL = 11
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with the status or arrival of a card that has been ordered.'

from tools.common import money  # noqa: F401  (handy for amounts)


def lookup(db, customer_id, message):
    rows = db.execute(
        """SELECT c.last4, c.status, d.status AS delivery, d.carrier, d.tracking_number,
                  d.estimated_delivery, d.delivered_at
           FROM cards c JOIN card_deliveries d ON d.card_id = c.id
           WHERE c.customer_id = ? ORDER BY d.ordered_at DESC""",
        (customer_id,),
    ).fetchall()
    if not rows:
        return "I can't see any card deliveries on your account."

    lines = []
    for r in rows:
        if r["delivery"] == "delivered" and r["status"] == "inactive":
            lines.append(
                f"Your card ending {r['last4']} was marked as delivered by {r['carrier']} on "
                f"{r['delivered_at'][:10]} but hasn't been activated. If you never received it, "
                f"it may have been lost in the post. Ask me to block it and I'll order a replacement."
            )
        elif r["delivery"] in ("processing", "shipped"):
            lines.append(
                f"Your card ending {r['last4']} is on its way with {r['carrier']} "
                f"(tracking {r['tracking_number']}), expected by {r['estimated_delivery']}."
            )
    return "\n\n".join(lines) or "All your cards have been delivered and activated."
