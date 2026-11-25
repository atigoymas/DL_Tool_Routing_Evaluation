"""
pending_transfer (label 48)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     transfers
Status:     done
"""

NAME = 'pending_transfer'
LABEL = 48
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about a transfer that is still pending.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.direction = 'outgoing' AND t.status = 'pending' ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "You don't have any pending transfers."
    chosen = [t for t in [pick(rows, message, ["counterparty", "reference"])] if t] or rows
    return "\n".join(
        f"Your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} sent on {day(t['created_at'])} "
        f"is still pending and should arrive by {day(t['expected_arrival'])}. You can still cancel it."
        for t in chosen
    )
