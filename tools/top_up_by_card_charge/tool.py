"""
top_up_by_card_charge (label 57)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     top_ups,fees
Status:     done
"""

NAME = 'top_up_by_card_charge'
LABEL = 57
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about fees for topping up with a card.'


from tools.common import day, money


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method = 'card' AND t.fee_minor > 0 ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your card top-ups had a fee. Top-ups with UK debit cards are free."
    return "\n".join(
        f"Your top-up of {money(u['amount_minor'], u['currency'])} from {u['source']} on {day(u['created_at'])} had a "
        f"{money(u['fee_minor'], u['currency'])} fee: credit cards and non-UK cards cost 0.7%. UK debit cards are free."
        for u in rows
    )
