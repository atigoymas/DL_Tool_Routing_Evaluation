"""
atm_support (label 3)

Area:       Cards, Payments & ATM
Type:       informational. No handler needed: the policy answer in data/bank.sql (intents table) is the reply.
Tables:     atm_locations
Status:     nothing to build
"""

NAME = 'atm_support'
LABEL = 3
# What Jev / Laya / the LLM see when choosing a tool. Exported to data/tools.json.
DESCRIPTION = 'Questions about ATM availability, compatibility, or supported ATM usage.'
