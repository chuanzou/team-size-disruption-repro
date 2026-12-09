# Build log

Times are US Eastern (EST), 9 Dec 2026. One line per step; newest at the bottom.

- 12:08 Probed environment (Python 3.12, uv, git, graphviz; no `claude` CLI on PATH, no ANTHROPIC_API_KEY).
- 12:10 Probed OpenAlex API. Finding: without an API key the budget is 1,000 credits/day shared per IP;
  list requests cost 1 credit, singleton lookups cost 0. This drives the collection design (batched citer
  downloads, one exact count query per focal paper for NR, budget-aware resumable collector).
- 12:17 C1 done: repo skeleton, .venv (uv, Python 3.12), requirements.txt, .gitignore, role prompts in prompts/.
- 12:14 C3 done: `src/disruption.py` + 16 unit tests on a hand-made citation graph (all pass).
- 12:17 C2 step 1: stratified focal sample drawn (8 strata x 200, 16 credits).
- 12:19 Planner agent (Claude Code subagent, prompt `prompts/planner.md`) delivered `results/plan.md` and
  `artifacts/planner/paper_notes.md`. It read the Nature preview page and the arXiv preprint.
- 12:20 First online collection attempt failed with HTTP 401: cursor paging needs an API key. Cost: 1 credit.
  Fix: page-number paging (works without a key) plus a completeness check (distinct ids == server count).
- 12:27 C2 done: online run used 973 credits and stopped cleanly at the reserve. 742 of 1,600 sampled focal
  papers have complete counts (92-93 per stratum), 32,098 citing works stored. Validation: local NF+NB and NB
  equal the server-side counts for 8 of 8 test papers.
- 12:31 C4 done: `src/analyze.py` implements the plan's acceptance checks. H1 and H2 both "match".
- 12:33 Design figure (C8) delivered by a Claude Code subagent: `design/figure1.pdf` / `.png`.
