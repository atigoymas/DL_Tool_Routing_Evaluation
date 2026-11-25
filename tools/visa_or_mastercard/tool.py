"""
visa_or_mastercard (label 73)

Area:       Cards, Payments & ATM
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     cards
Status:     nothing to build
"""

NAME = 'visa_or_mastercard'
LABEL = 73
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about whether a card is Visa or Mastercard.'
