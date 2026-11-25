"""
automatic_top_up (label 4)

Area:       Transfers, Deposits & FX
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     auto_top_up_rules
Status:     done
"""

NAME = 'automatic_top_up'
LABEL = 4
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with setting up, managing, or understanding automatic account top-ups.'


from tools.common import Decline, audit, money

OFF = ("turn off", "switch off", "disable", "stop", "cancel")
ON = ("turn on", "switch on", "enable", "set up", "start")


def _rule(db, customer_id):
    return db.execute(
        """SELECT r.*, a.currency FROM auto_top_up_rules r JOIN accounts a ON a.id = r.account_id
           WHERE a.customer_id = ? LIMIT 1""",
        (customer_id,),
    ).fetchone()


def _wanted(rule, message):
    text = message.lower()
    if any(w in text for w in OFF):
        return 0
    if any(w in text for w in ON):
        return 1
    return 0 if rule["enabled"] else 1


def _describe(rule):
    return (f"adds {money(rule['amount_minor'], rule['currency'])} from your card ending {rule['source_card_last4']} "
            f"when your balance drops below {money(rule['threshold_minor'], rule['currency'])}")


def prompt(db, customer_id, message):
    rule = _rule(db, customer_id)
    if rule is None:
        return Decline("Automatic top-up isn't set up on your account yet. You can set it up in the app with a card.")
    wanted = _wanted(rule, message)
    if wanted == rule["enabled"]:
        return Decline(f"Automatic top-up is already {'on' if wanted else 'off'}. When on, it {_describe(rule)}.")
    return f"Turn {'on' if wanted else 'off'} automatic top-up? It {_describe(rule)}."


def run(db, customer_id, message):
    rule = _rule(db, customer_id)
    if rule is None:
        return "Automatic top-up isn't set up on your account."
    wanted = _wanted(rule, message)
    db.execute("UPDATE auto_top_up_rules SET enabled = ? WHERE account_id = ?", (wanted, rule["account_id"]))
    audit(db, customer_id, NAME, "enable_auto_top_up" if wanted else "disable_auto_top_up", rule["account_id"])
    db.commit()
    return f"Done. Automatic top-up is now {'on' if wanted else 'off'}."
