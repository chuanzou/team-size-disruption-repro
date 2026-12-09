# Paper notes — Wu, Wang & Evans (2019), "Large teams develop and small teams disrupt science and technology", Nature 566:378–382

Written by the Planner on 2026-12-09. Everything below is paraphrased; no long verbatim quotes.

## 1. Sources actually read

| # | Source | What was readable | Used for |
|---|--------|-------------------|----------|
| S1 | https://www.nature.com/articles/s41586-019-0941-9 (reached after a cookie redirect; subscription preview) | Abstract; titles of main Figs. 1–4 (titles only, no caption bodies); full captions of Extended Data Figs. 1–10; data-availability statement. Main text, Methods and Supplementary Information were NOT visible. Read through an automated page-to-text summariser, not by eye. | Final-version claims, ED-figure details, sample sizes |
| S2 | https://arxiv.org/abs/1709.02445 (abstract page) and https://arxiv.org/pdf/1709.02445v2 (preprint PDF, v2 of 11 Sep 2017, title "Large Teams Have Developed Science and Technology; Small Teams Have Disrupted It"); pages 1–24 read directly | Full main text, Fig. 1–3 with captions, Materials and Methods, supplementary text, Figs. S1–S8 | Definition of D, figure axes, methods, preprint-version numbers |
| S3 | Europe PMC record for DOI 10.1038/s41586-019-0941-9 (PMID 30760923) | Abstract only. The record reports no PMC copy and no open-access full text. | Confirming that no PMC author manuscript exists |
| S4 | https://arxiv.org/abs/2610.07329 (abstract page only) — Huang & Xie, "Large scientific teams are more, not less, disruptive", Oct 2026 | Abstract only | A recent critique relevant to confounding (see section 8) |

