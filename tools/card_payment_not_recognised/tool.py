"""
card_payment_not_recognised (label 16)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     card_payments,fraud_reports
Status:     done
"""

NAME = 'card_payment_not_recognised'
LABEL = 16
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with a card payment or transaction that the user does not recognize.'


from tools.common import Decline, audit, day, money, open_fraud_report, pick, set_card_status


def _payment(db, customer_id, message):
    rows = db.execute("""SELECT p.*, c.last4 FROM card_payments p JOIN cards c ON c.id = p.card_id
           WHERE c.customer_id = ? AND p.status IN ('completed', 'pending') ORDER BY p.created_at DESC""", (customer_id,)).fetchall()
    return pick(rows, message, ["merchant"])


def prompt(db, customer_id, message):
    p = _payment(db, customer_id, message)
    if p is None:
        return Decline("I couldn't find a card payment matching that. Tell me the merchant name as it appears on your statement.")
    if db.execute("SELECT 1 FROM fraud_reports WHERE related_id = ? AND customer_id = ?", (p["id"], customer_id)).fetchone():
        return Decline(f"You've already reported the payment to {p['merchant']}; we're looking into it.")
    return (f"Report the payment of {money(p['amount_minor'], p['currency'])} to {p['merchant']} on {day(p['created_at'])} as fraud? "
            f"I'll block your card ending {p['last4']} so it can't be used again.")


def run(db, customer_id, message):
    p = _payment(db, customer_id, message)
    if p is None:
        return "I couldn't find that payment, so nothing was reported."
    report = open_fraud_report(db, customer_id, "card_payment", p["id"], f"card ending {p['last4']} blocked")
    set_card_status(db, customer_id, p["card_id"], "blocked")
    audit(db, customer_id, NAME, "report_fraud_and_block_card", report)
    db.commit()
    return (f"Done. Your card ending {p['last4']} is blocked and fraud report {report} is open. "
            "We'll update you within 5 working days. You can order a replacement card in the app.")
