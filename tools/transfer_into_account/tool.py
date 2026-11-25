"""
transfer_into_account (label 65)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     accounts
Status:     done
"""

NAME = 'transfer_into_account'
LABEL = 65
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with transferring money into the account.'


from tools.common import money


def lookup(db, customer_id, message):
    accounts = db.execute(
        "SELECT currency, balance_minor FROM accounts WHERE customer_id = ? AND status != 'closed'", (customer_id,)
    ).fetchall()
    held = ", ".join(f"{a['currency']} (balance {money(a['balance_minor'], a['currency'])})" for a in accounts)
    return ("To move money in, send a bank transfer from your other bank to the account number and sort code shown under "
            f"Account details in the app (use the IBAN for transfers from abroad). Your accounts: {held}. "
            "It usually arrives within 2 hours. You can also top up instantly with a debit card.")
