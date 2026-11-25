"""
reverted_card_payment? (label 53)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     card_payments
Status:     done
"""

NAME = 'reverted_card_payment?'
LABEL = 53
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about a card payment that has been reverted.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.status = 'reverted' ORDER BY p.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return None
    chosen = [p for p in [pick(rows, message, ["merchant"])] if p] or rows
    return "\n".join(
        f"Your {money(p['amount_minor'], p['currency'])} payment to {p['merchant']} on {day(p['created_at'])} was "
        "reverted: the merchant cancelled it before it completed, so the money was never taken and it's back in your balance."
        for p in chosen
    )
