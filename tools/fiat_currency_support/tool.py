"""
fiat_currency_support (label 36)

Area:       Transfers, Deposits & FX
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     currencies
Status:     nothing to build
"""

NAME = 'fiat_currency_support'
LABEL = 36
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about which currencies are supported.'
