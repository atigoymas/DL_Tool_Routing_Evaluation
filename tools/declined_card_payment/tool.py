"""
declined_card_payment (label 25)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     card_payments,cards
Status:     done
"""

NAME = 'declined_card_payment'
LABEL = 25
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a card payment has been declined.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.status = 'declined' ORDER BY p.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your recent card payments were declined."
    chosen = [p for p in [pick(rows, message, ["merchant"])] if p] or rows
    return "\n".join(
        f"Your payment of {money(p['amount_minor'], p['currency'])} to {p['merchant']} on {day(p['created_at'])} "
        f"with your card ending {p['last4']} was declined: {p['decline_reason']}."
        for p in chosen
    )
