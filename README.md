# Toolbox and Its Limits: Evaluating Tool Routing as the Tool Space Grows

## Overview

This project studies tool-routing performance in **Laya** and **Jev**, using a general-purpose **LLM as a baseline**.

We use the **Banking77** dataset and treat each banking intent as a possible tool. We want to understand how increasing the number of available tools affects the model's ability to select the correct tool and whether confidence reflects incorrect decisions.

No model training or fine-tuning is required. We use pretrained models and evaluate them through inference.

## Research Question

> **As the number of available tools increases, at what point does tool-selection performance begin to degrade for Laya and Jev compared with an LLM baseline, and do their confidence scores reliably reflect these failures?**

## Experiment

Each model will receive the same user request and the same set of candidate tools.

For example:

```text
User request:
"The ATM kept my card."

Candidate tools:
- atm_support
- card_not_working
- card_swallowed
- cash_withdrawal_charge
- cash_withdrawal_not_recognised

Correct tool:
card_swallowed
```

We will increase the number of available tools:

```text
5 → 10 → 20 → 40 → 77
```

The correct tool will always be included. The other tools will act as competing choices.

We will use multiple candidate sets and vary the order of the tools to check whether our results are consistent.

## Baseline Analysis

Our initial analysis focuses on two things:

1. **Accuracy:** How does routing accuracy change as the number of available tools increases?
2. **Confidence:** When Laya or Jev makes a wrong prediction, does its confidence decrease or does the model remain confident?

The LLM will mainly be used as an accuracy baseline.

## Current Work

We are currently:

- representing Banking77 intents as tools with shared descriptions;
- creating candidate sets for different tool-space sizes;
- setting up Laya, Jev, and the LLM;
- checking what confidence scores Laya and Jev provide;
- building a shared evaluation pipeline;
- running initial accuracy and confidence experiments.

## Next Step

After the baseline experiment, we plan to test a **confidence-based fallback**.

If Laya or Jev has low confidence in its prediction, the request will be sent to the LLM.

The confidence threshold will be selected using validation data and evaluated on held-out test examples.

We will compare:

- accuracy;
- latency;
- cost;
- percentage of requests sent to the LLM.

## Optional Future Work

If time permits, we may further investigate why routing failures happen.

Possible areas include:

- **Similar tools:** whether the model confuses tools with similar purposes.
- **Ambiguous requests:** whether unclear user requests make routing more difficult and whether confidence reflects this uncertainty.
- **Tool descriptions:** whether changing how a tool is described affects the selected tool.
- **Tool ordering:** whether changing the order of the available tools affects the prediction.
- **High-confidence errors:** cases where the model selects the wrong tool while remaining highly confident.

The exact failure analysis will depend on what we observe in the baseline experiments.

## Reproducing the results

All commands run from the repository root (Python 3.12).

```bash
pip install -r requirements.txt
```

Credentials, set in the terminal (no `.env` file needed):

- LLM baseline: `CREATEAI_SERVICE_TOKEN`
- Jev: the key read by `typesafe-sdk` (see `models/jev.py`)
- Laya: none; it runs locally and downloads its checkpoint on first use

| Step | Who | Command | Output |
|---|---|---|---|
| 1. Build test cases from Banking77 (random draws, reordered copies, similar distractors, val/test split) | fallback-agent owner, once | `python prepare_dataset.py` | `data/test_cases.json` |
| 2a. Quick check that your model works | each member | `python runner.py --model <laya\|jev\|llm> --limit 10` | `results/runs/<model>.json` |
| 2b. Full run (resumes if interrupted) | each member | `python runner.py --model <laya\|jev\|llm>` | `results/runs/<model>.json` |
| 3. Accuracy (95% CI), calibration, AUROC, controlled comparisons, error categories, fallback thresholds | fallback-agent owner | `python analyze.py` | `results/summary.json` |
| 4. Each member's metrics for their model (accuracy, confidence, failures, fallback, cost) | each member | `python -m analysis.<metric>.<laya\|jev\|llm\|fallback>` | `results/<metric>/<model>.json` |
| 5. Report figure | fallback-agent owner | `python analysis/make_figures.py` | `report/figures/routing.pdf` |

Without `results/runs/`, `analyze.py` uses the pilot run in `results/results.json`. Cost and latency per model: `python -m analysis.cost.<laya|jev|llm|fallback>`, using real token counts from each API and the list prices (with sources) in `data/prices.json`. `analyze.py` chooses the fallback threshold on the `val` split and reports it on the `test` split when the test cases have a `split` field; otherwise it marks the results as in-sample.

## Banking support agent (demo)

A demo bank with all 77 Banking77 intents as working tools (`tools/<tool>/tool.py`), routed by `models/fallback_agent.py` in one of two fallback modes: Jev first or Laya first, with the LLM taking over below a confidence threshold. All data is synthetic.

```bash
python app.py                                  # API on http://localhost:8000
cd frontend && npm install && npm run dev      # chat on http://localhost:3000 (customer001@example.com / demo1234)
python models/fallback_agent.py                # route messages from the terminal with any model
python -m tools                        # check all 77 tools
```
