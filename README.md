# Large teams develop, small teams disrupt: an agent-driven reproduction on OpenAlex

Project 2, task T1 of the coding test: use an LLM-based agent system to reproduce the main findings of
Wu, Wang & Evans, ["Large teams develop and small teams disrupt science and technology"](https://www.nature.com/articles/s41586-019-0941-9),
*Nature* 566, 378–382 (2019).

**Input question.** How does team size influence the balance between disruptive innovation and developmental
research in science and technology?

**Output.** [`report/report.pdf`](report/report.pdf) (6 pages), the scripts in `src/`, the intermediate data in
`data/` and `results/`, the agent prompts in `prompts/`, and the workflow figure in
[`design/figure1.pdf`](design/figure1.pdf) (Design Test, Option A).

**Result in one sentence.** On a stratified random sample of OpenAlex articles published 2000–2010, the
disruption index falls and 10-year citations rise as team size grows. This is the direction the paper reports,
and both confidence intervals exclude zero. Only the direction is tested; the magnitudes are not comparable
with the paper.

![Mean disruption percentile and raw disruption index by team size](results/fig_a_disruption_vs_team_size.png)

<!-- results:start -->
*This block is rewritten by the Writer stage from `results/metrics.json`. Current data: 1,535 of 1,600 sampled focal papers have complete counts; 1,506 enter the disruption analysis.*

| Team size | n | Mean DP [95% CI] | Mean D | D > 0 | n (cit.) | Median c10 | Mean c10 [95% CI] |
|---|---|---|---|---|---|---|---|
| 1 | 183 | 57.9 [53.9, 61.9] | -0.0025 | 37% | 192 | 11 | 23.2 [18.3, 29.1] |
| 2 | 186 | 54.4 [50.4, 58.6] | 0.0013 | 28% | 192 | 13 | 36.0 [25.3, 49.8] |
| 3 | 189 | 49.4 [45.1, 53.7] | -0.0039 | 22% | 192 | 15 | 28.8 [22.2, 36.3] |
| 4 | 187 | 50.0 [46.0, 54.1] | -0.0025 | 26% | 192 | 17 | 35.4 [27.7, 44.8] |
| 5 | 188 | 46.1 [41.8, 50.2] | -0.0053 | 22% | 192 | 22 | 37.0 [31.3, 43.7] |
| 6-10 | 191 | 43.8 [39.9, 47.7] | -0.0063 | 17% | 192 | 22 | 42.3 [33.2, 52.9] |
| 11-20 | 191 | 42.3 [38.7, 45.9] | -0.0068 | 13% | 192 | 37 | 77.9 [57.6, 104.0] |
| 21+ | 191 | 35.8 [32.2, 39.4] | -0.0090 | 11% | 191 | 41 | 131.9 [95.2, 173.5] |

DP = disruption percentile (population-weighted), D = raw disruption index, c10 = citations within 10 years.

Headline tests (population-weighted regression on log2 team size, bootstrap 95% CI):

- **H1, disruption falls with team size:** -5.22 percentile points per doubling of team size [-6.78, -3.65], n = 1506. Verdict: match. With 10-year citations held fixed: -3.28 [-4.78, -1.72] (match); with references, year, domain and citations all held fixed: -2.00 [-3.65, -0.32] (match).
- **H2, citations rise with team size:** +0.250 in log(1 + c10) per doubling [+0.181, +0.321], n = 1535. Verdict: match.
- **Overall:** Both headline trends of the paper are reproduced in direction: disruption falls and citations rise as teams get larger.
<!-- results:end -->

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

`data/raw/` (the raw API responses, 39 MB) is not in git. On a fresh clone the Collector stage therefore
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
- Disruption index module `src/disruption.py` with 17 unit tests on a hand-made citation graph, including a
  test that the graph-based and the count-based computation agree.
- Collector with on-disk cache, retry with exponential backoff, rate limiting, credit-budget tracking and a
  clean stop; resumable across days. 1,600 focal papers sampled, 1,535 with complete counts (191–192 per
  team-size bin), 60,425 citing works stored.
- Validation of the two computation paths: for 8 of 8 test papers the locally computed NF + NB and NB equal
  the server-side counts, and the focal paper is found in its own reference-citer set in 8 of 8 cases.
- Analysis following the Planner's acceptance checks: binned means with bootstrap 95% CIs, population-weighted
  regression slopes, a verdict for each of seven hypotheses plus four sensitivity runs, three figures.
- Independent review by a separate agent (`results/analyst_review.md`): it reproduced both headline slopes
  from the per-paper table with its own code and recomputed NF/NB from the raw cache with full reference lists
  (0 mismatches in 782 papers). Its findings were applied: population weights in the H3 comparison, weight
  denominators, a citation-controlled slope, exclusion of self-records among citers. A second audit by another
  subagent after the sample top-up repeated the recomputation on all data (0 mismatches in 1,560 papers for
  NF/NB, 0 in 1,535 for NR and D) and reproduced both slopes; see the addendum in the same file.
- Report PDF generated from a template in which every number is a placeholder filled from
  `results/metrics.json`; the build fails on an unknown placeholder.
- Design figure (`design/figure1.pdf`, `.png`, source `design/make_figure1.py`).

## What is incomplete

- **65 of the 1,600 sampled papers are not complete.** 1,535 have complete counts, which is inside the
  1,000–2,000 the build spec asked for, but it took two daily OpenAlex budgets without an API key (973 requests
  on the first, 994 after the reset at 00:00 UTC); the second run stopped at the reserve with eight papers per
  bin left. The first version of this repository reported 742 papers; the direction verdicts for H1 and H2 were
  the same then (H1 slope −6.05 then, −5.22 now; the second audit traces the change to sampling noise in the
  6–10 bin). `--online` finishes the collection on a later day or with a key.
- **Scope.** Papers only (no patents, no software); 2000–2010 only; direction of the findings only.
  Not attempted: the paper's within-author analysis, reference age and popularity, citation delay.
- **`--agent claude` is untested.** The harness can call the Claude Code CLI (`claude -p`) to regenerate the
  Planner's and Writer's text artifacts, but the CLI was not installed on the build machine, so this path has
  never been run. The default `--agent replay` path is the tested one.
- **The Collector and Analyst code was not written by separate subagents.** See "Agent design" below.
- **Plan figures 3–7** (extremes, citation terciles, domains, periods, D without NR) are condensed into one
  forest plot and table columns instead of one figure each.
- **The demo video is assembled, not a live screen recording.** The picture of `video/demo.mp4` (3 min) is
  generated from repository files by `video/make_video.py` (real log output, figures and report pages, with the
  narration as captions); the voice was recorded by the candidate over it and added afterwards.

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
  paywalled) and marked what it could not verify. The Writer's file write was refused by the subagent
  sandbox, so it returned the template as text and the lead session saved it verbatim, then edited three
  sentences (the Table 1 legend, the API-budget sentence and, after the top-up, the sentence on the review).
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
  citers.parquet        60,425 citing works (id, year, relevant references)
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

