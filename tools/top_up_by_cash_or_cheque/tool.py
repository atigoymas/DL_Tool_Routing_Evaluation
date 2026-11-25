"""
top_up_by_cash_or_cheque (label 58)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     top_ups,fees
Status:     done
"""

NAME = 'top_up_by_cash_or_cheque'
LABEL = 58
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with topping up the account with cash or a cheque.'


from tools.common import day, money


def lookup(db, customer_id, message):
    fee = db.execute("SELECT fixed_minor FROM fees WHERE code = 'top_up_cash'").fetchone()[0]
    reply = (f"You can deposit cash at PayPoint or a cheque at the Post Office for {money(fee, 'GBP')}. "
             "Cash usually arrives within 1 hour; cheques take up to 5 working days to clear.")
    recent = db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method IN ('cash', 'cheque') ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    for u in recent:
        reply += (f"\nYour {u['method']} deposit of {money(u['amount_minor'], u['currency'])} on {day(u['created_at'])} "
                  f"is {u['status']}.")
    return reply
