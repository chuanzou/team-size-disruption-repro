# Analyst review — independent correctness audit

Audited version: `src/analyze.py` as of 12:32:53 on 2026-12-09 (the file and `results/*` were regenerated while this
audit was running; all numbers below refer to that version, n_main = 730, n_cit = 742). Offline only; no API calls.
Throwaway scripts: `/private/tmp/claude-501/s/958838797502/scratchpad/c1.py` … `c8.py`.

## Verdict

The counts, the metric, the weights, the percentile, the regression and the bootstrap are implemented as the plan
defines them, and I reproduce both headline slopes to 4 decimals from `data/works_sample.parquet` with independent
code (H1 −6.0430, H2 +0.2513). I found no bug that changes the H1 or H2 direction verdict. What the report must not
overstate is the *size* and *nature* of H1: about 37% of the DP slope disappears when 10-year citations are held
fixed, about 20% when field is held fixed, and the scale-free version of the signal (share of citers that also cite
the references) is same-sign but not resolved among papers with ≥ 10 citations. One exploratory verdict (H3, top-10%
D) rests on an unweighted pool and becomes "not resolved" when weighted. Everything else is minor or latent.

## Bugs (ranked)

**B1. H3 pools three strata without weights — changes the H3-D verdict.** `src/analyze.py:321-326`.
"Teams of 6+" is the unweighted union of bins 6-10, 11-20, 21+ (one third each in the sample; 87.4% / 11.5% / 1.1%
in the population). As implemented: top-10% D share difference −0.084 [−0.166, −0.007] → "match". Population-weighted
within the 6+ group: −0.080 [−0.168, +0.005] → "match, not resolved". H3 top-10% c10: +0.174 as implemented, +0.114
[+0.036, +0.195] weighted → still "match". Does not touch H1/H2. Smallest fix: weight the 6+ group by `w_main` /
`w_cit` (weighted mean and a stratified bootstrap), or compare bin 6-10 with bin 1 only, as the plan words it.

**B2. Weight denominator uses papers left after the c10 = 0 drop.** `src/analyze.py:72-76, 154, 158-160`.
`w_main = N_h / n_main,h`, but N_h counts all papers in the stratum, including those with no citation in the window
(12 dropped: 4/2/3/0/2/1/0/0 by bin). Solo papers are over-weighted by 93/89 = 4.5%. Effect on H1: −6.043 → −6.054
with `N_h / n_complete,h`. No verdict changes. Fix: divide by the complete count per stratum, or say in the report
that the target population is "papers with ≥ 1 citation in the window" with N_h as an approximation.

**B3. Team size is capped at 100 by the API list response.** `src/collect_openalex.py:123, 145`.
30 of 200 papers in the 21+ stratum (17 of the 92 analysed) have exactly 100 authorships, i.e. a truncated list;
`log2_team` is understated for them. Their weight share is 0.05%, so weighted slopes are unaffected; it matters only
for any statement about "the largest teams". Fix: state it; do not interpret the 21+ bin beyond "more than 20".

**B4 (latent, 0 cases in the data). No self-exclusion on the citer side.** `src/disruption.py:96-119`,
`src/collect_openalex.py:219`. A focal paper that lists itself as a reference would be counted as its own NB citer
(local and server route). Here 2 citers are focal ids and none cites itself. Fix: skip `citer_id == focal_id` when
building `by_focal` (`analyze.py:86-90`) and add a unit test.

Fixed during the audit, verified: the citation set used to be every paper with a known c10 (797), which included 55
papers at sample ranks 93-99 from which the 3 highly cited ones (lifetime 950, 1,726, 3,417) were missing because
they need count queries. The current code (`analyze.py:149-156`) uses complete papers only; H2 moved 0.2497 → 0.2513.

## Limitations worth stating in the report

**L1. A large part of the DP trend runs through citation count.** 72% of papers (weighted) have D < 0, and for those
|D| ≈ c10·(2s−1)/NR (s = NB/c10), so more citations push D, and DP, down mechanically (corr(DP, log c10) = −0.44 among D < 0,
+0.10 among D > 0). Population-weighted slopes of DP on log2 team size, HC1 95% CIs:

| Model | Slope | 95% CI |
|---|---|---|
| Baseline (as reported) | −6.04 | [−8.32, −3.76] |
| + log(1 + c10) | −3.80 | [−5.91, −1.68] |
| + n_refs | −6.07 | [−8.32, −3.81] |
| + field fixed effects (23 fields) | −4.70 | [−7.30, −2.11] |
| + field, year fixed effects, n_refs, log(1 + c10) | −2.98 | [−5.33, −0.63] |
| c10 ≥ 10 only (n = 532) | −4.28 | [−6.98, −1.59] |
| c10 ≥ 10, + log(1 + c10) | −3.11 | [−5.75, −0.48] |

