# Large teams develop and small teams disrupt: a reproduction on an OpenAlex subset

> Direction-only reproduction of Wu, Wang & Evans, Nature 566, 378–382 (2019), by a four-role LLM agent pipeline. Data-derived numbers are filled in from `results/metrics.json` when the report is built.

## 1. Question

How does team size relate to the balance between disruptive and developmental research? Wu, Wang & Evans report that, across papers, patents and software, smaller teams tend to disrupt science and technology with new ideas while larger teams tend to develop existing ones; the preprint figures also show citations rising with team size. This report asks whether the *direction* of those two trends reappears in a much smaller, independent data set: a stratified random sample of [OpenAlex](https://openalex.org) articles published 2000–2010. Magnitudes are not compared.

The scope (OpenAlex, articles only, a fixed 10-year citation window, eight team-size bins) was set by the human before the run. The Planner could read only the Nature preview (abstract, figure titles, Extended Data captions) and the arXiv preprint 1709.02445v2, not the Nature main text or Methods; the definitions below follow those two sources.

## 2. Method

### Disruption index

For a focal paper f published in year t with reference list R(f), the later works inside the citation window are split into three groups: NF works cite f and none of R(f); NB works cite f and at least one work in R(f); NR works cite at least one work in R(f) but not f. The index is D = (NF − NB) / (NF + NB + NR), with range −1 to 1. D near 1 means later work cites the focal paper instead of its references (disruptive); D near −1 means it cites the paper together with its references (developmental). This is the preprint's formula; the Nature Extended Data Fig. 5 caption describes the same three groups.

Raw D clusters tightly around zero, so the main outcome is the disruption percentile DP: 100 times the population-weighted mid-rank of D among all analysed papers (the preprint also reports percentiles). A variant without the NR term, D_noNR = (NF − NB) / (NF + NB), is a robustness check (H7).

### Window, team size and impact

The window contains works published in years t to t + 10 inclusive, of any OpenAlex type, excluding f itself; the same window is used for NF, NB and NR. Team size is the number of authors, binned as 1, 2, 3, 4, 5, 6–10, 11–20 and 21+. Impact is c10 = NF + NB, the citations received inside the window; lifetime citations are a secondary measure. D is defined only for papers with c10 of at least 1.

### Statistics and verdict rule

Each team-size bin is a sampling stratum, and each paper carries the weight N_h / n_h (stratum population divided by the number of complete papers in the stratum). The primary statistic is the slope of a population-weighted least-squares regression at paper level on log2(team size), so slopes read as "per doubling of team size": DP for the disruption trend (H1) and log(1 + c10) for the citation trend (H2). Confidence intervals are 95% bootstrap intervals from 2,000 resamples of papers within strata.

The verdict rule was fixed in the plan before any analysis. **match**: expected sign and the interval excludes zero. **match, not resolved**: expected sign, interval includes zero. **mismatch**: opposite sign, interval excludes zero. **inconclusive**: opposite sign, interval includes zero. Secondary checks cover raw D, rank correlation, controls for reference count, year and domain (H1c), for citations (H1d) and for all four (H1e), the extremes (H3), citation terciles (H4), domains (H5), periods (H6), D without NR (H7) and four sensitivity restrictions.

## 3. Data subset

**Filters and sampling.** The population is every OpenAlex work with publication year 2000–2010, type article, not paratext, more than zero lifetime citations and 5–100 references: 11,210,625 works across the eight strata. For each stratum one OpenAlex `sample` request with seed 42 drew 200 papers, 1,600 in total. Papers are processed round-robin across strata in the order the sample returned them, so the completed papers of a stratum are a random prefix of its sample.

**Obtaining NF, NB and NR.** For NF and NB the collector downloads every work that cites the focal paper (id, year, reference list; 60,425 citing works so far) and classifies them locally inside the window. Papers with more than 500 lifetime citations are not downloaded; exact server-side count queries give c10 and NB instead (40 papers in the analysis). The works behind NR are too many to download, so one OR-filter count query per focal paper returns U, the number of works in the window citing at least one reference, and NR = U − 1 − NB; the 1 removes the focal paper, which cites its own references. This single query is the reason for the cap of 100 references.

**API budget.** Without an API key OpenAlex allows about 1,000 list requests per day and no cursor paging. The collector batches citer downloads (page-number paging with a completeness check), caches every response, and stops cleanly when the budget is used up. Recorded online collection runs so far: 3 (1968 requests; about 20 further requests went to drawing the sample and probing the API); last status: "API credit budget exhausted: 6 credits left (reserve 6); stopping cleanly".

**Resulting sample.** 1,535 of the 1,600 sampled papers have complete NF, NB and NR counts. 29 of them have no citation inside the window and are dropped from the disruption analysis, which leaves 1,506 papers (183–191 per bin). The citation analysis uses 1,535 complete papers and the D_noNR check 1,506. 96% of the analysed papers have a journal as primary source.

**Validation.** On 8 validation papers the locally computed citer and NB counts were compared with server-side counts: they agree on 8 of 8. The focal paper was found inside its own reference-citer set in 8 of 8 checked cases, which supports the "− 1" above. NR had to be clipped at zero for 0 papers. The Analyst gate fails if any integrity check fails (for example a negative NR).

**Table 1. Sample accounting by stratum.** N_h: stratum population; Complete: papers with complete NF, NB and NR counts; Analysed: complete papers with c10 of at least 1; Uncited: complete papers with no citation in the window; Weight: N_h divided by the complete papers; Server route: analysed papers whose NF and NB come from count queries; Journal: share with a journal as primary source.

| Team size | N_h | Sampled | Complete | Analysed | Uncited | Weight | Server route | Mean refs | Journal |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1,689,875 | 200 | 192 | 183 | 9 | 8,801 | 1 | 23.9 | 89% |
| 2 | 2,158,491 | 200 | 192 | 186 | 6 | 11,242 | 5 | 26.1 | 96% |
| 3 | 2,029,880 | 200 | 192 | 189 | 3 | 10,572 | 3 | 24.7 | 96% |
| 4 | 1,627,922 | 200 | 192 | 187 | 5 | 8,479 | 3 | 24.9 | 96% |
| 5 | 1,201,899 | 200 | 192 | 188 | 4 | 6,260 | 1 | 28.6 | 98% |
| 6-10 | 2,186,537 | 200 | 192 | 191 | 1 | 11,388 | 2 | 24.9 | 97% |
| 11-20 | 288,240 | 200 | 192 | 191 | 1 | 1,501 | 7 | 31.7 | 99% |
| 21+ | 27,781 | 200 | 191 | 191 | 0 | 145 | 18 | 31.3 | 97% |

## 4. Results

Both headline trends of the paper are reproduced in direction: disruption falls and citations rise as teams get larger. The disruption trend matches the direction reported in the paper (the 95% confidence interval excludes zero). The citation trend matches the direction reported in the paper (the 95% confidence interval excludes zero).

**Disruption (H1).** The population-weighted slope of DP is -5.22 percentile points per doubling of team size (95% CI [-6.78, -3.65], n = 1506). Mean DP is 57.9 [53.9, 61.9] for solo authors, 43.8 for teams of 6–10 and 35.8 [32.2, 39.4] for teams of 21+. On raw D the slope is -0.0020 [-0.0033, -0.0010] (verdict: match), and the Spearman correlation between team size and D in the unweighted sample is -0.225 [-0.275, -0.177] (verdict: match). Steps between neighbouring bins are not tested individually.

**How much of H1 is citation volume.** For a paper whose D is negative, more citations with the same mix push D further down, and 25% of the weighted sample has D above zero. To the extent that citations rise with team size (H2), the uncontrolled H1 slope partly restates H2. With 10-year citations held fixed the slope matches the direction reported in the paper (the 95% confidence interval excludes zero). That slope is -3.28 [-4.78, -1.72]; with references, year, domain and citations all controlled it is -2.00 [-3.65, -0.32] (verdict: match). Read the headline slope together with these two.

**Citations (H2).** The slope of log(1 + c10) is +0.250 per doubling of team size (95% CI [+0.181, +0.321], n = 1535), a change of about +28% in 1 + c10 per doubling. Median c10 is 11 for solo authors, 22 for teams of 6–10 and 41 for teams of 21+; the means are 23.2, 42.3 and 131.9. With lifetime citations the slope is +0.199 [+0.125, +0.271] (verdict: match); the Spearman correlation between team size and c10 is +0.306 [+0.256, +0.353].

![Figure 1. Disruption against team size. (a) Mean disruption percentile per team-size bin with bootstrap 95% intervals; the dashed line marks the percentile at which D = 0; n under each tick is the number of analysed papers. (b) Raw D per bin: mean with 95% interval (filled circles) and median (open squares); the dashed line is D = 0.](../results/fig_a_disruption_vs_team_size.png){width=100%}

![Figure 2. Citations received within the window against team size, log scale: mean c10 with bootstrap 95% interval (filled circles) and median c10 (open squares). n under each tick is the number of papers in the citation analysis.](../results/fig_b_citations_vs_team_size.png){width=60%}

**Table 2. Disruption and citations by team-size bin** (DP and D on the disruption sample, c10 on the citation sample).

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

**Secondary checks.** After adding the controls the slope matches the direction reported in the paper (the 95% confidence interval excludes zero). The slope is then -4.18 [-5.87, -2.35]. Between teams of six or more and solo authors (H3, population-weighted), the share of papers in the top 10% of D differs by -5.6 percentage points [-11.2, -0.7] (verdict: match) and the share in the top 10% of c10 by +9.0 points [+3.9, +14.2] (verdict: match). The DP slope is negative in 3 of 3 citation terciles, 4 of 4 domains and 2 of 2 periods; its interval excludes zero in 2, 2 and 2 of them. Without the NR term the slope is -3.40 [-4.96, -1.78] (verdict: match).

**Table 3 (upper). Direction checks**, every check with its verdict; slopes are per doubling of team size unless the test says otherwise. **Table 4 (lower). Sensitivity restrictions.** Figure 3 shows the slopes of both tables.

| Hyp. | Test | Outcome | Estimate [95% CI] | n | Verdict |
|---|---|---|---|---|---|
| H1 | All papers | disruption percentile DP | -5.22 [-6.78, -3.65] | 1506 | match |
| H1 | All papers, raw D | raw D | -0.0020 [-0.0033, -0.0010] | 1506 | match |
| H1 | Spearman rho(team size, D), unweighted stratified sample | raw D | -0.225 [-0.275, -0.177] | 1506 | match |
| H1 | Bin 6-10 minus bin 1, mean DP | disruption percentile DP | -14.17 [-19.83, -8.17] | 374 | match |
| H1c | With controls (references, year, domain) | disruption percentile DP | -4.18 [-5.87, -2.35] | 1506 | match |
| H1d | With control for 10-year citations | disruption percentile DP | -3.28 [-4.78, -1.72] | 1506 | match |
| H1e | With all controls (references, year, domain, citations) | disruption percentile DP | -2.00 [-3.65, -0.32] | 1506 | match |
| H2 | All papers | log(1 + c10) | +0.250 [+0.181, +0.321] | 1535 | match |
| H2 | All papers, lifetime citations | log(1 + lifetime citations) | +0.199 [+0.125, +0.271] | 1535 | match |
| H2 | Spearman rho(team size, c10), unweighted stratified sample | c10 | +0.306 [+0.256, +0.353] | 1535 | match |
| H2 | With controls (references, year, domain) | log(1 + c10) | +0.285 [+0.207, +0.362] | 1535 | match |
| H3 | Share in top 10% of D: teams of 6+ minus solo authors | top-10% D share | -0.056 [-0.112, -0.007] | 756 | match |
| H3 | Share in top 10% of c10: teams of 6+ minus solo authors | top-10% c10 share | +0.090 [+0.039, +0.142] | 767 | match |
| H4 | Citation tercile: bottom | disruption percentile DP | -2.66 [-5.02, -0.30] | 447 | match |
| H4 | Citation tercile: middle | disruption percentile DP | -2.66 [-5.64, +0.28] | 456 | match, not resolved |
| H4 | Citation tercile: top | disruption percentile DP | -5.17 [-7.84, -2.44] | 603 | match |
| H5 | Physical Sciences | disruption percentile DP | -0.817 [-3.741, +2.026] | 600 | match, not resolved |
| H5 | Life Sciences | disruption percentile DP | -2.04 [-5.53, +1.69] | 269 | match, not resolved |
| H5 | Health Sciences | disruption percentile DP | -8.56 [-11.58, -5.58] | 448 | match |
| H5 | Social Sciences | disruption percentile DP | -6.39 [-10.60, -1.84] | 188 | match |
| H6 | Published 2000-2004 | disruption percentile DP | -8.02 [-10.94, -5.09] | 518 | match |
| H6 | Published 2005-2010 | disruption percentile DP | -3.94 [-5.73, -2.02] | 988 | match |
| H7 | D without NR term (percentile) | percentile of D_noNR | -3.40 [-4.96, -1.78] | 1506 | match |

| Check | Outcome | Estimate [95% CI] | n | Verdict |
|---|---|---|---|---|
| Journal sources only | disruption percentile DP | -4.859 [-6.454, -3.249] | 1448 | match |
| Journal sources only | log(1 + c10) | +0.225 [+0.155, +0.297] | 1474 | match |
| Locally computed NF/NB only | disruption percentile DP | -5.090 [-6.588, -3.507] | 1466 | match |
| Locally computed NF/NB only | log(1 + c10) | +0.245 [+0.178, +0.312] | 1495 | match |
| At least 5 citations in window | disruption percentile DP | -4.689 [-6.463, -2.922] | 1286 | match |
| Teams of 1-10 only | disruption percentile DP | -5.430 [-7.216, -3.582] | 1124 | match |
| Teams of 1-10 only | log(1 + c10) | +0.233 [+0.156, +0.309] | 1152 | match |

**Reading the checks.** Three cautions apply to every slope above. First, the population-weighted slopes describe mainly teams of 1–10, which carry 97.1% of the weight (effective sample size 1144); the evidence for the 11–20 and 21+ bins is their per-bin means in Table 2 and Figures 1 and 2, not the slope. Second, field mix: the independent review (Section 7) found solo papers disproportionately in Social Sciences and mid-size teams in Health Sciences, so part of the pooled slope is a contrast between fields. Within domains the DP slope is negative in 4 of 4 and its interval excludes zero in 2; a domain in the first count but not the second has the expected sign, unresolved. Third, 36 checks are judged at the 95% level without a multiplicity adjustment, so a verdict whose interval ends close to zero is fragile.

![Figure 3. Regression slopes with bootstrap 95% intervals: (a) disruption percentile, expected sign negative; (b) log(1 + c10), expected sign positive. Filled markers: interval excludes zero. n at the right of each row.](../results/fig_c_robustness.png){width=100%}

## 5. Comparison with the paper

The comparison is about direction only. The published abstract states that smaller teams tend to disrupt and larger teams tend to develop; the preprint adds modestly higher citation impact for large teams. Here the verdict is "match" for disruption, "match" for citations and "match" overall.

Several things are deliberately not compared. DP here is a rank within our weighted sample, while the paper ranks within its full corpus, so percentile values are on different scales; for orientation, the preprint places D = 0 at the 70th percentile of its data, and in our sample D = 0 falls at percentile 72.5. The preprint describes a decline with each additional team member; with eight bins and 183–191 papers per bin we can test a trend, not single team sizes. The ordering of the three tercile slopes (Table 3) is not tested, so the paper's statement that the decline steepens with impact is neither supported nor contradicted.

On fields, the preprint reports the pattern in about 90% of disciplines, with exceptions where conference proceedings dominate. Our four OpenAlex domains are much coarser and the domain subsamples are small, so an unresolved domain slope is not evidence of an exception. On confounding, a recent critique (Huang & Xie, arXiv 2610.07329; the Planner read only its abstract) argues that the index falls mechanically as reference lists grow. H1c therefore controls for reference count (verdict: match); this is not a replication of their matching procedure, and our sample is already restricted to 5–100 references.

## 6. Limitations

- **Small stratified sample.** 1,506 papers, 183–191 per bin: bin means have wide intervals, subgroup checks rest on far fewer papers, and 36 checks are judged without a multiplicity adjustment.
- **Incomplete collection.** 1,535 of 1,600 sampled papers are complete; the keyless API budget limits collection (last status: "API credit budget exhausted: 6 credits left (reserve 6); stopping cleanly"). They are a random prefix of each stratum, so this costs precision, not representativeness.
- **What the slopes mean (Section 4).** Part of the DP trend runs through citation volume and part is a contrast between fields, so the headline slope is not the association of team size alone. The weighted slopes describe teams of 1–10. API list responses cap author lists at 100 (27 analysed papers), so the 21+ bin means only "more than 20 authors".
- **Reference filter.** Papers need 5–100 references because NR is counted with one OR-filter query per paper. This excludes very short and very long reference lists, which the paper does not do.
- **Citation filters.** Sampling requires lifetime citations above zero, and the disruption analysis drops papers with no citation inside the window (29 so far). Uncited work is outside the analysis.
- **OpenAlex coverage and NR.** OpenAlex indexes more works than Web of Science, which inflates NR and pushes raw D towards zero: the population-weighted mean D is -0.0032, 25% of the weighted sample has D above zero, and D = 0 sits at percentile 72.5.
- **Window, bins, percentile.** The window has year resolution, and the paper's headline window was not verified. Team sizes above five are pooled into three bins. DP is computed within the sample, so its values cannot be compared with the paper's.
- **Scope.** Articles only (no patents, no software); OpenAlex type "article" is not identical to journal article; field means four OpenAlex domains. No within-author comparison, no reference age or popularity analysis, no citation-delay analysis.
- **Observational.** The slopes are associations. Team size is not assigned at random and the controls are few; nothing here shows that team size causes disruption or citations.

## 7. How the agent pipeline produced this report

The system has four roles with prompt files `prompts/planner.md`, `collector.md`, `analyst.md` and `writer.md`, coordinated by `src/run_pipeline.py`. The harness runs the stages in order, checks a gate after each stage, retries a failing stage at most twice, and writes the inputs, outputs and gate results of every attempt to `artifacts/runs/<timestamp>/<role>/` (mirrored to `artifacts/latest/`).

- **Planner.** Read the accessible sources; wrote `artifacts/planner/paper_notes.md` (what was read, what was not verified) and `results/plan.md` (hypotheses, definitions, data needs, acceptance checks, deviations).
- **Collector.** `src/collect_openalex.py` with `src/openalex_client.py`, working as described in Section 3. Its gate requires a minimum number of complete papers in every stratum and agreement of local and server-side counts on the validation papers.
- **Analyst.** `src/disruption.py` and `src/analyze.py`: counts, D, weights, bootstrap, verdicts, figures and tables. Its gate requires passing unit tests and integrity checks. It condensed the plan's subgroup figures into the forest plot of Figure 3, because per-bin subgroup curves would rest on very few papers.
- **Writer.** This narrative, as a template with placeholders. `src/build_report.py` fills them from `results/metrics.json` and fails on an unknown placeholder; the gate checks the page count, unresolved placeholders, the overall verdict sentence and the Limitations section.

An independent agent review of the Analyst's code and data is in `results/analyst_review.md`. It reproduced both headline slopes from the per-paper table and recomputed NF and NB from the raw cache without mismatches, on the first 742 papers and again on the full set; the cautions in Section 4 come from it. The Planner and Writer text artifacts were written by Claude Code subagents working from the role prompts. The Collector's and Analyst's code was written and run by the lead Claude Code session acting in those roles. The default pipeline run replays the deterministic tools on cached data and makes no LLM or network call.

## 8. Reproducibility

- Set up: `python -m venv .venv`, activate it, then `pip install -r requirements.txt`.
- Test: `python -m pytest tests` checks the disruption-index code on small hand-made citation graphs.
- Offline replay: `python src/run_pipeline.py` rebuilds tables, figures, `report/report.md` and `report/report.pdf` from the cached data, with no network access.
- Extend the data: `python src/run_pipeline.py --online` resumes collection (optionally with a free `OPENALEX_API_KEY`); numbers and verdict sentences here then update on the next build.

Every API response is cached in `data/raw/`; the compact tables are the parquet files in `data/`, with checksums, sampling seed (42) and request accounting in `data/manifest.json`. All numbers here are in `results/metrics.json`.
