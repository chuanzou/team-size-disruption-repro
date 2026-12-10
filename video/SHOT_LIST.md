# Demo video shot list (target 4:40, hard limit 5:00)

Recording setup: one terminal (font 16 pt or larger, repo root, venv activated) and one editor/preview window
with the repo open. Record at 1080p. Speak the narration lines roughly as written; the numbers in them are
the ones in `results/metrics.json` on the day of the build, so re-read them from the table if you re-run with
more data.

Before recording: run `python src/run_pipeline.py` once so everything is warm, clear the terminal, and open
these files in tabs in this order: `design/figure1.png`, `prompts/planner.md`, `results/plan.md`,
`artifacts/latest/pipeline.log`, `artifacts/latest/collector/attempt_1/output.json`, `data/manifest.json`,
`results/fig_a_disruption_vs_team_size.png`, `results/fig_b_citations_vs_team_size.png`,
`results/fig_c_robustness.png`, `report/report.pdf`, `README.md`.

| # | Time | On screen | Narration |
|---|------|-----------|-----------|
| 1 | 0:00-0:20 | `README.md` top, then the Nature paper page for two seconds | "This is Project 2, task T1: use an LLM agent system to reproduce Wu, Wang and Evans, 2019, 'Large teams develop and small teams disrupt'. The question is how team size relates to disruptive versus developmental work." |
| 2 | 0:20-1:00 | `design/figure1.png` full screen; point at each box in turn | "The system has four roles: a Planner, a Collector, an Analyst and a Writer. Each has its own prompt file. A small harness, run_pipeline.py, runs them in order, checks a gate after every stage, retries a failed stage at most twice, and writes the inputs and outputs of every attempt to disk. The Collector talks to the OpenAlex API; the Analyst checks the results against the paper's expected directions before the Writer is allowed to run." |
| 3 | 1:00-1:30 | `prompts/planner.md`, then `results/plan.md` scrolled to "Claims to reproduce" and "Acceptance checks" | "The Planner agent read the paper's public page and the preprint and wrote this plan: seven checkable hypotheses, the definition of the disruption index, the data needs, and a verdict rule that was fixed before any data were analysed." |
| 4 | 1:30-2:20 | Terminal: `python -m pytest -q tests` (17 passed), then `python src/run_pipeline.py`; let the log scroll | "The disruption index has unit tests on a hand-made citation graph. Now the whole pipeline, end to end, on the cached data. You can see which agent is doing what: planner gate, collector replaying the cached OpenAlex responses, analyst running the tests, computing D for each paper and checking direction, writer building the PDF." |
| 5 | 2:20-2:55 | `artifacts/latest/collector/attempt_1/output.json`, then `data/manifest.json` at `validation_api_vs_local` and `online_runs` | "Every attempt leaves a record: inputs with hashes, gate checks, outputs. The manifest records the API budget. Without an API key OpenAlex allows about a thousand list requests a day, so the collector batches downloads, uses one exact count query per paper for the NR term, and stops cleanly when the budget is used up. Local and server-side counts agree on all eight validation papers." |
| 6 | 2:55-3:40 | `results/fig_a_disruption_vs_team_size.png`, then `results/fig_b_citations_vs_team_size.png` | "The result. Left: the mean disruption percentile falls from about 58 for solo authors to about 36 for teams of more than twenty. Right: citations within ten years rise with team size. Both trends go in the direction the paper reports, and both confidence intervals exclude zero." |
| 7 | 3:40-4:05 | `results/fig_c_robustness.png` | "The same slopes in sub-samples: with controls for reference count, year and field, by citation tercile, by domain, by period, and for a variant of D without the NR term. The sign is the same everywhere. Two caveats are in the report: about a third of the disruption slope goes away when citations are held fixed, and in the physical and life sciences the slope is not statistically resolved at this sample size." |
| 8 | 4:05-4:25 | `report/report.pdf`, scroll through the pages | "The Writer turns this into the PDF report. The text is a template: every number is filled in from metrics.json at build time, so the report cannot drift from the data." |
| 9 | 4:25-4:45 | `README.md` sections "What is incomplete" and "Limitations" | "What is incomplete: 1,535 of the 1,600 sampled papers have complete counts; collecting them took two daily API budgets, and the collector can resume to finish the rest. Only papers are covered, not patents or software, and only the direction of the findings is tested, not their size. Thank you." |

Notes
- The pipeline run in shot 4 takes about 10 seconds; scroll back through the log while narrating so each stage is visible.
- Do not show `data/raw/` contents or any API key on screen.
