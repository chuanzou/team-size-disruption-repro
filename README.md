# Large teams develop, small teams disrupt: an agent-driven reproduction on OpenAlex

Project 2, task T1 of the coding test: use an LLM-based agent system to reproduce the main findings of
Wu, Wang & Evans, ["Large teams develop and small teams disrupt science and technology"](https://www.nature.com/articles/s41586-019-0941-9),
*Nature* 566, 378–382 (2019).

**Input question.** How does team size influence the balance between disruptive innovation and developmental
research in science and technology?

**Output.** [`report/report.pdf`](report/report.pdf) (5 pages), the scripts in `src/`, the intermediate data in
`data/` and `results/`, the agent prompts in `prompts/`, and the workflow figure in
[`design/figure1.pdf`](design/figure1.pdf) (Design Test, Option A).

**Result in one sentence.** On a stratified random sample of OpenAlex articles published 2000–2010, the
disruption index falls and 10-year citations rise as team size grows. This is the direction the paper reports,
and both confidence intervals exclude zero. Only the direction is tested; the magnitudes are not comparable
with the paper.

![Mean disruption percentile and raw disruption index by team size](results/fig_a_disruption_vs_team_size.png)

| Team size | n | Mean disruption percentile [95% CI] | Share with D > 0 | Median 10-year citations | Mean 10-year citations [95% CI] |
|---|---|---|---|---|---|
| 1 | 89 | 58.2 [51.9, 63.8] | 38% | 14 | 23.1 [17.5, 29.3] |
| 2 | 91 | 55.5 [49.9, 61.0] | 27% | 14 | 37.7 [21.8, 62.3] |
| 3 | 90 | 50.8 [45.1, 56.6] | 21% | 16 | 28.5 [20.2, 38.8] |
| 4 | 93 | 49.6 [43.9, 55.1] | 22% | 22 | 34.1 [25.9, 43.2] |
| 5 | 91 | 46.1 [40.1, 52.3] | 20% | 21 | 36.3 [27.6, 46.1] |
| 6–10 | 92 | 40.8 [34.8, 47.2] | 16% | 23 | 49.0 [34.5, 68.4] |
| 11–20 | 92 | 44.0 [39.0, 49.4] | 13% | 40 | 67.1 [50.6, 87.2] |
| 21+ | 92 | 34.6 [29.5, 39.8] | 8% | 36 | 119.4 [78.6, 169.9] |

Headline tests (population-weighted regression on log2 team size, bootstrap 95% CI):

- **H1, disruption falls with team size:** −6.0 percentile points per doubling of team size [−8.2, −3.7], n = 730. Verdict: match.
- **H2, citations rise with team size:** +0.25 in log(1 + c10) per doubling [+0.15, +0.35], n = 797. Verdict: match.

The full table of checks (controls, citation terciles, domains, periods, D without the NR term, sensitivity
runs) is in [`results/analysis_notes.md`](results/analysis_notes.md) and in the report.

## Setup and reproduction

Python 3.10 or newer. No API key and no network access are needed for the default run.

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
python -m pytest -q tests
```

```bash
python src/run_pipeline.py
```

`run_pipeline.py` runs Planner → Collector → Analyst → Writer on the cached data in well under a minute and
rewrites `data/works_sample.*`, everything in `results/`, `report/report.md` and `report/report.pdf`. The run
log and the per-stage inputs and outputs go to `artifacts/runs/<timestamp>/` and are mirrored to
`artifacts/latest/`.

`data/raw/` (the raw API responses, 21 MB) is not in git. On a fresh clone the Collector stage therefore
verifies the committed tables in `data/` against the hashes in `data/manifest.json` and uses them; with
`data/raw/` present it replays the cached responses and rebuilds the same tables byte for byte.

To extend the data set with live API calls (the collector continues where it stopped):

```bash
python src/run_pipeline.py --online
```

Optional environment variables for online runs: `OPENALEX_API_KEY` (a free key from
https://openalex.org/settings/api raises the daily budget about tenfold) and `OPENALEX_MAILTO`.

Single stages can be run on their own: `python src/collect_openalex.py`, `python src/analyze.py`,
`python src/build_report.py`, or `python src/run_pipeline.py --stages analyst,writer`.

## What works

- `python src/run_pipeline.py` runs end to end on the cached sample, offline, with gates and artifacts for
  every stage.
- Disruption index module `src/disruption.py` with 16 unit tests on a hand-made citation graph, including a
  test that the graph-based and the count-based computation agree.
- Collector with on-disk cache, retry with exponential backoff, rate limiting, credit-budget tracking and a
  clean stop; resumable. 1,600 focal papers sampled, 742 with complete counts, 32,098 citing works stored.
- Validation of the two computation paths: for 8 of 8 test papers the locally computed NF + NB and NB equal
  the server-side counts, and the focal paper is found in its own reference-citer set in 8 of 8 cases.
- Analysis following the Planner's acceptance checks: binned means with bootstrap 95% CIs, population-weighted
  regression slopes, a verdict for each of seven hypotheses plus four sensitivity runs, three figures.
- Report PDF generated from a template in which every number is a placeholder filled from
  `results/metrics.json`; the build fails on an unknown placeholder.
- Design figure (`design/figure1.pdf`, `.png`, source `design/make_figure1.py`).

## What is incomplete

- **Sample size.** 742 of the 1,600 sampled focal papers have complete counts (92–93 per team-size bin); the
  build spec asked for 1,000–2,000. The cause is the OpenAlex budget without an API key (about 1,000 list
  requests per day); the online run used 973 credits and stopped at the reserve. `--online` resumes the
  collection on a later day or with a key. All results in this repository are for the 742 papers.
- **Scope.** Papers only (no patents, no software); 2000–2010 only; direction of the findings only.
  Not attempted: the paper's within-author analysis, reference age and popularity, citation delay.
- **`--agent claude` is untested.** The harness can call the Claude Code CLI (`claude -p`) to regenerate the
  Planner's and Writer's text artifacts, but the CLI was not installed on the build machine, so this path has
  never been run. The default `--agent replay` path is the tested one.
- **The Collector and Analyst code was not written by separate subagents.** See "Agent design" below.
- **Plan figures 3–7** (extremes, citation terciles, domains, periods, D without NR) are condensed into one
  forest plot and table columns instead of one figure each.
- No demo video is in the repository; `video/SHOT_LIST.md` is the script for recording it.

## Main technical decisions

**OpenAlex instead of SciSciNet.** SciSciNet needs a very large bulk download. The OpenAlex API returns the
needed fields (authorships, reference lists, citing works) on demand, so a small, documented subset is enough.

**Subset definition.** OpenAlex works with `type: article`, `is_paratext: false`, publication year 2000–2010,
at least one lifetime citation, and 5–100 references. Stratified random sample: 200 papers per team-size bin
(1, 2, 3, 4, 5, 6–10, 11–20, 21+) drawn with the API's `sample` and `seed=42`, so that large teams are not
empty. The stratum population sizes are stored and used as weights (N_h / n_h) for pooled statistics and for
the disruption percentile, so pooled results refer to the population, not to the stratified sample.

**Citation window.** Fixed, 10 years, at year resolution: citing works published in years t to t+10.
Citations are counted in the same window (c10).

**How NF, NB and NR are obtained.** This is the main approximation question in a subset study, so it is
spelled out:

- NF and NB are computed locally from the downloaded citing works of each focal paper (id, year, reference
  list), in batches of up to 50 focal papers per query.
- NR is not approximated from the local pool. It comes from one exact server-side count per focal paper: the
  number of OpenAlex works in the window that cite at least one of its references (a single OR-filter query).
  NR = that count − 1 (the focal paper itself) − NB. This is why focal papers are limited to at most 100
  references: one filter can hold 100 ids.
- Focal papers with more than 500 lifetime citations are not downloaded. Their NF + NB and NB come from two
  further exact count queries (15 papers in the D analysis). This replaces the "cap on citers per paper" in the
  build spec: nothing is truncated.
- Consequence: within OpenAlex's coverage and at year resolution, D is exact for every analysed paper. The
  price is the reference-count filter (5–100) and one API request per paper, which is what limits the sample.

**Budget-aware collection.** Without a key, OpenAlex charges 1 credit per list request (1,000 per day, shared
per IP), does not allow cursor paging, and serves single-work lookups for free. The collector uses page-number
paging and accepts a batch only if the number of distinct works equals the server-side count. It processes
papers in waves of 25 per stratum and round-robin across strata, strictly in sample order, so the completed
set is a random prefix of every stratum and stays balanced wherever the budget stops.

**Statistics fixed before looking at results.** The Planner's plan fixes the verdict rule: "match" needs the
expected sign and a bootstrap 95% CI that excludes zero; expected sign with a CI that includes zero is
reported as "match, not resolved"; the opposite sign as "inconclusive" or "mismatch". The Analyst reports
every check, including the unresolved ones.

**Report as a template.** The Writer's text contains placeholders only; numbers and verdict sentences are
filled from `results/metrics.json` at build time. If the data set grows, the report is regenerated and cannot
disagree with the data.

## Agent design

![Agent workflow](design/figure1.png)

| Role | Prompt | What it does | Gate (checked by the harness) |
|---|---|---|---|
| Planner | `prompts/planner.md` | Reads the paper page and the task, writes `results/plan.md` (hypotheses, metric definitions, data needs, figure list, acceptance checks) and `artifacts/planner/paper_notes.md` | Plan exists with all seven sections and names NF, NB, NR, H1, H2 |
| Collector | `prompts/collector.md` | Runs `src/collect_openalex.py`: sample, citer download, count queries, validation, manifest | At least 200 complete papers, no stratum under 20, validation papers all agree |
| Analyst | `prompts/analyst.md` | Runs the unit tests, then `src/analyze.py`: D per paper, bins, figures, direction check against the plan | Tests pass, all outputs written, integrity checks pass; mismatches are passed on to the Writer, not hidden |
| Writer | `prompts/writer.md` | Renders `report/report_template.md` with `src/build_report.py` into `report/report.md` and `report/report.pdf` | No unknown or unresolved placeholders, 4–6 pages, verdict sentence and limitations present |

The harness (`src/run_pipeline.py`) runs the stages in order, retries a failing stage at most twice, logs
which agent did what, and writes `input.json` and `output.json` for every attempt. If the Analyst reports a
team-size bin with fewer than 30 papers and `--online` is set, the harness returns to the Collector once.

How the agents were actually used, stated plainly:

- The **Planner** and **Writer** text artifacts were written by Claude Code subagents working from the role
  prompts. The Planner read the Nature preview page and the arXiv preprint (the Nature full text is
  paywalled) and marked what it could not verify.
- The **Collector** and **Analyst** code was written and run by the lead Claude Code session acting in those
  roles, not by separate subagents: with about 1,000 API requests available for the day, exploratory
  agent-written API calls were not affordable. A separate Claude Code subagent then audited the analysis
  code and data independently; its findings are in `results/analyst_review.md`.
- The **design figure** was drawn by a Claude Code subagent (`design/make_figure1.py`).
- The default pipeline run (`--agent replay`) makes no LLM call: it re-runs the deterministic tools and
  reuses the agents' text artifacts. This is what makes the result reproducible without an LLM account.
- Excerpts of the agent prompts and replies and of the pipeline log are in
  [`prompts/TRANSCRIPT_EXCERPT.md`](prompts/TRANSCRIPT_EXCERPT.md); the step-by-step history is in
  [`docs/BUILD_LOG.md`](docs/BUILD_LOG.md).

## Repository layout

```
README.md               this file
requirements.txt        Python dependencies
prompts/                task.md, one prompt per role, TRANSCRIPT_EXCERPT.md
src/
  run_pipeline.py       harness: stages, gates, retries, artifacts
  openalex_client.py    cached, rate-limited, budget-aware API client
  collect_openalex.py   Collector tool
  disruption.py         disruption index (no third-party dependencies)
  analyze.py            Analyst tool: per-paper table, statistics, figures, direction check
  build_report.py       Writer tool: template -> report.md -> report.pdf
tests/                  unit tests for the disruption index
data/
  raw/                  cached API responses (gitignored)
  focal_papers.parquet  1,600 sampled focal papers with their reference lists
  citers.parquet        32,098 citing works (id, year, relevant references)
  ref_citer_counts.parquet  server-side counts used for NR
  works_sample.parquet / .csv   one row per focal paper: NF, NB, NR, D, team size, citations
  manifest.json         queries, strata, validation, request and credit usage, file hashes
results/                plan.md, figures, tables, metrics.json, direction_check.json, analysis notes and review
report/                 report_template.md, report.md, report.pdf
design/                 figure1.pdf, figure1.png, make_figure1.py
artifacts/              planner notes, collector log, latest pipeline run
docs/BUILD_LOG.md       build history
video/SHOT_LIST.md      script for the demo video
EMAIL_DRAFT.md          draft of the submission email
```

## Limitations

- **Small sample.** About 90 papers per bin. Sub-group results (single domains, citation terciles) are
  noisy; two of four domains have the expected sign but are not statistically resolved.
- **Subset bias.** Only articles with 5–100 references and at least one citation, 2000–2010. Papers with
  very short or very long reference lists are excluded, and reference count is itself related to D.
- **OpenAlex coverage.** OpenAlex indexes more citing works than Web of Science, which inflates NR and pushes
  raw D towards zero (mean D is about −0.005 here). This is why the percentile is the headline measure. The
  percentile is computed inside this sample, so its values are not comparable with the paper's.
- **Window.** Year resolution; a work published earlier in the same year as the focal paper counts as "later".
- **Team size** is the number of authorships; bins instead of single sizes above five authors.
- **Association, not causation.** No within-author comparison and no control for journal or sub-field.
- **Agent provenance.** As described above, two of the four roles were carried out by the lead session.

## Time spent (wall clock of the agent build session, 9 Dec 2026)

| Stage | Time |
|---|---|
| Environment and API probing, repo skeleton (C1) | 10 min |
| Disruption module and tests (C3) | 5 min |
| Collector, including one failed attempt and the fix (C2) | 20 min |
| Analysis and figures (C4) | 15 min |
| Harness and report builder (C5, C6) | 20 min |
| README, shot list, email draft, design figure (C7–C9) | 20 min |
