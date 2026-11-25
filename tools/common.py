"""Helpers shared by all tools."""

import re
import secrets
from datetime import date, timedelta

# The demo database is set around this date (see data/bank.sql).
TODAY = "2026-11-20"

# Minor-unit exponents (JPY has no decimals).
_DECIMALS = {"JPY": 0}


class Decline(str):
    """Return this from prompt() when the action can't go ahead.

    The text is shown as the reply and no confirmation is asked, e.g.
        return Decline("Your transfer was completed, so it can't be cancelled.")
    """


# ---------------------------------------------------------------------------
# Formatting and matching
# ---------------------------------------------------------------------------

def audit(db, customer_id, intent, action, details=""):
    """Record a confirmed action. Call this in every run(), before db.commit()."""
    db.execute(
        "INSERT INTO audit_log (customer_id, intent, action, details) VALUES (?, ?, ?, ?)",
        (customer_id, intent, action, details),
    )


def money(amount_minor, currency=None):
    """4599 -> '45.99'; money(4599, 'GBP') -> 'GBP 45.99'; 120000 -> '1,200.00'."""
    decimals = _DECIMALS.get(currency, 2)
    text = f"{amount_minor / 10 ** decimals:,.{decimals}f}"
    return f"{currency} {text}" if currency else text


def day(timestamp):
    """'2026-11-17T09:00:00Z' -> '2026-11-17'."""
    return (timestamp or "")[:10]


def is_weekend(timestamp):
    return date.fromisoformat(day(timestamp)).weekday() >= 5


def add_days(iso_day, days):
    return (date.fromisoformat(iso_day) + timedelta(days=days)).isoformat()


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", str(text).lower()) if len(w) >= 3}


def pick(rows, message, fields):
    """Return the row the customer is talking about, or None.

    Scores each row by how many words of its `fields` appear in the message, e.g.
        pick(payments, "I was charged twice at Pret", ["merchant"])
        pick(transfers, "my transfer to Maria failed", ["counterparty", "reference"])
    Ties keep the first row, so pass rows in priority order (e.g. newest first).
    """
    said = words(message)
    best, best_score = None, 0
    for row in rows:
        score = sum(len(words(row[f]) & said) for f in fields if row[f] is not None)
        if score > best_score:
            best, best_score = row, score
    return best


def pick_or_only(rows, message, fields):
    """pick(), or the single row if there is exactly one."""
    return pick(rows, message, fields) or (rows[0] if len(rows) == 1 else None)


def last4_in(message):
    """Card endings mentioned in the message, e.g. 'card ending 6617' -> ['6617']."""
    return re.findall(r"(?<!\d)(\d{4})(?!\d)", message)


def amount_in(message):
    """First amount in the message in minor units: 'top up 20 pounds' -> 2000."""
    m = re.search(r"(\d+(?:[.,]\d{1,2})?)", message.replace(",", ""))
    return round(float(m.group(1).replace(",", ".")) * 100) if m else None


def new_id(prefix):
    return f"{prefix}_{secrets.token_hex(3)}"


# ---------------------------------------------------------------------------
# Accounts and cards
# ---------------------------------------------------------------------------

def primary_account(db, customer_id):
    return db.execute(
        "SELECT * FROM accounts WHERE customer_id = ? AND status != 'closed' ORDER BY currency != 'GBP', id LIMIT 1",
        (customer_id,),
    ).fetchone()


def customer_cards(db, customer_id, where="1 = 1", params=()):
    return db.execute(
        f"SELECT * FROM cards WHERE customer_id = ? AND {where} ORDER BY type != 'physical', id",
        (customer_id, *params),
    ).fetchall()


def find_card(db, customer_id, message, where="1 = 1", params=()):
    """The card the customer mentions by its last 4 digits, else the first matching card."""
    cards = customer_cards(db, customer_id, where, params)
    for last4 in last4_in(message):
        for card in cards:
            if card["last4"] == last4:
                return card
    return cards[0] if cards else None


def set_card_status(db, customer_id, card_id, status):
    db.execute("UPDATE cards SET status = ? WHERE id = ? AND customer_id = ?", (status, card_id, customer_id))


def order_card(db, customer_id, card_type, replaces=None, spare=False):
    """Create a new card. Physical cards start as 'ordered' with a delivery; virtual ones are active at once."""
    account = None
    brand = "visa"
    if replaces is not None:
        account = db.execute("SELECT * FROM accounts WHERE id = ?", (replaces["account_id"],)).fetchone()
        brand = replaces["brand"]
    account = account or primary_account(db, customer_id)
    card_id = new_id("card")
    last4 = f"{secrets.randbelow(10000):04d}"
    physical = card_type == "physical"
    expiry = "2026-11" if card_type == "disposable" else "2031-11"
    db.execute(
        """INSERT INTO cards (id, customer_id, account_id, type, brand, last4, status, expiry, pin,
                              contactless_enabled, is_spare, replaces_card_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (card_id, customer_id, account["id"], card_type, brand, last4, "ordered" if physical else "active", expiry,
         f"{secrets.randbelow(10000):04d}" if physical else None, 1 if physical else 0, int(spare),
         replaces["id"] if replaces is not None else None),
    )
    estimated = None
    if physical:
        estimated = add_days(TODAY, 5)
        db.execute(
            "INSERT INTO card_deliveries VALUES (?, 'processing', 'Royal Mail', ?, ?, ?, NULL)",
            (card_id, f"RM{secrets.randbelow(10**9):09d}GB", f"{TODAY}T09:00:00Z", estimated),
        )
    return {"id": card_id, "last4": last4, "estimated_delivery": estimated}


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

def open_dispute(db, customer_id, related_type, related_id, reason):
    dispute_id = new_id("dispute")
    db.execute(
        "INSERT INTO disputes VALUES (?, ?, ?, ?, ?, 'open', ?)",
        (dispute_id, customer_id, related_type, related_id, reason, f"{TODAY}T09:00:00Z"),
    )
    return dispute_id


def existing_dispute(db, customer_id, related_ids):
    marks = ",".join("?" * len(related_ids))
    return db.execute(
        f"SELECT * FROM disputes WHERE customer_id = ? AND related_id IN ({marks}) AND status IN ('open', 'in_review')",
        (customer_id, *related_ids),
    ).fetchone()


def open_fraud_report(db, customer_id, related_type, related_id, action_taken):
    report_id = new_id("fraud")
    db.execute(
        "INSERT INTO fraud_reports VALUES (?, ?, ?, ?, ?, 'open', ?)",
        (report_id, customer_id, related_type, related_id, action_taken, f"{TODAY}T09:00:00Z"),
    )
    return report_id
