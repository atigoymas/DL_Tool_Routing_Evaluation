"""
exchange_via_app (label 33)

Area:       Transfers, Deposits & FX
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     currencies,exchange_rates
Status:     nothing to build
"""

NAME = 'exchange_via_app'
LABEL = 33
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about exchanging currencies in the app.'
