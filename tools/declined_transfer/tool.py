"""
declined_transfer (label 27)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     transfers,beneficiaries
Status:     done
"""

NAME = 'declined_transfer'
LABEL = 27
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a transfer has been declined.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.status = 'declined' ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your recent transfers were declined."
    chosen = [t for t in [pick(rows, message, ["counterparty", "reference"])] if t] or rows
    return "\n".join(
        f"Your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} on {day(t['created_at'])} "
        f"was declined: {t['failure_reason']}."
        for t in chosen
    )