Not readable: the NSF public-access copy (https://par.nsf.gov/servlets/purl/10109889) exceeded the fetch size limit. The Nature main text and Methods were never read.

**Consequence.** The preprint (S2) and the published article differ: the preprint reports "more than 50 million" works, the published abstract "more than 65 million"; the preprint has 3 main figures, the published version 4; preprint notation is N(A), N(B), N(C), published notation is n_i, n_j, n_k. Any number below that comes from S2 is labelled "preprint" and must not be presented as a number from the Nature article.

## 2. Claims of the paper (own words)

From the published abstract (S1, S3):
1. Across papers, patents and software products from 1954–2014 (more than 65 million items), smaller teams tend to disrupt science and technology with new ideas and opportunities, while larger teams tend to develop existing ones.
2. Large-team work builds on more recent and more popular prior work and gets attention quickly; small-team work reaches further into the past, is seen as disruptive, and succeeds later, if at all.
3. These differences grow with the impact of the work.
4. Differences in topic and research design explain only a small part of the relationship; most of it appears within individuals as they move between smaller and larger teams.
5. Policy conclusion: both small and large teams matter, so support a diversity of team sizes.

Additional statements from the preprint main text (S2; preprint wording, not verified against the Nature text):
- Large teams produce work with modestly higher citation impact, while disruption declines monotonically with each additional team member.
- Going from 1 to 50 team members, disruption (percentile) drops by 70% for papers, 30% for patents, 50% for software (preprint numbers).
- Solo authors are as likely as five-person teams to produce a top-5%-cited paper but 72% more likely to produce a top-5%-disruptive one; ten-person teams are 50% more likely to produce a top-5%-cited paper (preprint numbers).
- The negative slope of disruption against team size is steeper for higher-impact papers.
- The pattern holds across time periods and about 90% of disciplines; exceptions are fields where conference proceedings are the norm (engineering, computer science), which WOS covers poorly.
- About one third of the team-size effect is between-scientist; about two thirds remains within the same scientist (preprint numbers; author fixed-effects versus random-effects models).
- Only works with one or more citations are shown.

## 3. Definition of the disruption index

- Verified in the preprint (S2, Fig. 1 and Fig. S3): D = P(A) − P(B) = (N(A) − N(B)) / (N(A) + N(B) + N(C)), where among subsequent works A cite only the focal work, B cite both the focal work and at least one of its references, and C cite only its references (not the focal work). Range −1 to 1; D = 1 when all subsequent attention goes to the focal work alone, D = −1 when it is always co-cited with its references, D = 0 is neutral.
- Verified in the Nature ED Fig. 5 caption (S1): citing works are of type i (cite only the focal work), j (cite the focal work and its references), k (cite only its references).
- Mapping used in this project: NF = n_i = N(A); NB = n_j = N(B); NR = n_k = N(C); D = (NF − NB) / (NF + NB + NR).
- NOT verified: the exact formula as printed in the Nature main text (it was not visible). It is assumed to be the same expression with n_i, n_j, n_k; this is consistent with the ED Fig. 5 caption, which calls D0 "the main-text definition" and defines D3 = n_i / (n_i + n_j).
- The index is attributed in the preprint to an earlier reference (ref. 16 there; the reference list was not read, so the citation is not verified here).
- Alternative measures. Nature ED Fig. 5g–i (S1): D1 = D0 without self-citations; D2 = D0 using only popular references (top quartile by citations, at least 24); D3 = n_i / (n_i + n_j); D4 = like D3 but counting citations rather than papers; all decrease with team size in a random sample of 100,000 WOS papers (97,188 after dropping missing data). Preprint Fig. S3: f1 = N(A)/(N(A)+N(B)), f2 = (N(A)−N(B))/(N(A)+N(B)), f3 = (N(A)−N(B))/N(C); all three decrease with team size. The "no-NR" variant planned here equals f2 = 2·D3 − 1.
- Worked examples (preprint Fig. 1, read from the figure): Bak et al. 1987, D = 0.86, 3 authors; Davis et al. 1995, D = −0.58, 7 authors; Randall & Sundrum 1999, D = −0.004, 2 authors.
- Main results are shown as a disruption percentile (DP), not raw D. Preprint Fig. 3 caption: D = 0 corresponds to DP = 70. Raw D values cluster tightly around zero (preprint Fig. S2), which is why regression coefficients on raw D are tiny (preprint: −0.00027 and −0.00018 per team member).
- How the percentile is computed: preprint Fig. S5 says it is based on the distribution of D over all papers (there, for the widest window). The exact procedure in the Nature version is not verified.

## 4. Data the authors used

Published version (S1, ED captions):
- Web of Science research articles 1954–2014: 24,174,022 articles in ED Fig. 3a; 27,728,266 papers with at least one citation in ED Fig. 2. (The summariser also reported "22,174,022" for ED Fig. 7; whether that is a real inconsistency or a reading error is not verified.)
- US patents: 2,548,038, 2002–2014. GitHub repositories: 26,900, 2011–2014.
- Author-controlled regressions: 96,386,516 article–scholar records from 38,000,470 name-disambiguated scholars (ED Fig. 3b).
- Window test: 166,310 WOS articles published in 1970, windows of 5 to 40 years (ED Fig. 3d–h), and the same for 1954–2014 papers (ED Fig. 3i–m).
- Journal/field breakdown: 15,146 journals, 258 subfields, 10 major fields (ED Fig. 4).
- Data availability: http://lingfeiwu.github.io/smallTeams (not visited).

Preprint (S2, Materials and Methods): WOS 43,661,387 papers and 615,697,434 citations for 1900–2014; analysis restricted to 1954–2014 (42,045,077 papers, 66% cited at least once). USPTO applicant citations only. GitHub "citations" are forks by core members. WOS indexes journal articles only.

## 5. Citation window in the paper

- Preprint Fig. S6: with a 10-year window, D(10) and C(10) were computed for papers published 1954–2004; the decline of D and the rise of C with team size hold for 5, 10, 20, 30 and 40-year windows (also Fig. S5 for the 1970 cohort). Nature ED Fig. 3d–m states the same robustness.
- Whether the headline figure uses all citations up to 2014 rather than a fixed window is NOT verified (the Methods were not readable). The preprint text implies no fixed window in the headline analysis.
- Preprint Figs. S26–S27 and Nature ED Fig. 7e–f: the relation between disruption and citation impact is negative in the short term (about 10 years) and turns positive in the long term (30 years). This matters for a 10-year window: disruptive papers look less cited within it.

## 6. Which figure supports which claim

Nature figure numbers are mapped from their titles (S1) to the preprint figures with matching titles/content (S2). Panel letters of the Nature main figures are NOT verified.

| Claim | Nature figure (title from S1) | Preprint figure actually read (S2) | What the read figure shows |
|-------|------------------------------|------------------------------------|----------------------------|
| Definition and examples of D | Fig. 1 "Quantifying disruption"; ED Fig. 1 | Fig. 1 | Citation trees for three papers; schematic with D = 0, 1, −1 |
| Disruption falls, citations rise with team size | Fig. 2 "Small teams disrupt whereas large teams develop"; ED Fig. 3a | Fig. 2A–C | x: team size 1–10 (insets to about 100); left y: disruption percentile (green, falling); right y: citations (red, rising); grey bootstrapped 95% CI; dashed line at D = 0; only works with one or more citations |
| Same for extreme outcomes | Fig. 2 (panels not verified) | Fig. 2D–F | x: team size; y: "relative ratio" = observed share of a team size among top-5% disruptive / top-5% cited works divided by the share expected if independent of team size |
| Decline holds at every impact level and is steeper for high impact | Fig. 3 "Small teams disrupt across impact levels and fields" | Fig. 3A | x: team size 1–10; y: DP; one curve per citation-percentile band (<10, 10–50, 50–75, 75–90, 90–95, >95) |
| Decline holds across fields | Fig. 3; ED Fig. 4 | Fig. 3B, S8 | x: team size; y: DP; one curve per subfield |
| Effect persists within the same author | Fig. 3 (panel not verified); ED Fig. 3b | Fig. 3C | Matrix of shifts in DP and citation percentile for the same author across team sizes |
| Small teams cite older, less popular work | Fig. 4 "Small and large teams behave differently in their search through past work"; ED Fig. 6 | Fig. 2G–L | x: team size; y: mean reference age (falls) and median reference popularity (rises) |
| Small-team work is cited later | ED Fig. 7 | Fig. 3D | x: team size; y: Sleeping Beauty (delay) percentile, falling |
| Robust to period and window length | ED Fig. 3c–m | Fig. S4D, S5, S6 | Raw D against team size by cohort; D(t), DP(t), C(t) for t = 5…40 years |
| Robust to the definition of D | ED Fig. 5g–i | Fig. S3A | Alternative measures all decline with team size |
| Distributions differ between team sizes | ED Fig. 2 | Fig. S2 | Distributions of D and citations by team size 1–10; pairwise tests all significant |

Approximate values read by eye from preprint Fig. 2A (articles), for orientation only and not to be quoted as paper numbers: DP about 85 for solo authors falling to about 40 at ten authors; citations rising from roughly 22 to 31 over the same range.

Summary statistic for citations: the Nature ED Fig. 3a caption says median citations; the preprint Fig. 2 caption says average citations. Which one the Nature Fig. 2 uses is not verified, so the reproduction reports both.

## 7. Details that shape the reproduction

- Population in the paper: all WOS journal articles with at least one citation, all team sizes; main plots show team sizes 1–10.
- Disruption is summarised as the mean percentile per team size with bootstrapped 95% CIs.
- Self-citations are included in the main definition (D1 without them is a robustness check).
- Review articles behave the same way (preprint Fig. S7), so they were not excluded in the main analysis as far as the preprint shows.
- Raw D shrinks towards zero for later cohorts because NR grows with the size of the literature (preprint Fig. S4); a 2000–2010 cohort should therefore show raw D very close to zero and the percentile is the more informative scale.

## 8. Known criticism (abstract only, S4)

Huang & Xie (arXiv 2610.07329, Oct 2026; abstract only read) argue that larger teams cite more references and that the standard index falls mechanically as reference lists get longer; after equalising reference-count distributions across team sizes they report that the negative relationship reverses. This is not part of the target paper, but it is the reason the plan asks the Analyst to control for reference count, and it is directly relevant because the fixed sampling filter truncates reference counts to 5–100.

## 9. Not verified (collected)

- Nature main text, Methods, Supplementary Information, and the panel layout and axes of Nature Figs. 1–4.
- The printed formula for D in the Nature version.
- Whether the Nature headline figures use a fixed citation window.
- Whether the Nature Fig. 2 plots mean or median citations.
- All percentages in section 2 marked "preprint".
- The original source of the disruption index (reference list not read).
