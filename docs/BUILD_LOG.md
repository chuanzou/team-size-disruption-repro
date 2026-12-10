# Build log

Times are US Eastern (EST), 9 Dec 2026, taken from file and log timestamps. One line per step.

- 12:08 Probed the environment (Python 3.12, uv, git, graphviz; no `claude` CLI on PATH, no ANTHROPIC_API_KEY).
- 12:10 Probed the OpenAlex API. Finding: without an API key the budget is 1,000 credits per day shared per IP;
  list requests cost 1 credit, single-work lookups cost 0. This drives the collection design (batched citer
  downloads, one exact count query per focal paper for NR, budget-aware resumable collector).
- 12:13 C1 done: repo skeleton, `.venv` (uv, Python 3.12), `requirements.txt`, `.gitignore`, role prompts. Commit.
- 12:13 Started two Claude Code subagents in the background: Planner (plan) and a figure agent (design figure).
- 12:15 C3 done: `src/disruption.py` and 16 unit tests on a hand-made citation graph, all passing.
- 12:17 C2 step 1: stratified focal sample drawn (8 strata x 200 papers, 16 credits).
- 12:18 Planner agent delivered `results/plan.md` and `artifacts/planner/paper_notes.md`. It read the Nature
  preview page and the arXiv preprint and proposed seven hypotheses and a verdict rule.
- 12:19 First online collection attempt failed with HTTP 401: cursor paging needs an API key (cost: 1 credit).
  Fix: page-number paging, which works without a key, plus a completeness check (distinct ids == server count).
- 12:27 C2 done: the online run used 973 credits and stopped cleanly at the reserve. 742 of 1,600 sampled focal
  papers have complete counts (92-93 per stratum); 32,098 citing works stored. Validation: local NF + NB and NB
  equal the server-side counts for 8 of 8 test papers.
- 12:28 C4 first pass: `src/analyze.py` implements the plan's acceptance checks; H1 and H2 both "match".
  Started the Writer subagent and an independent review subagent in the background.
- 12:29 C8 done: design figure delivered by the figure agent (`design/figure1.pdf`, `.png`); the lead added two
  descriptor lines and corrected the artifact path in the harness band.
- 12:30 C5: `src/run_pipeline.py` (stages, gates, at most 2 retries, per-attempt artifacts) and
  `src/build_report.py` (template to Markdown to PDF). Offline replay rebuilds the data tables byte for byte.
  A fresh `git clone` without `data/raw/` runs from the committed tables.
- 12:32 Lead found a selection problem: the citation analysis included papers whose highly cited neighbours
  were still waiting for count queries. Fixed by using complete papers only.
- 12:36 Review agent delivered `results/analyst_review.md`. It reproduced both headline slopes independently and
  recomputed NF/NB from the raw cache (0 mismatches in 782 papers). Findings applied: population weights in the
  H3 comparison (its disruption half is now "match, not resolved"), weight denominators, citation-controlled
  slopes H1d and H1e, exclusion of self-records among citers (17th unit test), limitations text.
- 12:43 Writer agent returned the report template as text (its file write was refused by the tool sandbox); the
  lead saved it verbatim to `report/report_template.md`, then fixed table column widths, the weight column of the
  accounting table and an axis label that the Writer had flagged. C6 done: `report/report.pdf`, 6 pages.
- 12:46 Full pipeline run end to end in about 9 seconds, all gates passing. Retry path exercised on purpose by
  hiding the report template: three attempts logged, then a clean failure. C7 README finalised (its results
  block is rewritten by the Writer stage). C9 done: `video/SHOT_LIST.md`, `EMAIL_DRAFT.md`.
- 15:27 Commit author name corrected (it carried a pasted shell line from the global git config); repository
  published at https://github.com/chuanzou/team-size-disruption-repro and the links added to `EMAIL_DRAFT.md`.
- 16:57 A wait script for the budget reset started the online run early: one free lookup returned the header
  `x-ratelimit-remaining: 1000` while the real budget was 6. Cost: 1 credit, one more complete paper (743).
  Nothing committed. The script now also requires the reset time and two consecutive readings.
- 19:01-19:10 Top-up after the reset at 00:00 UTC: 994 requests, no retries or errors, clean stop at the reserve.
  1,535 of 1,600 papers complete (191-192 per stratum), 60,425 citing works. Collector and Analyst gates passed;
  H1 -5.22 [-6.78, -3.65], H2 +0.250 [+0.181, +0.321], overall verdict unchanged (match). H3 (top 10% of D) is
  now resolved.
- 19:10 The Writer gate failed three times: the report had grown to 7 pages (one line over). The harness stopped
  as designed. Body line spacing reduced from 13.2 to 12.9 pt; the report is 6 pages again.
- 19:11-19:20 Second independent audit on the enlarged data (addendum in `results/analyst_review.md`); fixed
  numbers in the README, shot list and email draft updated; fresh-clone acceptance run repeated.

## Not done

- The last 65 of the 1,600 sampled papers (needs a third daily budget or a free API key).
- A live run of `--agent claude` (no Claude Code CLI on the build machine).
- A live screen recording of the pipeline. The picture of `video/demo.mp4` is generated by `video/make_video.py`
  from repository files (21:50); the candidate's voice narration was recorded over it and added at 22:15, after
  the 22:00 deadline. The version in the repository at 22:00 was the same video without sound.
