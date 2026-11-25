"""
Refund_not_showing_up (label 51)

Area:       Fraud, Disputes, KYC & Support
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     refunds,card_payments
Status:     done
"""

NAME = 'Refund_not_showing_up'
LABEL = 51
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when an expected refund has not appeared in the account.'


from tools.common import day, money, pick


def lookup(db, customer_id, message):
    rows = db.execute(
        """SELECT r.*, p.merchant FROM refunds r JOIN card_payments p ON p.id = r.payment_id
           JOIN cards c ON c.id = p.card_id WHERE c.customer_id = ? ORDER BY r.requested_at DESC""",
        (customer_id,),
    ).fetchall()
    if not rows:
        return "I can't see any refunds on your account yet. Refunds are issued by the merchant, so check with them first."
    chosen = [r for r in [pick(rows, message, ["merchant"])] if r] or rows
    lines = []
    for r in chosen:
        amount = money(r["amount_minor"], r["currency"])
        if r["status"] == "completed":
            lines.append(f"Your refund of {amount} from {r['merchant']} arrived on {day(r['completed_at'])}.")
        elif r["status"] == "rejected":
            lines.append(f"Your refund of {amount} from {r['merchant']} was rejected by the merchant.")
        else:
            lines.append(f"Your refund of {amount} from {r['merchant']} was requested on {day(r['requested_at'])} and is "
                         f"{r['status']}. It should reach your account by {r['expected_by']}.")
    return "\n".join(lines)
