# Demo video shot list (hard limit 5:00)

The narration column below is the caption text of `video/demo.mp4`, which `video/make_video.py` builds from
repository files (3:09); the voice was recorded over it and muxed in with ffmpeg. `video/NARRATION.md` has the time codes. The recording notes that follow describe a
live screen recording and are kept for reference.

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
| 1 | 0:00-0:20 | `README.md` top, then the Nature paper page for two seconds | "This is Project 2, task T1: use an AI agent system to reproduce a 2019 Nature paper. The paper says that large teams get more citations, and small teams do more disruptive work. I test the direction of these two trends on a sample from OpenAlex." |
| 2 | 0:20-1:00 | `design/figure1.png` full screen; point at each box in turn | "This is the system design. It has four agents: a Planner, a Collector, an Analyst and a Writer. A small harness runs them in order, checks each stage, and retries a failed stage at most twice. Every step is saved to disk." |
| 3 | 1:00-1:30 | `prompts/planner.md`, then `results/plan.md` scrolled to "Claims to reproduce" and "Acceptance checks" | "The Planner agent read the paper and wrote a plan. The plan lists the hypotheses to test and defines the disruption index. It also fixes the rule for a match before any data are analysed." |
| 4 | 1:30-2:20 | Terminal: `python -m pytest -q tests` (17 passed), then `python src/run_pipeline.py`; let the log scroll | "The disruption index has unit tests, and they pass. Now I run the whole pipeline with one command. The log shows each agent at work: planner, collector, analyst. Then the writer builds the report, about eleven seconds in total." |
| 5 | 2:20-2:55 | `artifacts/latest/collector/attempt_1/output.json`, then `data/manifest.json` at `validation_api_vs_local` and `online_runs` | "Every step leaves a record with its checks. The free OpenAlex API allows about a thousand requests a day, so the collector stops cleanly when the budget is used up. Local counts and server counts agree on all validation papers." |
| 6 | 2:55-3:40 | `results/fig_a_disruption_vs_team_size.png`, then `results/fig_b_citations_vs_team_size.png` | "Here is the result. The disruption percentile falls from about 58 for solo authors to about 36 for the largest teams. Citations rise with team size. Both trends match the direction in the paper." |
| 7 | 3:40-4:05 | `results/fig_c_robustness.png` | "This figure repeats the test in sub-samples. The direction is the same everywhere. One caveat: part of the disruption trend comes from citation counts." |
| 8 | 4:05-4:25 | `report/report.pdf`, scroll through the pages | "The Writer agent turns the results into a six-page PDF report. Every number in it is filled in from the results file." |
| 9 | 4:25-4:45 | `README.md` sections "What is incomplete" and "Limitations" | "What is incomplete: 1,535 of the 1,600 sampled papers are complete, because of the daily API limit. I tested only the direction of the findings, not their size. Thank you." |

Notes
- The pipeline run in shot 4 takes about 10 seconds; scroll back through the log while narrating so each stage is visible.
- Do not show `data/raw/` contents or any API key on screen.
