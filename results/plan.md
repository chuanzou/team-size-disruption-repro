# Reproduction plan — Wu, Wang & Evans (2019), Nature 566:378–382

Planner output, 2026-12-09. Sources read: Nature page (abstract, main-figure titles, Extended Data captions only) and arXiv preprint 1709.02445v2 (full text). Details and "not verified" items are in `artifacts/planner/paper_notes.md`. Fixed constraints from `prompts/task.md` and the lead's collection design are taken as given.

## Research question
How does team size (number of authors) relate to the balance between disruptive and developmental research? Concretely: among OpenAlex journal articles published 2000–2010, does the disruption index D fall and does citation impact rise as team size grows, as reported by Wu, Wang & Evans? Only the direction of the relationships is tested, not their magnitude.

## Claims to reproduce
"Nature Fig." numbers are mapped from figure titles; panel letters of the Nature main figures were not readable, so the preprint panel that was actually read is given too.

- **H1 — Disruption falls with team size.** Mean disruption percentile (DP) decreases from bin 1 to bin 21+. Expected: negative association. Nature Fig. 2 and ED Fig. 3a (preprint Fig. 2A).
- **H2 — Citations rise with team size.** Median and mean 10-year citations (c10) increase from bin 1 to bin 21+. Expected: positive association. Nature Fig. 2 and ED Fig. 3a (preprint Fig. 2A).
- **H3 — Extremes diverge.** The share of highly disruptive papers falls with team size while the share of highly cited papers rises. Expected: relative ratio for top-D decreasing, for top-c10 increasing. Nature Fig. 2 (preprint Fig. 2D). Exploratory because of sample size.
- **H4 — Holds across impact levels, steeper at high impact.** The DP–team-size slope is negative within each c10 tercile and most negative in the top tercile. Nature Fig. 3 (preprint Fig. 3A). Exploratory.
- **H5 — Holds across fields.** The DP–team-size slope is negative within each OpenAlex domain. Expected: negative in most domains; the paper itself reports exceptions in proceedings-driven fields. Nature Fig. 3 and ED Fig. 4 (preprint Fig. 3B).
- **H6 — Holds across periods.** The slope is negative in both 2000–2004 and 2005–2010. Nature ED Fig. 3c (preprint Fig. S4D).
- **H7 — Robust to the definition of D.** The variant without NR also decreases with team size. Nature ED Fig. 5g–i, measure D3 (preprint Fig. S3A).

Not attempted: within-author comparison, reference age and popularity (Nature Fig. 4), citation delay, patents, software.

