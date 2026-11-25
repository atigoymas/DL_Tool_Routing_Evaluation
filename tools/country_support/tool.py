"""
country_support (label 24)

Area:       Core Banking & Accounts
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     customers
Status:     nothing to build
"""

NAME = 'country_support'
LABEL = 24
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about which countries are supported for accounts or cards.'
