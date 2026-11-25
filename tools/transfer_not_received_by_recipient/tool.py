"""
transfer_not_received_by_recipient (label 66)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     transfers
Status:     done
"""

NAME = 'transfer_not_received_by_recipient'
LABEL = 66
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a transfer has not been received by the recipient.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute(
        """SELECT t.*, b.iban FROM transfers t JOIN accounts a ON a.id = t.account_id
           LEFT JOIN beneficiaries b ON b.id = t.beneficiary_id
           WHERE a.customer_id = ? AND t.direction = 'outgoing' AND t.status = 'completed'
           ORDER BY t.created_at DESC""",
        (customer_id,),
    ).fetchall()
    if not rows:
        return "You don't have any completed transfers. Pending transfers haven't been sent yet."
    t = pick(rows, message, ["counterparty", "reference"]) or rows[0]
    return (f"Your transfer of {money(t['amount_minor'], t['currency'])} to {t['counterparty']} (reference \"{t['reference']}\") "
            f"was completed on {day(t['completed_at'])} and sent to {t['iban']}. The money has left your account, so "
            f"{t['counterparty']} should check with their bank. If it still hasn't arrived in 2 working days, we can trace it.")
