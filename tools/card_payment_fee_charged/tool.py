"""
card_payment_fee_charged (label 15)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     card_payments,statement_charges,fees
Status:     done
"""

NAME = 'card_payment_fee_charged'
LABEL = 15
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with an unexpected fee associated with a card payment.'


from tools.common import day, is_weekend, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.fee_minor > 0 ORDER BY p.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your card payments had a fee. Card payments in GBP are free."
    chosen = [p for p in [pick(rows, message, ["merchant"])] if p] or rows
    lines = []
    for p in chosen:
        rate = "1% weekend" if is_weekend(p["created_at"]) else "0.5%"
        lines.append(f"You paid a fee of {money(p['fee_minor'], p['currency'])} on your "
                     f"{money(p['amount_minor'], p['currency'])} payment to {p['merchant']} on {day(p['created_at'])}: "
                     f"it was in {p['original_currency']}, so a {rate} exchange fee applies.")
    return "\n".join(lines)
