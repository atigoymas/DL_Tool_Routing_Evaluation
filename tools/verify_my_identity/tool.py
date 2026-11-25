"""
verify_my_identity (label 69)

Area:       Fraud, Disputes, KYC & Support
Type:       action (changes data). The chat asks the customer to confirm before run() is called.
Tables:     kyc_checks
Status:     done
"""

NAME = 'verify_my_identity'
LABEL = 69
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = "Help with verifying the user's identity."


from tools.common import TODAY, Decline, audit


def _kyc(db, customer_id):
    return db.execute("SELECT * FROM kyc_checks WHERE customer_id = ?", (customer_id,)).fetchone()


def _documents(kyc):
    return " and ".join(d.replace("_", " ") for d in (kyc["documents_required"] or "").split(",") if d)


def prompt(db, customer_id, message):
    kyc = _kyc(db, customer_id)
    if kyc is not None and kyc["status"] == "verified":
        return Decline("Your identity is already verified, so there's nothing more to do.")
    documents = _documents(kyc) if kyc is not None and kyc["documents_required"] else "passport or driving licence and a selfie"
    if kyc is not None and kyc["status"] == "failed":
        return f"Your last check failed ({kyc['failure_reason']}). Submit a new {documents}?"
    return f"Submit your {documents} to finish verifying your identity? Checks usually take a few minutes."


def run(db, customer_id, message):
    kyc = _kyc(db, customer_id)
    if kyc is not None and kyc["status"] == "verified":
        return "Your identity is already verified."
    db.execute(
        """UPDATE kyc_checks SET status = 'pending', failure_reason = NULL, documents_required = NULL, updated_at = ?
           WHERE customer_id = ?""",
        (f"{TODAY}T09:00:00Z", customer_id),
    )
    audit(db, customer_id, NAME, "submit_identity_documents")
    db.commit()
    return "Thanks, your documents are submitted. We'll let you know as soon as the check is complete, usually within minutes."
