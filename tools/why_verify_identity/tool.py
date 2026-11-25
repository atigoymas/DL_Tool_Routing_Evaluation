"""
why_verify_identity (label 74)

Area:       Fraud, Disputes, KYC & Support
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     kyc_checks
Status:     nothing to build
"""

NAME = 'why_verify_identity'
LABEL = 74
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about why identity verification is required.'
