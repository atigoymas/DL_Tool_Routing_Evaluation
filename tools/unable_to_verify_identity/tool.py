"""
unable_to_verify_identity (label 68)

Area:       Fraud, Disputes, KYC & Support
Type:       lookup (read-only). Build the reply from the customer's data.
Tables:     kyc_checks,tickets
Status:     done
"""

NAME = 'unable_to_verify_identity'
LABEL = 68
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Help when the user is unable to complete identity verification.'


def _kyc(db, customer_id):
    return db.execute("SELECT * FROM kyc_checks WHERE customer_id = ?", (customer_id,)).fetchone()


def _documents(kyc):
    return " and ".join(d.replace("_", " ") for d in (kyc["documents_required"] or "").split(",") if d)


def lookup(db, customer_id, message):
    kyc = _kyc(db, customer_id)
    if kyc is None or kyc["status"] == "not_started":
        return "You haven't started identity verification yet. You'll need a valid passport or driving licence and a selfie."
    if kyc["status"] == "verified":
        return "Your identity is already verified, so there's nothing more to do."
    if kyc["status"] == "failed":
        return (f"Your identity check failed: {kyc['failure_reason']}. To fix it, upload a new {_documents(kyc)}. "
                "Make sure the name matches your account exactly and the document is still valid.")
    waiting = f" We still need your {_documents(kyc)}." if kyc["documents_required"] else ""
    return f"Your identity check is still being reviewed.{waiting}"
