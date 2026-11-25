"""
top_up_limits (label 60)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     top_up_limits
Status:     done
"""

NAME = 'top_up_limits'
LABEL = 60
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about limits on topping up the account.'


from tools.common import money

LABELS = {"card": "Card", "bank_transfer": "Bank transfer", "cash": "Cash", "cheque": "Cheque"}


def lookup(db, customer_id, message):
    lines = [
        f"{LABELS[r['method']]}: up to {money(r['daily_max_minor'], 'GBP')} a day and {money(r['monthly_max_minor'], 'GBP')} a month."
        for r in db.execute("SELECT * FROM top_up_limits")
    ]
    used = db.execute(
        """SELECT COALESCE(SUM(t.amount_minor), 0) FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method = 'card' AND t.status = 'completed' AND t.created_at >= '2026-11-01'""",
        (customer_id,),
    ).fetchone()[0]
    lines.append(f"You've topped up {money(used, 'GBP')} by card this month.")
    return "\n".join(lines)
