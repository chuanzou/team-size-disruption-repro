# Build log

Times are US Eastern (EST), 9 Dec 2026. One line per step; newest at the bottom.

- 12:08 Probed environment (Python 3.12, uv, git, graphviz; no `claude` CLI on PATH, no ANTHROPIC_API_KEY).
- 12:10 Probed OpenAlex API. Finding: without an API key the budget is 1,000 credits/day shared per IP;
  list requests cost 1 credit, singleton lookups cost 0. This drives the collection design (batched citer
  downloads, one exact count query per focal paper for NR, budget-aware resumable collector).
- 12:17 C1 done: repo skeleton, .venv (uv, Python 3.12), requirements.txt, .gitignore, role prompts in prompts/.