The sign survives every variant, so the H1 verdict stands. The report should give the controlled slope next to the
headline and say that the uncontrolled slope partly restates H2. Smallest fix: add the "+ log(1 + c10)" row to
`run_checks` and to the forest plot.

**L2. The scale-free signal is weaker than DP suggests.** NB share s = NB/c10 does not depend on NR or on citation
volume. Slope of s on log2 team size: +0.042 [+0.019, +0.066] (all papers); +0.019 [−0.003, +0.040] for c10 ≥ 10;
+0.009 [−0.014, +0.032] for c10 ≥ 10 with citations, references and field controlled. Share with D > 0, c10 ≥ 10:
−0.033 [−0.070, +0.004]. Percentile of D_noNR, c10 ≥ 10: −1.67 [−4.08, +0.74]. Expected sign everywhere, resolved
only when low-cited papers are included. H7 as reported (−3.18 [−5.43, −0.77]) is correct.

**L3. Field mix.** Solo papers are 53% Social Sciences; bins 6-20 are about 48% Health Sciences. Weighted mean DP by
domain: Social 59.3, Physical 50.4, Life 49.6, Health 44.4. The largest domain, Physical Sciences (n = 289), shows
no trend (−0.25 [−4.59, +3.92], already in the notes). The pooled slope is partly a between-field contrast.

**L4. The weighted slope describes teams of 1-10.** Weight shares: bins 1 to 6-10 carry 97.2%, bin 11-20 2.6%, bin
21+ 0.25% (Kish effective n = 555 of 730). The 184 papers in the two largest bins barely enter the headline number.
Leave-one-bin-out H1: −4.70 (drop 6-10) to −7.23 (drop 1); H2: +0.237 to +0.296. Unweighted OLS: −4.38. No sign flips.

**L5. Reference count is not driving it.** Controlling n_refs leaves the slope at −6.07. Within reference-count
terciles: −7.81 [−12.04, −3.59] (5-17 refs), −6.56 [−10.47, −2.66] (18-31), −3.01 [−6.15, +0.12] (32-98).

**L6. Multiplicity and marginal intervals.** 34 checks are judged at 95% without adjustment. Three "match" verdicts
have an interval that ends within 0.01 of zero: H3 top-10% D (−0.007), H2 Physical Sciences (+0.001), H2 2000-2004
(+0.005). Treat them as fragile. The Spearman bootstrap (`analyze.py:221-233`) is not stratified and subgroup
bootstraps hold subgroup sizes fixed; both effects are small.

## Checks that pass

- **NF/NB, pre-filtered `rel_refs`.** Recomputed from the raw cache with full, unfiltered reference lists, per-paper
  window and self-exclusion: 0 mismatches in 782 locally counted papers. Recomputed from `citers.parquet`: 0 of 782.
- **`cites` filter versus `referenced_works`.** 0 of 32,381 returned citing works lack a focal id of their batch.
- **Batches.** 16 batches, 170 pages; distinct ids equal `meta.count` in all 16 (largest 2,466). Every batch year
  range covers each member's window; the window is applied per focal paper (`disruption.py:113`).
- **NR = U − 1 − NB.** 742 count queries matched to their focal paper by reference list; window is t..t+10 in all
  742; stored U equals the cached count in all 742; NR recomputed: 0 mismatches; minimum NR = 11, none clipped.
- **Validation, server route.** Focal paper inside its own union and server = local counts: 8 of 8. Server route:
  15 papers (0/1/1/1/0/2/2/8 by bin); c10 ≤ lifetime citations for all 742 (median ratio 0.64). U per reference
  does not drop above 50 references (median 126 versus 120), so long OR filters are not truncated.
- **Complete set is an exact prefix.** Ranks 0-92 in six strata, 0-91 in 11-20 and 21+; no gaps, no heavy paper
  missing inside the prefix. Citers are downloaded in year order (`collect_openalex.py:173`), but completeness is
  set by the round-robin count stage (`collect_openalex.py:214`), so the plan's ordering rule holds.
- **Sample order is random.** Within-stratum Spearman of sample rank with lifetime citations −0.15 to +0.08, with
  work id −0.10 to +0.08. Complete versus not complete, pooled within strata: log lifetime citations +0.07
  (p = 0.28), references +1.4 (p = 0.11), year +0.05 (p = 0.77); domain mix chi-square p = 0.54; heavy share 2.0%
  versus 2.9%. 2 of 16 per-stratum tests have p < 0.05 (references in bins 1 and 6-10, opposite signs). In bin 1 the
  analysed half is somewhat more cited (median 25 versus 14, p = 0.08), which works against H2, not for it.
- **Weights and percentile.** `w_main` equals N_h / n_h exactly; DP equals an independent O(n²) weighted mid-rank
  (max difference 2e-13); 26 papers with D = 0 and other ties handled by mid-rank; DP at D = 0 is 74.2.
