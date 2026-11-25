"""
request_refund (label 52)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     refunds,card_payments
Status:     done
"""

NAME = 'request_refund'
LABEL = 52
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with requesting a refund for a payment.'


from tools.common import TODAY, Decline, add_days, audit, day, money, new_id, pick


def _payment(db, customer_id, message):
    rows = db.execute("""SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.status = 'completed' ORDER BY p.created_at DESC""", (customer_id,)).fetchall()
    return pick(rows, message, ["merchant"])


def prompt(db, customer_id, message):
    p = _payment(db, customer_id, message)
    if p is None:
        return Decline("Which payment would you like a refund for? Tell me the merchant name.")
    existing = db.execute("SELECT status FROM refunds WHERE payment_id = ?", (p["id"],)).fetchone()
    if existing:
        return Decline(f"A refund for your payment to {p['merchant']} is already {existing['status']}.")
    return f"Ask {p['merchant']} for a refund of {money(p['amount_minor'], p['currency'])} for your payment on {day(p['created_at'])}?"


def run(db, customer_id, message):
    p = _payment(db, customer_id, message)
    if p is None:
        return "I couldn't find that payment, so no refund was requested."
    refund_id = new_id("refund")
    db.execute(
        "INSERT INTO refunds VALUES (?, ?, ?, ?, 'requested', ?, ?, NULL)",
        (refund_id, p["id"], p["amount_minor"], p["currency"], f"{TODAY}T09:00:00Z", add_days(TODAY, 5)),
    )
    audit(db, customer_id, NAME, "request_refund", refund_id)
    db.commit()
    return (f"Done. We've asked {p['merchant']} for a refund of {money(p['amount_minor'], p['currency'])} (request {refund_id}). "
            "If they don't respond within 5 working days, we can open a dispute.")
