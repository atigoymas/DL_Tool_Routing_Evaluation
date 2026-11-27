# Implementation plan: final presentation

**Deck due:** Mon Nov 30, 11:59 pm (the uploaded file is final) · **Present:** Tue Dec 1, Group 5 is 4th · **Report due:** Thu Dec 10

Work is split **by model**. Each member owns one model: they run it, compute every metric for it, and present it.

| Member | Model | Runs | Analysis files (one per metric) | Results |
|---|---|---|---|---|
| 1 | Laya | `python runner.py --model laya` | `analysis/*/laya.py` | `results/*/laya.json` |
| 2 | Jev | `python runner.py --model jev` | `analysis/*/jev.py` | `results/*/jev.json` |
| 3 | LLM | `python runner.py --model llm` | `analysis/*/llm.py` | `results/*/llm.json` |
| 4 | Fallback agent (Jev→LLM, Laya→LLM) | `python prepare_dataset.py`, `python analyze.py` | `analysis/*/fallback.py` | `results/*/fallback.json` |

## How the analysis is organized

```
analysis/
├── common.py                    shared loading and saving
├── accuracy/    template.py  laya.py  jev.py  llm.py  fallback.py    slide 4
├── confidence/  template.py  laya.py  jev.py  llm.py  fallback.py    slide 5
├── failures/    template.py  laya.py  jev.py  llm.py  fallback.py    slide 6
├── fallback/    template.py  laya.py  jev.py  llm.py  fallback.py    slide 7
└── cost/        template.py  laya.py  jev.py  llm.py  fallback.py    cost and latency (slide 7)
```

**Cost uses real numbers:** Jev and the LLM report actual token counts per request, priced with the list prices in `data/prices.json` (sources and date included); Laya is priced as compute time on the equivalent AWS instance. `analysis/cost/template.py` is already implemented: just run your file.

- **`template.py`:** what the metric computes, its output format, and what it means for each model (stubs marked `TODO`). Each template has one implementer (see "Who implements what"); the output format changes only by agreement.
- **`<model>.py`:** names the model and runs the template. Run with `python -m analysis.<metric>.<model>`, e.g. `python -m analysis.confidence.laya`.
- **Output:** each run writes `results/<metric>/<model>.json`. `results/summary.json` (from `python analyze.py`) is the shared baseline.

## Who implements what

Everyone writes code, not just runs it. Each member implements **one metric template** (the shared logic every model uses), plus their model's adapter work. Then everyone runs all five metrics for their own model.

| Member | Implements | What that involves | Also implements |
|---|---|---|---|
| 1: Laya | `analysis/confidence/template.py` | ECE, AUROC, reliability bins; temperature scaling and isotonic recalibration (fit on val, report on test) | Laya warm-up in `models/laya.py`; frontend confidence indicator |
| 2: Jev | `analysis/accuracy/template.py` | Wilson intervals, exact McNemar vs. the LLM, Holm correction, draw-to-draw spread, breaking point | Client reuse and retries in `models/jev.py`; frontend routing steps |
| 3: LLM | `analysis/failures/template.py` | Error categories, similar vs. random, order flip rate, wording comparison, examples | `data/tools_variants/` + `runner.py --tools`; parsing and temperature in `models/llm.py`; frontend cost per reply |
| 4: Fallback agent | `analysis/fallback/template.py` | Policy simulation, threshold choice on val, trigger comparison (confidence, disagreement, either) | Thresholds loaded in `models/fallback_agent.py`, `--evaluate`, demo video; frontend threshold slider |

`analysis/cost/template.py` is already implemented (real token counts and list prices).

## How the frontend works

Every member does one small frontend task (in their section below), so everyone understands how a chat message becomes a bank action:

```
frontend/components/Chat.tsx       the chat page: router menu, messages, Confirm/Cancel, detail line
  → frontend/lib/api.ts             POST /api/chat {message, router}; forwarded by frontend/next.config.mjs
  → app.py  chat()                  login session, then routing
  → models/fallback_agent.py route() Jev/Laya/LLM alone, or jev_llm / laya_llm (confidence ≥ t, else LLM)
  → tools/<intent>/tool.py          lookup() or prompt()/run(): reads and changes data/bank.db
  ← reply, intent, confidence, answered_by, threshold, steps[]  → shown under each reply
```

