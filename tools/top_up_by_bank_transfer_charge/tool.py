"""
top_up_by_bank_transfer_charge (label 56)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     top_ups,fees
Status:     done
"""

NAME = 'top_up_by_bank_transfer_charge'
LABEL = 56
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about fees for topping up by bank transfer.'


from tools.common import day, money


def lookup(db, customer_id, message):
    reply = "Topping up by bank transfer is free."
    last = db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method = 'bank_transfer' ORDER BY t.created_at DESC""", (customer_id,)).fetchone()
    if last:
        reply += (f" Your bank transfer top-up of {money(last['amount_minor'], last['currency'])} on "
                  f"{day(last['created_at'])} had a fee of {money(last['fee_minor'], last['currency'])}.")
    return reply
