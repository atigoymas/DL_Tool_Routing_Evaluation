"""
exchange_charge (label 31)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     statement_charges,fees
Status:     done
"""

NAME = 'exchange_charge'
LABEL = 31
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with a fee charged for exchanging currency.'


from tools.common import day, money


def lookup(db, customer_id, message):
    rows = db.execute(
        """SELECT s.* FROM statement_charges s JOIN accounts a ON a.id = s.account_id
           WHERE a.customer_id = ? AND s.fee_code IN ('fx_weekday', 'fx_weekend', 'card_payment_foreign')
           ORDER BY s.created_at DESC""",
        (customer_id,),
    ).fetchall()
    if not rows:
        return "You haven't paid any exchange fees."
    lines = [f"{money(s['amount_minor'], s['currency'])} on {day(s['created_at'])}: {s['description']}." for s in rows]
    return ("Your exchange fees:\n" + "\n".join(lines)
            + "\nPayments in another currency have a 0.5% fee on weekdays and 1% at weekends.")
