"""
apple_pay_or_google_pay (label 2)

Area:       Cards, Payments & ATM
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     cards
Status:     done
"""

NAME = 'apple_pay_or_google_pay'
LABEL = 2
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with using a card with Apple Pay or Google Pay.'


from tools.common import customer_cards

WALLETS = {"apple_pay": "Apple Pay", "google_pay": "Google Pay"}


def lookup(db, customer_id, message):
    lines = []
    for c in customer_cards(db, customer_id, "type != 'disposable' AND status IN ('active', 'frozen', 'inactive')"):
        if c["wallet"]:
            lines.append(f"Your card ending {c['last4']} is already in {WALLETS[c['wallet']]}.")
        elif c["status"] == "active":
            lines.append(f"Your {c['type']} card ending {c['last4']} can be added: open your wallet app and choose Add card.")
        else:
            lines.append(f"Your card ending {c['last4']} is {c['status']}, so it can be added once it's active.")
    if not lines:
        return "You don't have a card that can be added to Apple Pay or Google Pay."
    return "\n".join(lines) + "\nDisposable cards can't be added to a wallet."
