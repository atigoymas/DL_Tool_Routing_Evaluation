"""
pending_card_payment (label 45)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     card_payments
Status:     done
"""

NAME = 'pending_card_payment'
LABEL = 45
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about a card payment that is still pending.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.status = 'pending' ORDER BY p.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "You don't have any pending card payments."
    chosen = [p for p in [pick(rows, message, ["merchant"])] if p] or rows
    return "\n".join(
        f"Your payment of {money(p['amount_minor'], p['currency'])} to {p['merchant']} from {day(p['created_at'])} is "
        "still pending because the merchant hasn't completed it. Hotels and car hire can keep a payment pending for "
        "up to 7 days; if it isn't completed, the money goes back to your balance."
        for p in chosen
    )