## Metric definitions
For a focal paper f published in year t with reference list R(f) (OpenAlex `referenced_works`):
- **Citation window** W = publication years t..t+10 inclusive. All three counts use the same universe: any OpenAlex work with publication year in W, no type filter, f itself excluded.
- **NF** (n_i in the paper) = number of works in W that cite f and cite none of R(f).
- **NB** (n_j) = number of works in W that cite f and at least one work in R(f).
- **NR** (n_k) = number of works in W that cite at least one work in R(f) but not f. Computed as U − 1 − NB, where U is the server-side count of distinct works in W citing any of R(f); the "−1" removes f, which cites its own references and is published in W.
- **D** = (NF − NB) / (NF + NB + NR), range −1..1. Defined only when c10 ≥ 1.
- **D_noNR** = (NF − NB) / (NF + NB) (equals 2·D3 − 1 with the paper's D3 = n_i/(n_i+n_j)).
- **DP** (disruption percentile) = 100 × population-weighted mid-rank of D among all analysed focal papers. Also report the DP value at which D = 0.
- **Team size** = number of authors; bins 1, 2, 3, 4, 5, 6–10, 11–20, 21+. For regressions use log2(team size).
- **Impact** = c10 = NF + NB (citations received in W). Secondary: lifetime `cited_by_count`.
- **Weights** w_h = N_h / n_h for stratum h (N_h = population count returned by the API, n_h = analysed papers in the stratum).

## Data needs
Collector fetches, with every response cached on disk:
1. **Focal sample.** For each of the 8 team-size bins, one OpenAlex `sample` request with a fixed `seed`, 200 works per bin (1,600 candidates), filter: publication_year 2000–2010, type article, cited_by_count > 0, referenced_works_count 5–100, is_paratext false, plus the author-count condition for the bin. Keep `meta.count` of each stratum as N_h, and the seed and request URL.
2. **Citing works** for each focal paper with lifetime cited_by_count ≤ 500: id, publication_year, referenced_works of every citing work. NF and NB are computed locally after restricting to W.
3. **Highly cited papers** (lifetime cited_by_count > 500): no download; exact server-side counts for c10 and NB in W, NF = c10 − NB.
4. **NR**: one OR-filter count query per focal paper (works in W citing any of R(f)); store the raw count U.

Processing order: strata round-robin, and inside a stratum strictly in the order returned by the sample, never reordered or skipped by cost, so the completed set is a random prefix of each stratum. A paper counts as complete only when NF, NB and U are all present.

Stored per focal paper (one row in a table under `artifacts/collector/`): id, doi, title, publication_year, stratum bin, exact author count (and whether the author list was truncated in the response), referenced_works_count, the reference ids, lifetime cited_by_count, type, primary source type (journal or not), primary topic domain and field, NF, NB, U, NR, c10, method used (local or server), completion flag. Stored separately: stratum table (bin, N_h, candidates, completed), request log with daily budget use, raw cached responses.

Collector self-checks (a few requests): for about five papers with ≤ 500 citations, also obtain NB by the server-side count and compare with the local value; for a few papers with small U, list the union once and confirm that it contains f and all NB citers.

## Figure list
All uncertainty bands are 95% bootstrap intervals (≥ 2,000 resamples, resampling papers within stratum). Bins with fewer than 30 analysed papers are drawn hollow and flagged.
1. **Fig. 1 (headline, H1 + H2).** Two stacked panels sharing x = team-size bin. Top: mean DP, with a dashed line at the DP where D = 0. Bottom: median c10 (mean c10 as a second line). Band: bootstrap CI.
2. **Fig. 2 (raw D).** x = team-size bin; y = mean and median raw D with CI; inset or second panel with the distribution of D per bin (ECDF or box plot).
3. **Fig. 3 (H3).** x = team-size bin; y = relative ratio (share of the bin's papers in the population-weighted top 10% of D, and of c10, divided by 0.10); reference line at 1; bootstrap CI. Top 5% and 25% in a table.
4. **Fig. 4 (H4).** x = team-size bin; y = mean DP; one line per c10 tercile (weighted terciles); CI bands.
5. **Fig. 5 (H5).** Small multiples, one per OpenAlex domain; x = team-size bin; y = mean DP; CI bands; n per domain in the title.
6. **Fig. 6 (H6).** x = team-size bin; y = mean DP; two lines, 2000–2004 and 2005–2010; CI bands.
7. **Fig. 7 (H7).** x = team-size bin; y = mean D_noNR (and its percentile); CI bands.
8. **Table 1 (sample accounting).** Per stratum: N_h, candidates, completed, dropped (c10 = 0), weight, mean references, share of journal sources.
9. **Table 2 (regression).** Weighted OLS of DP on log2(team size), without and with controls (referenced_works_count, publication year, domain); coefficient, bootstrap CI.

## Acceptance checks
Primary statistic for each hypothesis is the slope of the outcome on log2(team size) from a population-weighted regression at paper level; secondary is the Spearman correlation between bin index and the outcome, and the difference between bin 1 and bin 6–10.
- **Verdict rule.** "Direction matches" = expected sign and bootstrap 95% CI excludes 0. "Direction matches, not resolved" = expected sign, CI includes 0. "Mismatch" = opposite sign and CI excludes 0. "Inconclusive" = opposite sign, CI includes 0. Report the verdict for every hypothesis, including mismatches.
- H1: slope of DP < 0; repeat with raw D (mean and median). H2: slope of log(1 + c10) > 0; repeat with lifetime citations.
- H1 with controls: the DP slope after adding referenced_works_count, publication year and domain. Report it next to the uncontrolled slope and state whether the sign survives; a sign change is reported as a finding, not hidden.
- H3: relative ratio for top-10% D lower in bins ≥ 6–10 than in bin 1, and the opposite for top-10% c10.
- H4: sign of the slope in each tercile and whether the top-tercile slope is the most negative. H5: sign per domain, count of domains with the expected sign. H6: sign in each period. H7: slope of D_noNR < 0.
- Data integrity before any verdict: NR ≥ 0 for every paper; NF + NB = c10; D within [−1, 1]; team size consistent with its stratum; server versus local NB agree on the validation papers; number analysed per bin reported; results shown both unweighted (per-bin curves) and weighted (pooled statistics).
- Sensitivity: restrict to works whose primary source is a journal; exclude papers handled by the server-side route; report whether verdicts change.

## Known deviations from the paper
- **Data source.** OpenAlex instead of Web of Science; broader coverage inflates NR and pulls raw D towards zero.
- **Subset.** Journal articles 2000–2010 only (paper: 1954–2014, plus patents and software); a stratified random sample of at most 1,600 papers, 200 per bin, instead of tens of millions. The number with complete counts depends on the daily API budget (about 1,000 list requests), so some analyses may rest on fewer papers per bin; the collector is resumable.
- **Sampling filter.** Papers need lifetime citations > 0 and 5–100 references. The paper requires one or more citations but has no reference-count restriction. The cap of 100 exists because NR uses one OR-filter query per paper. Papers with zero citations inside the window are dropped at analysis.
- **Document type.** OpenAlex type "article" is not identical to "journal article"; the primary source type is stored so that a journal-only check can be run.
- **Window.** Fixed 10-year window at year resolution (works from year t published before the focal paper are counted). The paper's headline window is not verified; its Extended Data report the same direction for 5 to 40-year windows.
- **Team-size bins.** Bins 6–10, 11–20, 21+ instead of single sizes 1–10.
- **Percentile.** DP is computed within the weighted sample, not within the full corpus, so DP values are not comparable to the paper's.
- **Computation.** NF and NB are computed locally from citing works, or by exact server-side counts for papers with more than 500 lifetime citations; NR by a server-side union count minus the focal paper and NB.
- **Self-citations** are kept, as in the paper's main definition.
- **Impact.** c10 and lifetime citations; the published captions mention median citations, the preprint average citations, so both are reported.
- **Not reproduced.** Within-author analysis, reference age and popularity, citation delay, journal-level breakdown; fields are OpenAlex domains rather than WOS subfields.
- **Reading limits.** The Nature main text and Methods were not accessible; the definition of D and figure axes come from the arXiv preprint and the public Extended Data captions.