Run it: `python app.py`, then `cd frontend && npm install && npm run dev`, open http://localhost:3000 (customer001@example.com / demo1234). Before you start, send "I lost my card." in each router mode and read the detail line under the reply.

The flow page (http://localhost:3000/flow) runs one message through all five variants live. Scroll down for the **comparison section**: one panel per analysis, models side by side, read from `results/<metric>/<model>.json` (`GET /api/results`). Each panel is its own file in `frontend/components/compare/`, owned by the member who implements that analysis; it has one starter row and a TODO list of rows to add. Until a result file exists, its cell shows the command to run.

| Panel file | Owner |
|---|---|
| `frontend/components/compare/AccuracyPanel.tsx` | Jev owner |
| `frontend/components/compare/ConfidencePanel.tsx` | Laya owner |
| `frontend/components/compare/FailuresPanel.tsx` | LLM owner |
| `frontend/components/compare/FallbackPanel.tsx` | Fallback-agent owner |
| `frontend/components/compare/CostPanel.tsx` | done (cost analysis is already implemented) |

## Grader feedback checklist

| Feedback | Covered by |
|---|---|
| How intents become tools; how candidate sets are built | `data/tools.json`, `prepare_dataset.py`, report method section |
| Similarity of the competing tools, not just their number | similar vs. random distractors (`analysis/failures`) |
| Repeated candidate sets; varied tool order | 2 draws + reordered copy (`analysis/accuracy`, `analysis/failures`) |
| Verify model access; what confidence means | all models called live; each owner writes the meaning (Laya, Jev) |
| Thresholds on validation, evaluated on held-out data | 40/60 val/test split (`analyze.py`, `analysis/fallback`) |
| Accuracy, latency, cost, share sent to the LLM | `analysis/fallback`, `analysis/cost` (real token counts and prices) |
| Optional: error categories, compared across the models | `analysis/failures`, reviewed against real errors by each owner |
| Optional: tool descriptions, order, ambiguous requests | wording variants (LLM owner), reorder copy, hand-labeled ambiguous errors (fallback owner) |
| Optional: does confidence help identify these errors? | mean confidence per error category (`analysis/failures`) |
| References | BFCL, Why Do Multi-Agent LLM Systems Fail?, On Calibration (cited in the report) |

## Rules

- Everyone runs on the same `data/test_cases.json` (already generated: 1,800 cases from `data/test_data/banking77_test.json`). Don't regenerate it.
- Each member edits only the files listed under **Implement** and **Frontend task** in their section, plus their own run and result files. `frontend/components/Chat.tsx` is shared by all four frontend tasks: keep each change in its own component or function and merge one pull request at a time. Anything else (for example `analysis/common.py`) changes through a small pull request.
- The deck is edited by hand: each member puts their own numbers into the `[ __ ]` slots on the results slides (the speaker notes name the file and field).

---

## Member 1: Laya

**Implement**

| File | Change |
|---|---|
| `analysis/confidence/template.py` | Write `metrics()` (ECE, AUROC, errors at confidence ≥ 0.8, reliability bins), `fit_temperature()`, `fit_isotonic()`, and the val→test split in `run()`. Make `MEANING` a dict per model and fill in Laya's entry. |
| `models/laya.py` | Add `warmup()` (load the model and make one prediction before timing) |
| `runner.py` | Call `warmup()` before the first timed Laya prediction (small pull request) |

**Run**

```bash
python runner.py --model laya --limit 10
python runner.py --model laya
python -m analysis.accuracy.laya
python -m analysis.confidence.laya
python -m analysis.failures.laya
python -m analysis.fallback.laya
python -m analysis.cost.laya
```

**Produces:** `results/runs/laya.json`, `results/{accuracy,confidence,failures,fallback,cost}/laya.json`

**Frontend task: confidence indicator**

| File | Change |
|---|---|
| `frontend/components/Chat.tsx` | In `RouteInfo`, show the first router's confidence as a small bar (0–100%), with a tick at the threshold `t`; colour it amber when it falls below `t` (that is when the LLM took over) |
| `frontend/app/globals.css` | Styles for the bar, using the existing black-and-white variables |

Done when: in `laya_llm` mode, "My card still hasn't arrived after 2 weeks." shows Laya's confidence bar next to its threshold.

`frontend/components/compare/ConfidencePanel.tsx`: add the TODO rows (meaning, AUROC, errors at ≥ 0.8, ECE after recalibration). Done when the Confidence panel on /flow shows them for every model that has run.

**Also**
- [ ] Review about 20 of Laya's real errors (from `results/failures/laya.json`); if the categories miss a pattern, note it for Member 3
- [ ] Deck: Laya's numbers on slides 4–7; present slide 10 (takeaway)
- [ ] Report: Laya's numbers in Table 1 and one sentence on what Laya's confidence means

## Member 2: Jev

**Implement**

| File | Change |
|---|---|
| `analysis/accuracy/template.py` | Write `accuracy_by_tools()` (95% Wilson intervals), `draw_spread()`, `mcnemar()` (exact, Holm-corrected), `breaking_point()`, and the fallback-policy rows in `run()` |
| `models/jev.py` | Reuse one `TypeSafeClient` across calls; retry rate-limit and timeout errors 3 times with backoff and return `"retries"` |
| `analysis/confidence/template.py` | Fill in Jev's entry in `MEANING` (after Member 1 makes it a dict) |
| `README.md` | Add the name of Jev's API key setting to the credentials list |

**Run**

```bash
python runner.py --model jev --limit 10
python runner.py --model jev
python -m analysis.accuracy.jev
python -m analysis.confidence.jev
python -m analysis.failures.jev
python -m analysis.fallback.jev
python -m analysis.cost.jev
```

**Produces:** `results/runs/jev.json`, `results/{accuracy,confidence,failures,fallback,cost}/jev.json`

**Frontend task: routing steps**

| File | Change |
|---|---|
| `frontend/components/Chat.tsx` | Under each reply, add a "Show routing steps" toggle that lists every step in `steps[]`: router, tool it picked, confidence and latency, so a fallback shows both Jev's pick and the LLM's |
| `frontend/lib/api.ts` | Nothing new needed: `RouteStep` already has these fields; read it to see the data shape |

Done when: in `jev_llm` mode, a message that falls back shows two steps (Jev, then the LLM) with their latencies.

`frontend/components/compare/AccuracyPanel.tsx`: add the TODO rows (accuracy at each tool count, breaking point, draw spread, McNemar vs. the LLM). Done when the Accuracy panel on /flow shows them for every model that has run.

**Also**
- [ ] Review about 20 of Jev's real errors; note patterns for Member 3
- [ ] Deck: Jev's numbers on slides 4–7
- [ ] Report: Jev's numbers in Table 1 and one sentence on what Jev's confidence means

## Member 3: LLM

Start the full LLM run first: it takes about 2 hours.

**Implement**

| File | Change |
|---|---|
| `analysis/failures/template.py` | Write `categories()`, `similar_vs_random()`, `order_sensitivity()`, `wording()`, `examples()`, and fill `top_confusions` in `run()` |
| `data/tools_variants/short.json`, `data/tools_variants/detailed.json` | New: all 77 tools with short (2–4 words) and detailed (two sentences) descriptions; same keys and labels as `data/tools.json` |
| `runner.py` | Add `--tools <path>` (use other descriptions) and save to `results/runs/<model>_<variant>.json` (small pull request) |
| `models/llm.py` | `temperature=0`, small `max_tokens`, create the client once; normalize the reply (quotes, backticks, case) before rejecting it, and return the raw reply as `"raw"`; retries as in `models/jev.py` |
| `models/llm.py` *(optional)* | A confidence for the LLM (log-probabilities, or agreement over 5 samples) |

**Run**

```bash
python runner.py --model llm --limit 10
python runner.py --model llm
python runner.py --model llm --tools data/tools_variants/short.json      # and detailed.json; also run Laya and Jev on both
python -m analysis.accuracy.llm
python -m analysis.confidence.llm
python -m analysis.failures.llm
python -m analysis.fallback.llm
python -m analysis.cost.llm
```

**Produces:** `results/runs/llm.json`, `results/runs/<model>_short.json`, `results/runs/<model>_detailed.json`, `results/{accuracy,confidence,failures,fallback,cost}/llm.json`

**Frontend task: cost per reply**

| File | Change |
|---|---|
| `models/fallback_agent.py` | In `call_model()`, also return `input_tokens` and `output_tokens` from the model's result (Jev and the LLM already return them) |
| `app.py` | In `chat()`, price each step with `data/prices.json` (same rule as `analysis/cost/template.py`) and return `cost_usd` for the reply |
| `frontend/lib/api.ts`, `frontend/components/Chat.tsx` | Add `cost_usd` to `ChatResult` and show it in the detail line, e.g. "$0.00021" |

Done when: the same message shows a visibly higher cost in `llm` mode than in `jev` mode.

`frontend/components/compare/FailuresPanel.tsx`: add the TODO rows (similar-intent share, similar vs. random, top confusion, wording effect). Done when the Failures panel on /flow shows them for every model that has run.

**Also**
- [ ] Combine the error reviews from Members 1 and 2 with your own; adjust the categories in `analysis/failures/template.py` if a pattern is missing
- [ ] Deck: the LLM's numbers on slides 4–7, the failures slide (6); present slide 9 (advantages and limitations)
- [ ] Report: the LLM's numbers in Table 1, the error-analysis paragraph, and the limitations section

## Member 4: Fallback agent

**Status:** code done (fallback analysis, thresholds from `results/summary.json`, `--evaluate`, threshold slider, Fallback panel). Left: run the commands below once Members 1–3 have pushed their runs, hand-label `results/fallback/hard_cases.csv`, and the items under **Also**.

**Implement**

| File | Change |
|---|---|
| `analysis/fallback/template.py` | Write `simulate()`, `choose_threshold()` (on val), and `run()` for every model: first-router curve and test results for Laya and Jev, the LLM-alone reference, and the trigger comparison (Jev confidence, Laya confidence, disagreement, either) for `fallback` |
| `models/fallback_agent.py` | Read both chosen thresholds from `results/summary.json` (`fallback.jev.chosen_threshold`, `fallback.laya.chosen_threshold`), keeping the current values as defaults; add `--evaluate` to run both fallback modes live on 30 test cases and compare with the simulated numbers |
| `analysis/accuracy/fallback.py` … `analysis/cost/fallback.py` | Already set up: run them |

**Run**

```bash
python prepare_dataset.py            # already run once (1,800 cases); rerun only if prepare_dataset.py changes
python analyze.py                    # after the three model runs: writes results/summary.json
python -m analysis.accuracy.fallback
python -m analysis.confidence.fallback
python -m analysis.failures.fallback
python -m analysis.fallback.fallback
python -m analysis.cost.fallback
python models/fallback_agent.py --evaluate
python analysis/make_figures.py      # report figure
```

**Produces:** `data/test_cases.json`, `results/summary.json`, `results/{accuracy,confidence,failures,fallback,cost}/fallback.json`, `report/figures/routing.pdf`

**Frontend task: threshold slider**

| File | Change |
|---|---|
| `frontend/components/Chat.tsx` | When a fallback mode (`jev_llm`, `laya_llm`) is selected, show a slider for `t` (0.50–0.95, default = the chosen threshold) |
| `frontend/lib/api.ts` | Send `threshold` with each chat request |
| `app.py` | Read `threshold` from the request (validate 0–1) and pass it to `route(..., threshold=...)` |

Done when: raising `t` makes the same message fall back to the LLM, which is useful live in the demo video.

`frontend/components/compare/FallbackPanel.tsx`: add the TODO rows (test accuracy with fallback, LLM share and calls per 1,000, latency, best trigger). Done when the Fallback panel on /flow shows them for both fallback modes.

**Also**
- [ ] Hand-label every error that all three models get wrong as *ambiguous request*, *likely mislabeled* or *genuinely hard*; give the counts to Member 3 for the report
- [ ] Demo: record a 30-second video (“I lost my card” with confirmation, then one LLM fallback) and insert it into the video placeholder on slide 8
- [ ] Deck: slides 1–3, the fallback slide (7) and slide 8; check that every `[ __ ]` slot is filled
- [ ] Report: fallback results, the contribution statement, any remaining red `\pending{}` slots; compile on Overleaf with the NeurIPS template and submit

---

## Presenting (under 6 minutes)

| Slides | Who | Time |
|---|---|---|
| 1–3: title, question, routing variants | Member 4 | 1:00 |
| 4–6: accuracy, confidence, failures | Members 1, 2, 3 each present their model's numbers | 3:00 |
| 7–8: fallback, demo | Member 4 | 1:15 |
| 9: advantages and limitations | Member 3 | 0:15 |
| 10: deployment takeaway | Member 1 | 0:15 |

Each member answers questions about their model and the template they implemented.
