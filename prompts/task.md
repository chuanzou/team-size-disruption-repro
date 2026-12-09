# Task given to the agent system

**Input question.** How does team size influence the balance between disruptive innovation
and developmental research in science and technology?

**Target paper.** Wu, L., Wang, D. & Evans, J. A. "Large teams develop and small teams disrupt
science and technology." *Nature* 566, 378–382 (2019). https://www.nature.com/articles/s41586-019-0941-9

**Expected output.** A PDF report describing the reproduced findings, analysis and figures, plus the
scripts, intermediate data artifacts and reproduction instructions.

## Operating constraints (fixed by the human before the run)

- Data source: OpenAlex REST API (https://api.openalex.org). SciSciNet is NOT used (bulk download too large).
- Scope: journal articles only (no patents, no software), publication years 2000–2010.
- Goal: reproduce the DIRECTION of the main findings (disruption falls and citations rise with team size);
  exact magnitudes are not expected to match.
- Citation window: fixed, 10 years after publication (citing works published in years t..t+10).
- Team size = number of authors. Bins: 1, 2, 3, 4, 5, 6-10, 11-20, 21+.
- API budget: without an API key OpenAlex allows about 1,000 list requests per day (singleton lookups are
  free). Every response must be cached on disk; the collector must be resumable and budget-aware.
- Every agent step leaves its inputs and outputs on disk under artifacts/<role>/.
