"""
receiving_money (label 50)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     transfers,accounts
Status:     done
"""

NAME = 'receiving_money'
LABEL = 50
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about receiving money into the account.'


from tools.common import day, money


def lookup(db, customer_id, message):
    currencies = [r[0] for r in db.execute(
        "SELECT currency FROM accounts WHERE customer_id = ? AND status != 'closed'", (customer_id,))]
    reply = (f"To receive money, share your account number and sort code (or IBAN for payments from abroad) from "
             f"Account details in the app. You can receive {', '.join(currencies)}. Incoming transfers are free.")
    last = db.execute("""SELECT t.* FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.direction = 'incoming' AND t.status = 'completed' ORDER BY t.created_at DESC""", (customer_id,)).fetchone()
    if last:
        reply += (f" Your last incoming transfer was {money(last['amount_minor'], last['currency'])} from "
                  f"{last['counterparty']} on {day(last['completed_at'])}.")
    return reply
