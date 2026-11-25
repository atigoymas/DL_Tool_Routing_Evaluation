"""
card_delivery_estimate (label 12)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     card_deliveries
Status:     done
"""

NAME = 'card_delivery_estimate'
LABEL = 12
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about how long card delivery is expected to take.'


def lookup(db, customer_id, message):
    rows = db.execute(
        """SELECT c.last4, d.status, d.carrier, d.estimated_delivery FROM card_deliveries d
           JOIN cards c ON c.id = d.card_id
           WHERE c.customer_id = ? AND d.status IN ('processing', 'shipped') ORDER BY d.ordered_at DESC""",
        (customer_id,),
    ).fetchall()
    if not rows:
        return None
    return "\n".join(
        f"Your card ending {r['last4']} is {'being prepared' if r['status'] == 'processing' else 'on its way'} "
        f"with {r['carrier']} and should arrive by {r['estimated_delivery']}."
        for r in rows
    )
