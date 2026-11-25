"""
declined_cash_withdrawal (label 26)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     atm_withdrawals,cards,atm_locations
Status:     done
"""

NAME = 'declined_cash_withdrawal'
LABEL = 26
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when an ATM cash withdrawal has been declined.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT w.*, c.last4, a.name AS atm, a.city, a.country FROM atm_withdrawals w
           JOIN cards c ON c.id = w.card_id JOIN atm_locations a ON a.id = w.atm_id
           WHERE c.customer_id = ? AND w.status = 'declined' ORDER BY w.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your recent cash withdrawals were declined."
    chosen = [w for w in [pick(rows, message, ["atm", "city"])] if w] or rows
    return "\n".join(
        f"Your withdrawal of {money(w['requested_minor'], w['atm_currency'])} at {w['atm']}, {w['city']} "
        f"on {day(w['created_at'])} was declined: {w['decline_reason']}."
        for w in chosen
    )
