"""
pending_top_up (label 47)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     top_ups
Status:     done
"""

NAME = 'pending_top_up'
LABEL = 47
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about a top-up that is still pending.'


from tools.common import day, money


def lookup(db, customer_id, message):
    rows = db.execute("""SELECT t.* FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.status IN ('pending', 'awaiting_verification') ORDER BY t.created_at DESC""", (customer_id,)).fetchall()
    if not rows:
        return "You don't have any pending top-ups."
    lines = []
    for u in rows:
        if u["status"] == "awaiting_verification":
            lines.append(f"Your top-up of {money(u['amount_minor'], u['currency'])} from {u['source']} is waiting for "
                         "verification: enter the 4-character code from your card statement.")
        else:
            lines.append(f"Your {u['method'].replace('_', ' ')} top-up of {money(u['amount_minor'], u['currency'])} from "
                         f"{u['source']} on {day(u['created_at'])} is still pending and should complete by "
                         f"{u['expected_clear'].replace('T', ' ')[:16]}.")
    return "\n".join(lines)
