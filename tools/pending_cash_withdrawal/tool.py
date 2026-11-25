"""
pending_cash_withdrawal (label 46)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     atm_withdrawals
Status:     done
"""

NAME = 'pending_cash_withdrawal'
LABEL = 46
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about an ATM cash withdrawal that is still pending.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT w.*, c.last4, a.name AS atm, a.city, a.country FROM atm_withdrawals w
           JOIN cards c ON c.id = w.card_id JOIN atm_locations a ON a.id = w.atm_id
           WHERE c.customer_id = ? AND w.status = 'pending' ORDER BY w.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "You don't have any pending cash withdrawals."
    chosen = [w for w in [pick(rows, message, ["atm", "city"])] if w] or rows
    return "\n".join(
        f"Your withdrawal of {money(w['requested_minor'], w['atm_currency'])} at {w['atm']}, {w['city']} on "
        f"{day(w['created_at'])} ({money(w['debited_minor'], 'GBP')}) is still pending. Withdrawals usually "
        "complete within 2 working days."
        for w in chosen
    )
