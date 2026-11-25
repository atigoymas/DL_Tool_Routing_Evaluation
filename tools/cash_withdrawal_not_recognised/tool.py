"""
cash_withdrawal_not_recognised (label 20)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     atm_withdrawals,fraud_reports
Status:     done
"""

NAME = 'cash_withdrawal_not_recognised'
LABEL = 20
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with an ATM cash withdrawal that the user does not recognize.'


from tools.common import Decline, audit, day, money, open_fraud_report, pick, set_card_status


def _withdrawal(db, customer_id, message):
    rows = db.execute("""SELECT w.*, c.last4, a.name AS atm, a.city, a.country FROM atm_withdrawals w
           JOIN cards c ON c.id = w.card_id JOIN atm_locations a ON a.id = w.atm_id
           WHERE c.customer_id = ? AND w.status IN ('completed', 'pending') ORDER BY w.created_at DESC""", (customer_id,)).fetchall()
    return pick(rows, message, ["atm", "city", "country"])


def prompt(db, customer_id, message):
    w = _withdrawal(db, customer_id, message)
    if w is None:
        return Decline("I couldn't find a cash withdrawal matching that. Tell me where or when it happened.")
    if db.execute("SELECT 1 FROM fraud_reports WHERE related_id = ? AND customer_id = ?", (w["id"], customer_id)).fetchone():
        return Decline("You've already reported that withdrawal; we're looking into it.")
    return (f"Report the withdrawal of {money(w['requested_minor'], w['atm_currency'])} at {w['atm']}, {w['city']} on "
            f"{day(w['created_at'])} as fraud? I'll block your card ending {w['last4']}.")


def run(db, customer_id, message):
    w = _withdrawal(db, customer_id, message)
    if w is None:
        return "I couldn't find that withdrawal, so nothing was reported."
    report = open_fraud_report(db, customer_id, "atm_withdrawal", w["id"], f"card ending {w['last4']} blocked")
    set_card_status(db, customer_id, w["card_id"], "blocked")
    audit(db, customer_id, NAME, "report_fraud_and_block_card", report)
    db.commit()
    return (f"Done. Your card ending {w['last4']} is blocked and fraud report {report} is open. "
            "We'll update you within 5 working days.")
