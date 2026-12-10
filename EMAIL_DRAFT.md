# Draft email to Yifang (not sent)

**Subject:** Coding test submission: Project 2 (paper reproduction) and Design Test A

Hi Yifang,

Here is my submission for the coding test. I attempted Project 2, task T1 (reproducing Wu, Wang & Evans, Nature 2019), and Design Test Option A for the same project.

- Repository: https://github.com/chuanzou/team-size-disruption-repro
- Demo video (3 minutes, with captions; no voice narration): https://github.com/chuanzou/team-size-disruption-repro/blob/main/video/demo.mp4
- Design Test deliverable (agent workflow figure): https://github.com/chuanzou/team-size-disruption-repro/blob/main/design/figure1.pdf (PNG: https://github.com/chuanzou/team-size-disruption-repro/blob/main/design/figure1.png)
- Report: https://github.com/chuanzou/team-size-disruption-repro/blob/main/report/report.pdf

What works. A four-role agent pipeline (Planner, Collector, Analyst, Writer) with a small harness that gates each stage, retries failures at most twice and logs every step to disk. `python src/run_pipeline.py` runs end to end on the cached data. On a stratified random sample of OpenAlex articles from 2000 to 2010, the disruption index falls and 10-year citations rise as team size grows, which is the direction the paper reports; both confidence intervals exclude zero.

What is incomplete. I tested the direction of the findings, not their magnitude. Of the 1,600 sampled papers, 1,535 have complete citation counts; OpenAlex allows about 1,000 list requests per day without an API key, so the collection took two daily budgets and the last 65 papers are missing (the collector is resumable). Only papers are covered (no patents or software). The option to re-run the Planner and Writer through the Claude Code CLI is implemented but was not tested on my machine. The README lists these points together with the main technical decisions and the limitations.

Project 2 is the only coding project I attempted.

Thank you for your time, and I am happy to walk through any part of it.

Best regards,
Chuan Zou
