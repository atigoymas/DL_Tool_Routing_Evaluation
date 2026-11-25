"""
card_payment_wrong_exchange_rate (label 17)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     card_payments,exchange_rates,fees
Status:     done
"""

NAME = 'card_payment_wrong_exchange_rate'
LABEL = 17
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when an incorrect exchange rate appears to have been applied to a card payment.'


from tools.common import day, is_weekend, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.original_currency IS NOT NULL ORDER BY p.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your card payments were in a foreign currency, so no exchange rate was applied."
    chosen = [p for p in [pick(rows, message, ["merchant"])] if p] or rows
    lines = []
    for p in chosen:
        line = (f"For {p['merchant']} on {day(p['created_at'])} you paid "
                f"{money(p['original_amount_minor'], p['original_currency'])}, converted at {p['exchange_rate']} "
                f"{p['currency']} per {p['original_currency']}, so {money(p['amount_minor'], p['currency'])} was taken.")
        if is_weekend(p["created_at"]):
            line += " It was made at the weekend, when a 1% markup applies because currency markets are closed."
        else:
            line += " That is the weekday rate, with no markup."
        lines.append(line)
    return "\n".join(lines)
