"""
age_limit (label 1)

Area:       Core Banking & Accounts
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     customers
Status:     nothing to build
"""

NAME = 'age_limit'
LABEL = 1
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about age requirements for opening or using an account.'
