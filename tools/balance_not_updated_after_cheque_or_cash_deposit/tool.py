"""
balance_not_updated_after_cheque_or_cash_deposit (label 6)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     top_ups,accounts
Status:     done
"""

NAME = 'balance_not_updated_after_cheque_or_cash_deposit'
LABEL = 6
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when an account balance has not updated after a cheque or cash deposit.'


from tools.common import day, money


def lookup(db, customer_id, message):
    pending = db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method IN ('cash', 'cheque') AND t.status = 'pending' ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if pending:
        return "\n".join(
            f"Your {u['method']} deposit of {money(u['amount_minor'], u['currency'])} ({u['source']}, {day(u['created_at'])}) "
            f"is still clearing and should be in your balance by {day(u['expected_clear'])}."
            for u in pending
        )
    last = db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method IN ('cash', 'cheque') AND t.status = 'completed' ORDER BY t.created_at DESC""", (customer_id,)).fetchone()
    if last:
        return (f"You have no deposits still clearing. Your last {last['method']} deposit of "
                f"{money(last['amount_minor'], last['currency'])} on {day(last['created_at'])} is already in your balance.")
    return None
