"""
top_up_failed (label 59)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     top_ups
Status:     done
"""

NAME = 'top_up_failed'
LABEL = 59
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a top-up has failed.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.status = 'failed' ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "None of your recent top-ups failed."
    chosen = [u for u in [pick(rows, message, ["source"])] if u] or rows
    return "\n".join(
        f"Your top-up of {money(u['amount_minor'], u['currency'])} from {u['source']} on {day(u['created_at'])} failed: "
        f"{u['failure_reason']}. No money was taken."
        for u in chosen
    )
