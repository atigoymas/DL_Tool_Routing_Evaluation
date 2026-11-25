"""
extra_charge_on_statement (label 34)

Area:       Fraud, Disputes, KYC & Support
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     statement_charges,fees
Status:     done
"""

NAME = 'extra_charge_on_statement'
LABEL = 34
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with an unexpected extra charge on an account statement.'


from tools.common import amount_in, day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute(
        """SELECT s.*, f.description AS fee_rule FROM statement_charges s JOIN accounts a ON a.id = s.account_id
           LEFT JOIN fees f ON f.code = s.fee_code
           WHERE a.customer_id = ? ORDER BY s.created_at DESC""",
        (customer_id,),
    ).fetchall()
    if not rows:
        return "There are no extra charges on your statement."
    amount = amount_in(message)
    chosen = [s for s in rows if amount and s["amount_minor"] == amount]
    chosen = chosen or [s for s in [pick(rows, message, ["description"])] if s] or rows[:5]
    return "\n".join(
        f"{money(s['amount_minor'], s['currency'])} on {day(s['created_at'])}: {s['description']}"
        + (f" ({s['fee_rule']})." if s["fee_rule"] else ".")
        for s in chosen
    )
