"""
exchange_rate (label 32)

Area:       Transfers, Deposits & FX
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     exchange_rates
Status:     done
"""

NAME = 'exchange_rate'
LABEL = 32
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about the exchange rates used for currency conversion.'


from decimal import Decimal

from tools.common import words

NAMES = {
    "gbp": "GBP", "pound": "GBP", "pounds": "GBP", "sterling": "GBP",
    "eur": "EUR", "euro": "EUR", "euros": "EUR",
    "usd": "USD", "dollar": "USD", "dollars": "USD",
    "chf": "CHF", "franc": "CHF", "francs": "CHF",
    "cad": "CAD", "aud": "AUD", "sek": "SEK", "krona": "SEK",
    "pln": "PLN", "zloty": "PLN", "inr": "INR", "rupee": "INR", "rupees": "INR",
    "jpy": "JPY", "yen": "JPY",
}


def _currencies(message):
    found = []
    for token in message.lower().replace("/", " ").split():
        code = NAMES.get(token.strip(".,?!"))
        if code and code not in found:
            found.append(code)
    return found


def _rate(db, base, quote):
    row = db.execute("SELECT rate, updated_at FROM exchange_rates WHERE base = ? AND quote = ?", (base, quote)).fetchone()
    if row:
        return Decimal(row["rate"]), row["updated_at"]
    row = db.execute("SELECT rate, updated_at FROM exchange_rates WHERE base = ? AND quote = ?", (quote, base)).fetchone()
    if row:
        return (1 / Decimal(row["rate"])).quantize(Decimal("0.0001")), row["updated_at"]
    return None, None


def lookup(db, customer_id, message):
    found = _currencies(message)
    if len(found) == 1 and found[0] != "GBP":
        found = ["GBP"] + found
    if len(found) >= 2:
        rate, updated = _rate(db, found[0], found[1])
        if rate is not None:
            return (f"Right now 1 {found[0]} = {rate} {found[1]} (updated {updated[:16].replace('T', ' ')}). "
                    "Weekday exchanges use this rate; at weekends a 1% markup applies.")
    rows = db.execute("SELECT quote, rate FROM exchange_rates WHERE base = 'GBP' ORDER BY quote").fetchall()
    return "Today's rates for 1 GBP: " + ", ".join(f"{r['quote']} {r['rate']}" for r in rows) + "."
