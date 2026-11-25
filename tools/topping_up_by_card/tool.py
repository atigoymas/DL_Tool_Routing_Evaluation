"""
topping_up_by_card (label 62)

Area:       Transfers, Deposits & FX
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     top_ups,fees
Status:     done
"""

NAME = 'topping_up_by_card'
LABEL = 62
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with topping up the account using a card.'


from tools.common import TODAY, Decline, amount_in, audit, money, new_id, primary_account


def _source(db, customer_id):
    row = db.execute(
        """SELECT t.source FROM top_ups t JOIN accounts a ON a.id = t.account_id
           WHERE a.customer_id = ? AND t.method = 'card' AND t.status = 'completed'
           ORDER BY t.created_at DESC LIMIT 1""",
        (customer_id,),
    ).fetchone()
    return row[0] if row else None


def _check(db, customer_id, message):
    amount = amount_in(message)
    limits = db.execute("SELECT * FROM top_up_limits WHERE method = 'card'").fetchone()
    if amount is None:
        return None, 'How much would you like to top up? For example: "top up 20 pounds from my card".'
    if amount < limits["single_min_minor"]:
        return None, f"The smallest card top-up is {money(limits['single_min_minor'], 'GBP')}."
    if amount > limits["daily_max_minor"]:
        return None, f"That's over your card top-up limit of {money(limits['daily_max_minor'], 'GBP')} a day."
    if _source(db, customer_id) is None:
        return None, "You don't have a card saved for top-ups. Add one in the app first."
    return amount, None


def prompt(db, customer_id, message):
    amount, problem = _check(db, customer_id, message)
    if problem:
        return Decline(problem)
    account = primary_account(db, customer_id)
    return f"Top up {money(amount, account['currency'])} from your {_source(db, customer_id)}?"


def run(db, customer_id, message):
    amount, problem = _check(db, customer_id, message)
    if problem:
        return problem
    account = primary_account(db, customer_id)
    top_up_id = new_id("u")
    db.execute(
        "INSERT INTO top_ups VALUES (?, ?, 'card', ?, ?, ?, 0, 'completed', NULL, NULL, ?, NULL)",
        (top_up_id, account["id"], _source(db, customer_id), amount, account["currency"], f"{TODAY}T09:00:00Z"),
    )
    db.execute("UPDATE accounts SET balance_minor = balance_minor + ? WHERE id = ?", (amount, account["id"]))
    audit(db, customer_id, NAME, "top_up_by_card", top_up_id)
    db.commit()
    balance = db.execute("SELECT balance_minor FROM accounts WHERE id = ?", (account["id"],)).fetchone()[0]
    return f"Done. {money(amount, account['currency'])} has been added. Your balance is now {money(balance, account['currency'])}."