- **Small sample.** About 190 papers per bin. Sub-group results (single domains, citation terciles) are
  noisy; two of four domains have the expected sign but are not statistically resolved. 36 checks are judged
  at the 95% level without a multiplicity adjustment, so verdicts whose interval ends near zero are fragile.
- **The disruption trend partly runs through citation volume.** Most papers have D < 0, and for those, more
  citations push D further down. Holding 10-year citations fixed removes about a third of the percentile
  slope; the sign stays negative and the interval still excludes zero (see the results block above).
- **Field mix.** Solo papers are disproportionately social sciences and mid-size teams health sciences, so
  part of the pooled slope is a contrast between fields. Physical sciences, the largest domain in the sample,
  shows essentially no trend.
- **The weighted slopes describe teams of 1–10**, which carry about 97% of the population weight. The
  evidence for the 11–20 and 21+ bins is the per-bin means.
- **Subset bias.** Only articles with 5–100 references and at least one citation, 2000–2010. Papers with
  very short or very long reference lists are excluded, and reference count is itself related to D.
- **OpenAlex coverage.** OpenAlex indexes more citing works than Web of Science, which inflates NR and pushes
  raw D towards zero (the weighted mean D is about −0.003 here). This is why the percentile is the headline measure. The
  percentile is computed inside this sample, so its values are not comparable with the paper's.
- **Window.** Year resolution; a work published earlier in the same year as the focal paper counts as "later".
- **Team size** is the number of authorships; bins instead of single sizes above five authors. The API
  truncates author lists at 100 in list responses (27 analysed papers), so the 21+ bin should be read only as
  "more than 20 authors".
- **Association, not causation.** No within-author comparison and no control for journal or sub-field.
- **Agent provenance.** As described above, two of the four roles were carried out by the lead session.

## Time spent (wall clock of the agent build session, 9 Dec 2026)

The first build took about 40 minutes of wall-clock time from the first probe to the final end-to-end run;
the sample top-up after the API budget reset the same evening is the last row. Stages
overlapped, because subagents worked in the background while the lead session wrote code.

| Stage | Approximate time |
|---|---|
| Environment and API probing, repo skeleton (C1) | 5 min |
| Disruption module and tests (C3) | 2 min |
| Collector, including the failed first attempt and about 6 minutes of API calls (C2) | 12 min |
| Analysis and figures, first pass (C4) | 6 min |
| Harness and report builder (C5) | 6 min |
| Independent review (subagent, 8 min in the background) and applying its findings | 10 min |
| Report: Writer subagent (15 min in the background), saving and layout fixes (C6) | 8 min of lead time |
| Design figure (subagent, 14 min in the background) and touch-up (C8) | 2 min of lead time |
| README, shot list, email draft, transcript, build log (C7, C9) | 8 min |
| Sample top-up after the budget reset: 8.5 min of API calls, second audit (3 min), updated documents | 20 min |

Recording the demo video is not included.
