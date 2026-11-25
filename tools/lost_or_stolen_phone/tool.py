"""
lost_or_stolen_phone (label 42)

Area:       Core Banking & Accounts
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     devices
Status:     done
"""

NAME = 'lost_or_stolen_phone'
LABEL = 42
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when the phone used to access the account has been lost or stolen.'


from tools.common import Decline, audit, day

PHONE_WORDS = ("iphone", "pixel", "galaxy", "android", "phone")


def _phones(db, customer_id):
    devices = db.execute(
        "SELECT * FROM devices WHERE customer_id = ? AND status = 'active' ORDER BY last_seen DESC", (customer_id,)
    ).fetchall()
    return [d for d in devices if any(w in d["name"].lower() for w in PHONE_WORDS)]


def prompt(db, customer_id, message):
    phones = _phones(db, customer_id)
    if not phones:
        return Decline("There are no phones signed in to your account, so there's nothing to sign out. Your cards keep working.")
    names = ", ".join(f"{d['name']} (last used {day(d['last_seen'])})" for d in phones)
    return f"Sign out {names}? Anyone holding it won't be able to open your account. Your cards keep working."


def run(db, customer_id, message):
    phones = _phones(db, customer_id)
    if not phones:
        return "There are no phones signed in to your account."
    for d in phones:
        db.execute("UPDATE devices SET status = 'revoked' WHERE id = ? AND customer_id = ?", (d["id"], customer_id))
    audit(db, customer_id, NAME, "revoke_device", ",".join(d["id"] for d in phones))
    db.commit()
    names = ", ".join(d["name"] for d in phones)
    return f"Done. {names} has been signed out. Sign in on your new phone to keep using the app."
