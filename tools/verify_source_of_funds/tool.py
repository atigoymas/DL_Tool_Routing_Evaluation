"""
verify_source_of_funds (label 70)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     kyc_checks
Status:     done
"""

NAME = 'verify_source_of_funds'
LABEL = 70
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help with verifying the source of funds in the account.'


from tools.common import TODAY, Decline, audit


def _kyc(db, customer_id):
    return db.execute("SELECT * FROM kyc_checks WHERE customer_id = ?", (customer_id,)).fetchone()


def _documents(kyc):
    return " and ".join(d.replace("_", " ") for d in (kyc["documents_required"] or "").split(",") if d)


EVIDENCE = ("payslips", "bank statements", "sale contract", "tax return", "inheritance")


def _evidence(message):
    text = message.lower()
    return next((e for e in EVIDENCE if e in text or e.rstrip("s") in text), "documents")


def prompt(db, customer_id, message):
    kyc = _kyc(db, customer_id)
    status = kyc["source_of_funds_status"] if kyc is not None else "not_required"
    if status == "not_required":
        return Decline("We haven't asked you for proof of where your money comes from, so there's nothing to send.")
    if status in ("submitted", "approved"):
        return Decline(f"Your source-of-funds evidence is already {status}.")
    return f"Submit your {_evidence(message)} as evidence of where your money comes from?"


def run(db, customer_id, message):
    db.execute(
        "UPDATE kyc_checks SET source_of_funds_status = 'submitted', updated_at = ? WHERE customer_id = ?",
        (f"{TODAY}T09:00:00Z", customer_id),
    )
    audit(db, customer_id, NAME, "submit_source_of_funds", _evidence(message))
    db.commit()
    return "Thanks, your evidence is submitted. We'll review it within 2 working days."
