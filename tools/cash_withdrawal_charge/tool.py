"""
cash_withdrawal_charge (label 19)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     atm_withdrawals,statement_charges,fees
Status:     done
"""

NAME = 'cash_withdrawal_charge'
LABEL = 19
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with an unexpected fee associated with an ATM cash withdrawal.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT w.*, c.last4, a.name AS atm, a.city, a.country FROM atm_withdrawals w
           JOIN cards c ON c.id = w.card_id JOIN atm_locations a ON a.id = w.atm_id
           WHERE c.customer_id = ? AND w.fee_minor > 0 ORDER BY w.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your cash withdrawals had a fee. The first GBP 200 each month is free."
    chosen = [w for w in [pick(rows, message, ["atm", "city"])] if w] or rows
    lines = []
    for w in chosen:
        reason = "for using an ATM abroad" if w["country"] != "GB" else "because you went over the free GBP 200 a month"
        lines.append(f"Your withdrawal of {money(w['requested_minor'], w['atm_currency'])} at {w['atm']}, {w['city']} "
                     f"on {day(w['created_at'])} had a {money(w['fee_minor'], 'GBP')} fee {reason}.")
    return "\n".join(lines)
