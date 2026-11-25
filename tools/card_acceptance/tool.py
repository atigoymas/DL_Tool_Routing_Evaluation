"""
card_acceptance (label 10)

Area:       Cards, Payments & ATM
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     cards
Status:     nothing to build
"""

NAME = 'card_acceptance'
LABEL = 10
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about where or under what conditions a card can be used.'
