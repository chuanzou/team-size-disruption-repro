# Narration script with time codes

Matches `video/demo_silent.mp4` (3:09 long). Each line is one caption; it stays on screen for the
time shown, and the green bar at the bottom edge fills as the time runs out. Read the caption aloud when
it appears. The pace is about 115 words per minute, with a short pause after every caption.


## Shot 1: The task (from 0:03)

- `0:03` (9.7 s)  This is Project 2, task T1: use an AI agent system to reproduce a 2019 Nature paper.
- `0:12` (9.1 s)  The paper says that large teams get more citations, and small teams do more disruptive work.
- `0:21` (7.5 s)  I test the direction of these two trends on a sample from OpenAlex.

## Shot 2: System design (from 0:29)

- `0:29` (3.3 s)  This is the system design.
- `0:32` (7.5 s)  It has four agents: a Planner, a Collector, an Analyst and a Writer.
- `0:40` (10.2 s)  A small harness runs them in order, checks each stage, and retries a failed stage at most twice.
- `0:50` (3.9 s)  Every step is saved to disk.

## Shot 3: Planner (from 0:54)

- `0:54` (6.0 s)  The Planner agent read the paper and wrote a plan.
- `1:00` (7.0 s)  The plan lists the hypotheses to test and defines the disruption index.
- `1:07` (7.5 s)  It also fixes the rule for a match before any data are analysed.

## Shot 4: Running the pipeline (from 1:14)

- `1:14` (5.4 s)  The disruption index has unit tests, and they pass.
- `1:20` (5.4 s)  Now I run the whole pipeline with one command.
- `1:25` (6.0 s)  The log shows each agent at work: planner, collector, analyst.
- `1:31` (6.5 s)  Then the writer builds the report, about eleven seconds in total.

## Shot 5: Artifacts and API budget (from 1:38)

- `1:38` (4.9 s)  Every step leaves a record with its checks.
- `1:42` (6.5 s)  The free OpenAlex API allows about a thousand requests a day,
- `1:49` (6.5 s)  so the collector stops cleanly when the budget is used up.
- `1:55` (6.0 s)  Local counts and server counts agree on all validation papers.

## Shot 6: Result (from 2:01)

- `2:01` (2.8 s)  Here is the result.
- `2:04` (9.7 s)  The disruption percentile falls from about 58 for solo authors to about 36 for the largest teams.
- `2:14` (3.3 s)  Citations rise with team size.
- `2:17` (4.9 s)  Both trends match the direction in the paper.

## Shot 7: Robustness checks (from 2:22)

- `2:22` (4.4 s)  This figure repeats the test in sub-samples.
- `2:26` (3.9 s)  The direction is the same everywhere.
- `2:30` (6.5 s)  One caveat: part of the disruption trend comes from citation counts.

## Shot 8: Report (from 2:37)

- `2:37` (6.5 s)  The Writer agent turns the results into a six-page PDF report.
- `2:43` (6.5 s)  Every number in it is filled in from the results file.

## Shot 9: What is incomplete (from 2:50)

- `2:50` (9.7 s)  What is incomplete: 1,535 of the 1,600 sampled papers are complete, because of the daily API limit.
- `2:59` (6.5 s)  I tested only the direction of the findings, not their size.
- `3:06` (3.0 s)  Thank you.
