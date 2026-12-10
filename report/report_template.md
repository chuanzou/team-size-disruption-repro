# Large teams develop and small teams disrupt: a reproduction on an OpenAlex subset

> Direction-only reproduction of Wu, Wang & Evans, Nature 566, 378–382 (2019), by a four-role LLM agent pipeline. Data-derived numbers are filled in from `results/metrics.json` when the report is built.

## 1. Question

How does team size relate to the balance between disruptive and developmental research? Wu, Wang & Evans report that, across papers, patents and software, smaller teams tend to disrupt science and technology with new ideas while larger teams tend to develop existing ones; the preprint figures also show citations rising with team size. This report asks whether the *direction* of those two trends reappears in a much smaller, independent data set: a stratified random sample of [OpenAlex](https://openalex.org) articles published {{year_min}}–{{year_max}}. Magnitudes are not compared.

The scope (OpenAlex, articles only, a fixed {{window_years}}-year citation window, eight team-size bins) was set by the human before the run. The Planner could read only the Nature preview (abstract, figure titles, Extended Data captions) and the arXiv preprint 1709.02445v2, not the Nature main text or Methods; the definitions below follow those two sources.

## 2. Method

### Disruption index

For a focal paper f published in year t with reference list R(f), the later works inside the citation window are split into three groups: NF works cite f and none of R(f); NB works cite f and at least one work in R(f); NR works cite at least one work in R(f) but not f. The index is D = (NF − NB) / (NF + NB + NR), with range −1 to 1. D near 1 means later work cites the focal paper instead of its references (disruptive); D near −1 means it cites the paper together with its references (developmental). This is the preprint's formula; the Nature Extended Data Fig. 5 caption describes the same three groups.

Raw D clusters tightly around zero, so the main outcome is the disruption percentile DP: 100 times the population-weighted mid-rank of D among all analysed papers (the preprint also reports percentiles). A variant without the NR term, D_noNR = (NF − NB) / (NF + NB), is a robustness check (H7).

### Window, team size and impact

The window contains works published in years t to t + {{window_years}} inclusive, of any OpenAlex type, excluding f itself; the same window is used for NF, NB and NR. Team size is the number of authors, binned as 1, 2, 3, 4, 5, 6–10, 11–20 and 21+. Impact is c10 = NF + NB, the citations received inside the window; lifetime citations are a secondary measure. D is defined only for papers with c10 of at least 1.

### Statistics and verdict rule

Each team-size bin is a sampling stratum, and each paper carries the weight N_h / n_h (stratum population divided by the number of complete papers in the stratum). The primary statistic is the slope of a population-weighted least-squares regression at paper level on log2(team size), so slopes read as "per doubling of team size": DP for the disruption trend (H1) and log(1 + c10) for the citation trend (H2). Confidence intervals are 95% bootstrap intervals from {{bootstrap_resamples}} resamples of papers within strata.

The verdict rule was fixed in the plan before any analysis. **match**: expected sign and the interval excludes zero. **match, not resolved**: expected sign, interval includes zero. **mismatch**: opposite sign, interval excludes zero. **inconclusive**: opposite sign, interval includes zero. Secondary checks cover raw D, rank correlation, controls for reference count, year and domain (H1c), for citations (H1d) and for all four (H1e), the extremes (H3), citation terciles (H4), domains (H5), periods (H6), D without NR (H7) and four sensitivity restrictions.

## 3. Data subset

**Filters and sampling.** The population is every OpenAlex work with publication year {{year_min}}–{{year_max}}, type article, not paratext, more than zero lifetime citations and {{refs_min}}–{{refs_max}} references: {{population_total}} works across the eight strata. For each stratum one OpenAlex `sample` request with seed {{sample_seed}} drew {{per_stratum}} papers, {{n_focal_sampled}} in total. Papers are processed round-robin across strata in the order the sample returned them, so the completed papers of a stratum are a random prefix of its sample.

**Obtaining NF, NB and NR.** For NF and NB the collector downloads every work that cites the focal paper (id, year, reference list; {{n_citing_works}} citing works so far) and classifies them locally inside the window. Papers with more than {{heavy_threshold}} lifetime citations are not downloaded; exact server-side count queries give c10 and NB instead ({{n_server_route}} papers in the analysis). The works behind NR are too many to download, so one OR-filter count query per focal paper returns U, the number of works in the window citing at least one reference, and NR = U − 1 − NB; the 1 removes the focal paper, which cites its own references. This single query is the reason for the cap of {{refs_max}} references.

**API budget.** Without an API key OpenAlex allows about 1,000 list requests per day and no cursor paging. The collector batches citer downloads (page-number paging with a completeness check), caches every response, and stops cleanly when the budget is used up. Recorded online collection runs so far: {{n_online_runs}} ({{credits_used_total}} requests; about 20 further requests went to drawing the sample and probing the API); last status: "{{stop_reason}}".

**Resulting sample.** {{n_focal_complete}} of the {{n_focal_sampled}} sampled papers have complete NF, NB and NR counts. {{n_zero_cit}} of them have no citation inside the window and are dropped from the disruption analysis, which leaves {{n_main}} papers ({{min_bin_n}}–{{max_bin_n}} per bin). The citation analysis uses {{n_cit}} complete papers and the D_noNR check {{n_noNR}}. {{share_journal_main}} of the analysed papers have a journal as primary source.

**Validation.** On {{validation_papers}} validation papers the locally computed citer and NB counts were compared with server-side counts: they agree on {{validation_matches}} of {{validation_papers}}. The focal paper was found inside its own reference-citer set in {{validation_union_ok}} of {{validation_union_checked}} checked cases, which supports the "− 1" above. NR had to be clipped at zero for {{n_nr_clipped}} papers. The Analyst gate fails if any integrity check fails (for example a negative NR).

**Table 1. Sample accounting by stratum.** N_h: stratum population; Complete: papers with complete NF, NB and NR counts; Analysed: complete papers with c10 of at least 1; Uncited: complete papers with no citation in the window; Weight: N_h divided by the complete papers; Server route: analysed papers whose NF and NB come from count queries; Journal: share with a journal as primary source.

{{table_accounting}}

## 4. Results

{{overall_sentence}} {{h1_sentence}} {{h2_sentence}}

**Disruption (H1).** The population-weighted slope of DP is {{h1_slope}} percentile points per doubling of team size (95% CI {{h1_ci}}, n = {{h1_n}}). Mean DP is {{dp_solo}} {{dp_solo_ci}} for solo authors, {{dp_mid}} for teams of 6–10 and {{dp_big}} {{dp_big_ci}} for teams of 21+. On raw D the slope is {{h1raw_slope}} {{h1raw_ci}} (verdict: {{h1raw_verdict}}), and the Spearman correlation between team size and D in the unweighted sample is {{h1_rho}} {{h1_rho_ci}} (verdict: {{h1_rho_verdict}}). Steps between neighbouring bins are not tested individually.

**How much of H1 is citation volume.** For a paper whose D is negative, more citations with the same mix push D further down, and {{popweighted_share_D_positive}} of the weighted sample has D above zero. To the extent that citations rise with team size (H2), the uncontrolled H1 slope partly restates H2. {{h1d_sentence}} That slope is {{h1d_slope}} {{h1d_ci}}; with references, year, domain and citations all controlled it is {{h1e_slope}} {{h1e_ci}} (verdict: {{h1e_verdict}}). Read the headline slope together with these two.

**Citations (H2).** The slope of log(1 + c10) is {{h2_slope}} per doubling of team size (95% CI {{h2_ci}}, n = {{h2_n}}), a change of about {{h2_pct_per_doubling}} in 1 + c10 per doubling. Median c10 is {{c10_median_solo}} for solo authors, {{c10_median_mid}} for teams of 6–10 and {{c10_median_big}} for teams of 21+; the means are {{c10_mean_solo}}, {{c10_mean_mid}} and {{c10_mean_big}}. With lifetime citations the slope is {{h2life_slope}} {{h2life_ci}} (verdict: {{h2life_verdict}}); the Spearman correlation between team size and c10 is {{h2_rho}} {{h2_rho_ci}}.

![Figure 1. Disruption against team size. (a) Mean disruption percentile per team-size bin with bootstrap 95% intervals; the dashed line marks the percentile at which D = 0; n under each tick is the number of analysed papers. (b) Raw D per bin: mean with 95% interval (filled circles) and median (open squares); the dashed line is D = 0.](../results/fig_a_disruption_vs_team_size.png){width=100%}

![Figure 2. Citations received within the window against team size, log scale: mean c10 with bootstrap 95% interval (filled circles) and median c10 (open squares). n under each tick is the number of papers in the citation analysis.](../results/fig_b_citations_vs_team_size.png){width=60%}

**Table 2. Disruption and citations by team-size bin** (DP and D on the disruption sample, c10 on the citation sample).

{{table_by_team_size}}

**Secondary checks.** {{h1c_sentence}} The slope is then {{h1c_slope}} {{h1c_ci}}. Between teams of six or more and solo authors (H3, population-weighted), the share of papers in the top 10% of D differs by {{h3d_diff}} percentage points {{h3d_ci}} (verdict: {{h3d_verdict}}) and the share in the top 10% of c10 by {{h3c_diff}} points {{h3c_ci}} (verdict: {{h3c_verdict}}). The DP slope is negative in {{h4_negative_count}} of 3 citation terciles, {{h5_negative_count}} of 4 domains and {{h6_negative_count}} of 2 periods; its interval excludes zero in {{h4_resolved_count}}, {{h5_resolved_count}} and {{h6_resolved_count}} of them. Without the NR term the slope is {{h7_slope}} {{h7_ci}} (verdict: {{h7_verdict}}).

**Table 3 (upper). Direction checks**, every check with its verdict; slopes are per doubling of team size unless the test says otherwise. **Table 4 (lower). Sensitivity restrictions.** Figure 3 shows the slopes of both tables.

{{table_checks}}

{{table_sensitivity}}

**Reading the checks.** Three cautions apply to every slope above. First, the population-weighted slopes describe mainly teams of 1–10, which carry {{weight_share_1_to_10}} of the weight (effective sample size {{kish_effective_n}}); the evidence for the 11–20 and 21+ bins is their per-bin means in Table 2 and Figures 1 and 2, not the slope. Second, field mix: the independent review (Section 7) found solo papers disproportionately in Social Sciences and mid-size teams in Health Sciences, so part of the pooled slope is a contrast between fields. Within domains the DP slope is negative in {{h5_negative_count}} of 4 and its interval excludes zero in {{h5_resolved_count}}; a domain in the first count but not the second has the expected sign, unresolved. Third, {{n_checks}} checks are judged at the 95% level without a multiplicity adjustment, so a verdict whose interval ends close to zero is fragile.

![Figure 3. Regression slopes with bootstrap 95% intervals: (a) disruption percentile, expected sign negative; (b) log(1 + c10), expected sign positive. Filled markers: interval excludes zero. n at the right of each row.](../results/fig_c_robustness.png){width=100%}

## 5. Comparison with the paper

The comparison is about direction only. The published abstract states that smaller teams tend to disrupt and larger teams tend to develop; the preprint adds modestly higher citation impact for large teams. Here the verdict is "{{h1_verdict}}" for disruption, "{{h2_verdict}}" for citations and "{{overall_verdict}}" overall.

Several things are deliberately not compared. DP here is a rank within our weighted sample, while the paper ranks within its full corpus, so percentile values are on different scales; for orientation, the preprint places D = 0 at the 70th percentile of its data, and in our sample D = 0 falls at percentile {{dp_at_zero}}. The preprint describes a decline with each additional team member; with eight bins and {{min_bin_n}}–{{max_bin_n}} papers per bin we can test a trend, not single team sizes. The ordering of the three tercile slopes (Table 3) is not tested, so the paper's statement that the decline steepens with impact is neither supported nor contradicted.

On fields, the preprint reports the pattern in about 90% of disciplines, with exceptions where conference proceedings dominate. Our four OpenAlex domains are much coarser and the domain subsamples are small, so an unresolved domain slope is not evidence of an exception. On confounding, a recent critique (Huang & Xie, arXiv 2610.07329; the Planner read only its abstract) argues that the index falls mechanically as reference lists grow. H1c therefore controls for reference count (verdict: {{h1c_verdict}}); this is not a replication of their matching procedure, and our sample is already restricted to {{refs_min}}–{{refs_max}} references.

## 6. Limitations

- **Small stratified sample.** {{n_main}} papers, {{min_bin_n}}–{{max_bin_n}} per bin: bin means have wide intervals, subgroup checks rest on far fewer papers, and {{n_checks}} checks are judged without a multiplicity adjustment.
- **Incomplete collection.** {{n_focal_complete}} of {{n_focal_sampled}} sampled papers are complete; the keyless API budget limits collection (last status: "{{stop_reason}}"). They are a random prefix of each stratum, so this costs precision, not representativeness.
- **What the slopes mean (Section 4).** Part of the DP trend runs through citation volume and part is a contrast between fields, so the headline slope is not the association of team size alone. The weighted slopes describe teams of 1–10. API list responses cap author lists at 100 ({{n_team_truncated}} analysed papers), so the 21+ bin means only "more than 20 authors".
- **Reference filter.** Papers need {{refs_min}}–{{refs_max}} references because NR is counted with one OR-filter query per paper. This excludes very short and very long reference lists, which the paper does not do.
- **Citation filters.** Sampling requires lifetime citations above zero, and the disruption analysis drops papers with no citation inside the window ({{n_zero_cit}} so far). Uncited work is outside the analysis.
- **OpenAlex coverage and NR.** OpenAlex indexes more works than Web of Science, which inflates NR and pushes raw D towards zero: the population-weighted mean D is {{popweighted_D_mean}}, {{popweighted_share_D_positive}} of the weighted sample has D above zero, and D = 0 sits at percentile {{dp_at_zero}}.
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

Every API response is cached in `data/raw/`; the compact tables are the parquet files in `data/`, with checksums, sampling seed ({{sample_seed}}) and request accounting in `data/manifest.json`. All numbers here are in `results/metrics.json`.
