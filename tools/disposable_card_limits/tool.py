"""
disposable_card_limits (label 29)

Area:       Cards, Payments & ATM
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     cards,fees
Status:     nothing to build
"""

NAME = 'disposable_card_limits'
LABEL = 29
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about limits on disposable virtual cards.'
