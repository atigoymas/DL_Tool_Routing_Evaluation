# Toolbox and Its Limits: Evaluating Tool Routing as the Tool Space Grows

Course project (CSE 598, Group 5). We compare two pretrained routers, **Laya** and **Jev**, with a general-purpose **LLM baseline** (GPT-5.6 Luna) on **Banking77**, where each of the 77 banking intents is a tool. Nothing is trained or fine-tuned: all models are used through inference.

**Question.** As the number of candidate tools grows (5, 10, 20, 40, 77), when does tool-selection accuracy degrade for Laya and Jev compared with the LLM, and does their confidence warn us when they are wrong? We also test a confidence-based fallback that sends low-confidence requests to the LLM.

![Evaluation pipeline: each router sees the same k candidate tools; in a fallback variant the LLM answers only when the router's confidence is below the threshold t](docs/architecture.png)

## Models

- **Laya** (`laya` 0.3.26): a local, non-autoregressive "System 1" decision engine that returns calibrated probabilities. Runs on CPU or GPU and downloads its checkpoint on first use (<https://huggingface.co/convaiinnovations/laya>).
- **Jev** (`typesafe-sdk` 0.7.2): a hosted TypeSafe AI router (<https://typesafe.ai>). We call `system_one` with a `Choice` question and read `answer.choice` (prediction) and `answer.confidence`.
- **LLM baseline**: `openai/gpt5_6_luna`, prompted to return one tool name at temperature 0. It gives no confidence score.

All models receive the same request, the same candidate tools and the same one-sentence descriptions (`data/tools.json`). Banking77 labels are the ground truth.

## Experiment

- 100 Banking77 test messages (seed 0, `SEED = 0` in `prepare_dataset.py`), each run at 5, 10, 20, 40 and 77 candidate tools. The correct tool is always included; the rest are random distractors.
- Two independent distractor draws per message and size (1,000 random cases), plus reordered copies (500 pairs), similar-distractor sets (300 cases), and short and detailed description variants. 1,800 cases per description set.
- Messages are split 40 validation / 60 test. The fallback threshold is chosen on validation only and reported on the 600 test cases.

## Results

![Accuracy vs. tool count, calibration, confidence on right vs. wrong answers, and test accuracy with the fallback](docs/results.png)

The report and slides use the numbers in `results/summary.json`. Raw predictions for every model and description set are committed in `results/runs/`, so all results can be reproduced without API keys.

## Reproducing the results

### Reproduce the report numbers without API keys

```bash
pip install -r requirements.txt
python analyze.py                    # reads the committed results/runs/*.json, writes results/summary.json
for m in laya jev llm fallback; do python -m analysis.cost.$m; done   # cost and latency table
python analysis/make_figures.py      # writes report/figures/routing.pdf (folder is created if missing)
```

`analyze.py` produces accuracy, calibration, AUROC, controlled comparisons, error categories and fallback thresholds. Cost, latency and the per-member metrics come from `python -m analysis.<metric>.<model>` (step 4 below). The committed `results/runs/` files are used by default; `results/results.json` (a small pilot) is only a fallback when `results/runs/` is empty. Re-running the models themselves needs the credentials below.

All commands run from the repository root (Python 3.12).

To re-run the models themselves you also need credentials, set in the terminal (no `.env` file needed):

- LLM baseline: `CREATEAI_SERVICE_TOKEN`
- Jev: `TYPESAFE_API_KEY` (read by `typesafe-sdk`)
- Laya: none; it runs locally and downloads its checkpoint on first use

| Step | Who | Command | Output |
|---|---|---|---|
| 1. Build test cases from Banking77 (random draws, reordered copies, similar distractors, val/test split) | fallback-agent owner, once | `python prepare_dataset.py` | `data/test_cases.json` |
| 2a. Quick check that your model works | each member | `python runner.py --model <laya\|jev\|llm> --limit 10` | `results/runs/<model>.json` |
| 2b. Full run (resumes if interrupted) | each member | `python runner.py --model <laya\|jev\|llm>` | `results/runs/<model>.json` |
| 3. Accuracy (95% CI), calibration, AUROC, controlled comparisons, error categories, fallback thresholds | fallback-agent owner | `python analyze.py` | `results/summary.json` |
| 4. Each member's metrics for their model (accuracy, confidence, failures, fallback, cost) | each member | `python -m analysis.<metric>.<laya\|jev\|llm\|fallback>` | `results/<metric>/<model>.json` |
| 5. Report figure | fallback-agent owner | `python analysis/make_figures.py` | `report/figures/routing.pdf` |

Cost and latency per model: `python -m analysis.cost.<laya|jev|llm|fallback>`, using real token counts from each API and the list prices (with sources) in `data/prices.json`. `analyze.py` chooses the fallback threshold on the `val` split and reports it on the `test` split when the test cases have a `split` field; otherwise it marks the results as in-sample.

## Banking support agent (demo)

A demo bank with all 77 Banking77 intents as working tools (`tools/<tool>/tool.py`), routed by `models/fallback_agent.py` in one of two fallback modes: Jev first or Laya first, with the LLM taking over below a confidence threshold. All data is synthetic.

```bash
python app.py                                  # API on http://localhost:8000
cd frontend && npm install && npm run dev      # chat on http://localhost:3000 (customer001@example.com / demo1234)
python models/fallback_agent.py                # route messages from the terminal with any model
python -m tools                        # check all 77 tools
```
