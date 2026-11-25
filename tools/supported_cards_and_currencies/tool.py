"""
supported_cards_and_currencies (label 54)

Area:       Cards, Payments & ATM
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     currencies,cards
Status:     nothing to build
"""

NAME = 'supported_cards_and_currencies'
LABEL = 54
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about which cards and currencies are supported.'
