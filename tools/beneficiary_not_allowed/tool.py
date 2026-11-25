"""
beneficiary_not_allowed (label 7)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     beneficiaries,transfers
Status:     done
"""

NAME = 'beneficiary_not_allowed'
LABEL = 7
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when a beneficiary cannot be added, selected, or used for a transfer.'


from tools.common import pick


def lookup(db, customer_id, message):
    rows = db.execute("SELECT * FROM beneficiaries WHERE customer_id = ? AND status = 'blocked'", (customer_id,)).fetchall()
    if not rows:
        return "All your saved beneficiaries can be paid. If one is missing, check the account details and add it again."
    chosen = [b for b in [pick(rows, message, ["name"])] if b] or rows
    return "\n".join(f"{b['name']} can't be paid: {b['block_reason']}." for b in chosen)
