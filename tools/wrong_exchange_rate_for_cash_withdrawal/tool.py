"""
wrong_exchange_rate_for_cash_withdrawal (label 76)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     atm_withdrawals,exchange_rates,fees
Status:     done
"""

NAME = 'wrong_exchange_rate_for_cash_withdrawal'
LABEL = 76
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when an incorrect exchange rate appears to have been applied to an ATM cash withdrawal.'


from tools.common import day, is_weekend, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT w.*, c.last4, a.name AS atm, a.city, a.country FROM atm_withdrawals w
           JOIN cards c ON c.id = w.card_id JOIN atm_locations a ON a.id = w.atm_id
           WHERE c.customer_id = ? AND w.exchange_rate IS NOT NULL ORDER BY w.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your cash withdrawals were in a foreign currency."
    chosen = [w for w in [pick(rows, message, ["atm", "city"])] if w] or rows
    lines = []
    for w in chosen:
        line = (f"Your withdrawal of {money(w['requested_minor'], w['atm_currency'])} at {w['atm']}, {w['city']} on "
                f"{day(w['created_at'])} was converted at {w['exchange_rate']} GBP per {w['atm_currency']}, so "
                f"{money(w['debited_minor'], 'GBP')} was taken, plus a {money(w['fee_minor'], 'GBP')} ATM fee.")
        if is_weekend(w["created_at"]):
            line += " It was at the weekend, when a 1% markup applies."
        lines.append(line)
    return "\n".join(lines) + "\nIf the ATM offers to convert for you, choose to be charged in the local currency to get our rate."
