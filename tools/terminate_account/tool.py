"""
terminate_account (label 55)

Area:       Core Banking & Accounts
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     accounts,transfers,card_payments
Status:     done
"""

NAME = 'terminate_account'
LABEL = 55
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with closing or terminating an account.'


from tools.common import Decline, audit, money


def _blockers(db, customer_id):
    reasons = []
    for a in db.execute("SELECT * FROM accounts WHERE customer_id = ? AND status != 'closed'", (customer_id,)):
        if a["balance_minor"]:
            reasons.append(f"your {a['currency']} account still has a balance of {money(a['balance_minor'], a['currency'])}")
        if a["pending_minor"]:
            reasons.append(f"{money(a['pending_minor'], a['currency'])} of card payments are still pending")
    transfers = db.execute(
        """SELECT COUNT(*) FROM transfers t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.status = 'pending'""", (customer_id,)).fetchone()[0]
    if transfers:
        reasons.append(f"{transfers} transfer{'s are' if transfers > 1 else ' is'} still pending")
    top_ups = db.execute(
        """SELECT COUNT(*) FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.status IN ('pending', 'awaiting_verification')""", (customer_id,)).fetchone()[0]
    if top_ups:
        reasons.append(f"{top_ups} top-up{'s are' if top_ups > 1 else ' is'} still pending")
    return reasons


def prompt(db, customer_id, message):
    reasons = _blockers(db, customer_id)
    if reasons:
        return Decline(
            "You can't close your account yet: " + "; ".join(reasons)
            + ". Move your money out and wait for pending items to finish, then ask again."
        )
    return "Close your account? All your cards will be cancelled and you won't be able to sign in again."


def run(db, customer_id, message):
    reasons = _blockers(db, customer_id)
    if reasons:
        return "Your account can't be closed yet: " + "; ".join(reasons) + "."
    db.execute("UPDATE accounts SET status = 'closed' WHERE customer_id = ?", (customer_id,))
    db.execute("UPDATE cards SET status = 'terminated' WHERE customer_id = ?", (customer_id,))
    db.execute("UPDATE customers SET status = 'closed' WHERE id = ?", (customer_id,))
    audit(db, customer_id, NAME, "close_account")
    db.commit()
    return "Your account is closed and all your cards are cancelled. Thank you for banking with us."