- **Headline slopes.** H1 −6.0430 (closed form and matrix WLS) versus −6.0430 in `metrics.json`; H2 +0.2513 versus
  +0.2513.
- **Bootstrap.** Resampling papers within strata with fixed weights: my rerun [−8.33, −3.76]; recomputing DP inside
  every resample: [−8.27, −3.77]; HC1 sandwich: [−8.32, −3.76]; reported: [−8.26, −3.75]. The intervals are not too
  narrow. H2: mine [+0.152, +0.352], reported [+0.148, +0.353].
- **Raw D, unweighted per-bin medians.** −0.0004, −0.0007, −0.0016, −0.0017, −0.0020, −0.0038, −0.0023, −0.0052
  (Spearman with bin index −0.98). The percentile transform does not create the trend.
- **Bins, categories, NaN.** Team size agrees with the stratum for all 1,600 papers; no duplicate focal ids; bin
  order fixed by `BIN_ORDER`; one paper without a domain kept as "Unknown"; no rows lost between the complete set
  (742) and the analysis sets (730 / 742). Unit tests: 16 of 16 pass.

---

## Addendum: second audit after the sample top-up (9 Dec 2026, about 19:12–19:15 EST)

Everything above refers to the first build (742 complete papers, n_main = 730). After the OpenAlex budget reset
the collector completed 1,535 of the 1,600 sampled papers. A second, separate Claude Code subagent re-audited
the enlarged data: offline, read-only, with its own code, without re-running `analyze.py`. Its report is
condensed below; numbers are as it returned them.

**Overall: all five items pass. Nothing found that changes the H1 or H2 direction verdict.**

1. **NF/NB from the raw cache: pass.** Recomputed from the raw pages with full reference lists, window
   [t, t+10] and self-exclusion: 0 mismatches of 1,560 downloaded focal papers; from `citers.parquet`: 0 of
   1,560. All 32 download batches have distinct ids equal to the server-side count and a complete page set;
   60,425 distinct citers in the raw cache equal the `citers.parquet` id set. (1,560 downloaded versus 1,535
   complete: the last wave's citers were downloaded but its count queries stopped at the budget; those 25
   papers have no U and are not analysed.)
2. **NR and D: pass.** Cached count equals the stored U in 1,535 of 1,535; NR = U − 1 − NB and D: 0 mismatches
   of 1,535. No negative or clipped NR (minimum 11). Server-count route: 40 papers, all above 500 lifetime
   citations, stored counts equal the cached counts in 40 of 40, c10 ≤ lifetime citations in all; by bin
   1/5/3/3/1/2/7/18.
3. **Sample integrity: pass.** The complete set is an exact rank prefix in all 8 strata (192 of 200 complete
   in seven strata, 191 in 21+; no gaps). No failed download checks. Team-size bin equals stratum for 1,600 of
   1,600; no duplicate focal ids. The sample order matches the cached sample responses (seed 42).
4. **Headline slopes and weights: pass.** Column `w` equals N_h / n_complete,h exactly. Own weighted mid-rank
   versus column DP: maximum difference 8e-13. H1: −5.2153 (metrics.json −5.21535); H2: +0.2497
   (metrics.json +0.24973). Own heteroskedasticity-robust intervals [−6.77, −3.66] and [+0.181, +0.319],
   against bootstrap [−6.78, −3.65] and [+0.181, +0.321].
5. **New half versus old half: pass, with one thing to be aware of.** The first 742 papers alone still give
   the earlier numbers (H1 −6.054, H2 +0.2513), so the old data are unchanged. Counts, routes and citation
   ratios are alike in both halves (server route 2.0% versus 3.2%, Fisher p = 0.20; median c10 21 versus 19).
   The H1 slope is smaller in the new half: −4.46 [−6.57, −2.34] against −6.05 [−8.33, −3.78] (difference
   z = −1.01, not resolved); H2 is +0.248 against +0.251. Sign and resolution hold in each half separately.
   The shift sits in the 6–10 bin (mean DP 39.1 old, 48.0 new, Mann-Whitney p = 0.015; all other bins
   p ≥ 0.22), one nominal hit in eight bins and consistent with sampling noise; no data-quality cause found.
   This is why the pooled H1 slope moved from −6.05 to −5.22.

**Not checked in the second audit:** the bootstrap intervals themselves (compared only with the robust
intervals above); all checks other than the two "All papers" rows (controls, H3–H7, subgroups, S1–S4);
figures, tables and the report text against the new numbers; unit tests; the 8 validation papers, which still
come only from the first run, none from the new half; whether the server-side counts for the 25 new
highly cited papers are right in themselves (only internal consistency can be checked offline); the 27
papers with author lists truncated at 100.
