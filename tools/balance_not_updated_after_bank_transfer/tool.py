"""
balance_not_updated_after_bank_transfer (label 5)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     transfers,top_ups,accounts
Status:     done
"""

NAME = 'balance_not_updated_after_bank_transfer'
LABEL = 5
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when an account balance has not updated after a bank transfer.'


from tools.common import day, money


def lookup(db, customer_id, message):
    lines = []
    for t in db.execute("""SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.direction = 'incoming' AND t.status = 'pending' ORDER BY t.created_at DESC""", (customer_id,)):
        lines.append(f"A transfer of {money(t['amount_minor'], t['currency'])} from {t['counterparty']} sent on "
                     f"{day(t['created_at'])} is still pending and should arrive by {t['expected_arrival'].replace('T', ' ')[:16]}.")
    for u in db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method = 'bank_transfer' AND t.status = 'pending' ORDER BY t.created_at DESC""", (customer_id,)):
        lines.append(f"Your bank transfer top-up of {money(u['amount_minor'], u['currency'])} from {u['source']} is "
                     f"still pending and should arrive by {u['expected_clear'].replace('T', ' ')[:16]}.")
    if lines:
        return "\n".join(lines) + "\nPending transfers aren't part of your balance until they complete."
    last = db.execute("""SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.direction = 'incoming' AND t.status = 'completed' ORDER BY t.created_at DESC""", (customer_id,)).fetchone()
    if last:
        return (f"You have no pending incoming transfers. Your last one, {money(last['amount_minor'], last['currency'])} "
                f"from {last['counterparty']} on {day(last['completed_at'])}, is already in your balance.")
    return None
