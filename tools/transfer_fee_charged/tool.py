"""
transfer_fee_charged (label 64)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     transfers,fees,statement_charges
Status:     done
"""

NAME = 'transfer_fee_charged'
LABEL = 64
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with a fee charged for a transfer.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.direction = 'outgoing' AND t.fee_minor > 0 ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your transfers had a fee. UK and SEPA transfers are free."
    chosen = [t for t in [pick(rows, message, ["counterparty", "reference"])] if t] or rows
    return "\n".join(
        f"Your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} on {day(t['created_at'])} had a "
        f"{money(t['fee_minor'], t['currency'])} fee because it was an international (SWIFT) transfer. UK and SEPA transfers are free."
        for t in chosen
    )
