"""
failed_transfer (label 35)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     transfers
Status:     done
"""

NAME = 'failed_transfer'
LABEL = 35
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a transfer has failed.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.status = 'failed' ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your recent transfers failed."
    chosen = [t for t in [pick(rows, message, ["counterparty", "reference"])] if t] or rows
    return "\n".join(
        f"Your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} on {day(t['created_at'])} "
        f"failed: {t['failure_reason']}."
        for t in chosen
    )
