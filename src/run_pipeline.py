"""Harness: run the four agent stages in order, with gates, retries and on-disk artifacts.

    Planner -> Collector -> Analyst -> Writer

Each stage has (1) a role prompt in prompts/<role>.md, (2) a tool it runs, (3) a gate that decides whether
its outputs are acceptable. A failing stage is retried at most 2 times. Every attempt writes its inputs,
outputs, gate results and log lines to artifacts/runs/<timestamp>/<role>/ (the last run is mirrored to
artifacts/latest/). If the Analyst reports a thin team-size bin and network use is allowed, the harness
sends the pipeline back to the Collector once ("need more data" loop).

Agent backends
    --agent replay  (default)  Re-run all deterministic tools; reuse the text artifacts that the LLM agents
                               wrote at build time (results/plan.md, report/report_template.md). No LLM call,
                               no network: this is the reproducible path.
    --agent claude             Additionally let the Planner and Writer agents regenerate their text artifacts
                               by calling the Claude Code CLI in headless mode (`claude -p`) with the role
                               prompt. Requires the `claude` CLI; see README ("What is incomplete").

Usage
    python src/run_pipeline.py                 # offline, cached data, replay backend
    python src/run_pipeline.py --online        # allow the Collector to spend OpenAlex credits
    python src/run_pipeline.py --stages analyst,writer
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

ARTIFACTS = ROOT / "artifacts"
MAX_RETRIES = 2
PLAN_HEADINGS = [
    "## Research question", "## Claims to reproduce", "## Metric definitions", "## Data needs",
    "## Figure list", "## Acceptance checks", "## Known deviations from the paper",
]
log = logging.getLogger("harness")


class GateFailure(RuntimeError):
    pass


class AgentUnavailable(RuntimeError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def describe(paths: List[str]) -> List[dict]:
    out = []
    for rel in paths:
        p = ROOT / rel
        if p.is_file():
            out.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256(p)[:16]})
        elif p.is_dir():
            files = [f for f in p.rglob("*") if f.is_file()]
            out.append({"path": rel + "/", "files": len(files), "bytes": sum(f.stat().st_size for f in files)})
        else:
            out.append({"path": rel, "missing": True})
    return out


def require(cond: bool, message: str, gate: List[dict]) -> None:
    gate.append({"check": message, "ok": bool(cond)})
    if not cond:
        raise GateFailure(f"gate check not satisfied: {message}")


# --------------------------------------------------------------------------- LLM backend (optional)
def run_claude_agent(role: str, instruction: str, timeout: int = 1800) -> str:
    """Run one role as a headless Claude Code agent. Returns the agent's final message."""
    exe = shutil.which("claude")
    if exe is None:
        raise AgentUnavailable("`claude` CLI not found on PATH; use --agent replay or install Claude Code")
    prompt = (
        f"You are the {role.capitalize()} agent. Read prompts/{role}.md and prompts/task.md and follow them exactly. "
        f"{instruction} Work only inside this repository. Finish with a summary of at most 150 words."
    )
    proc = subprocess.run(
        [exe, "-p", prompt, "--permission-mode", "acceptEdits", "--allowedTools", "Read,Write,Edit,Glob,Grep,WebFetch"],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"claude agent for role {role} exited with {proc.returncode}: {proc.stderr[-500:]}")
    return proc.stdout.strip()


# --------------------------------------------------------------------------- stages
def stage_planner(ctx: dict, gate: List[dict]) -> dict:
    result = {"mode": ctx["agent"]}
    if ctx["agent"] == "claude":
        result["agent_message"] = run_claude_agent("planner", "Write artifacts/planner/paper_notes.md and results/plan.md.")
    plan = ROOT / "results" / "plan.md"
    require(plan.exists(), "results/plan.md exists", gate)
    text = plan.read_text()
    for h in PLAN_HEADINGS:
        require(h in text, f"plan has section '{h}'", gate)
    for term in ["NF", "NB", "NR", "H1", "H2"]:
        require(term in text, f"plan mentions {term}", gate)
    require((ARTIFACTS / "planner" / "paper_notes.md").exists(), "artifacts/planner/paper_notes.md exists", gate)
    result["plan_lines"] = len(text.splitlines())
    result["hypotheses"] = sorted({h for h in __import__("re").findall(r"\*\*(H\d+)", text)})
    return result


def stage_collector(ctx: dict, gate: List[dict]) -> dict:
    import collect_openalex as co

    data = ROOT / "data"
    raw_files = list((data / "raw").glob("*.json.gz")) if (data / "raw").exists() else []
    tables = ["focal_papers.parquet", "citers.parquet", "ref_citer_counts.parquet"]
    if not raw_files and not ctx["online"]:
        # fresh clone: data/raw is not in git. Use the committed tables after verifying them.
        manifest = json.loads((data / "manifest.json").read_text())
        for name in tables:
            require((data / name).exists(), f"committed table data/{name} exists", gate)
            require(sha256(data / name) == manifest["files"][name]["sha256"], f"data/{name} matches the manifest sha256", gate)
        mode = "committed tables (raw cache not present); verified against data/manifest.json"
    else:
        manifest = co.collect(online=ctx["online"], reserve=ctx["reserve"])
        mode = manifest["mode"]
    log.info("[collector] %s", mode)
    log.info("[collector] stop reason: %s", manifest["stop_reason"])
    tot = manifest["totals"]
    require(tot["focal_complete"] >= 200, f"at least 200 focal papers complete (have {tot['focal_complete']})", gate)
    thin = [s["team_bin"] for s in manifest["strata"] if s["complete"] < 20]
    require(not thin, f"every team-size stratum has >= 20 complete papers (thin: {thin})", gate)
    val = manifest.get("validation_api_vs_local", [])
    require(all(v.get("match") for v in val), f"local and server-side counts agree on all {len(val)} validation papers", gate)
    return {"mode": mode, "totals": tot, "stop_reason": manifest["stop_reason"], "this_run": manifest["this_run"],
            "per_stratum_complete": {s["team_bin"]: s["complete"] for s in manifest["strata"]}}


def stage_analyst(ctx: dict, gate: List[dict]) -> dict:
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], cwd=ROOT, capture_output=True, text=True)
    tail = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else proc.stderr[-200:]
    log.info("[analyst] unit tests: %s", tail)
    require(proc.returncode == 0, f"unit tests pass ({tail})", gate)
    import analyze

    metrics = analyze.run()
    res = ROOT / "results"
    for f in ["fig_a_disruption_vs_team_size.png", "fig_b_citations_vs_team_size.png", "fig_c_robustness.png",
              "metrics.json", "direction_check.json", "analysis_notes.md", "summary_by_team_size.csv"]:
        require((res / f).exists() and (res / f).stat().st_size > 0, f"results/{f} written", gate)
    integ = metrics["integrity"]
    require(integ["all_ok"], f"data integrity checks pass ({ {k: v for k, v in integ.items() if v is False} })", gate)
    overall = metrics["direction"]["overall"]
    primary = {c["id"]: c["verdict"] for c in metrics["checks"] if c["kind"] == "primary" and c["label"] == "All papers"}
    log.info("[analyst] direction check vs paper: H1=%s, H2=%s -> overall: %s", primary.get("H1"), primary.get("H2"), overall)
    flagged = [f"{c['id']} {c['label']}: {c['verdict']}" for c in metrics["checks"] if c["verdict"] in ("mismatch", "inconclusive")]
    for f in flagged:
        log.warning("[analyst] reported to Writer as not matching the paper: %s", f)
    need_more = metrics["min_bin_n"] < analyze.MIN_BIN_N
    if need_more:
        log.warning("[analyst] smallest bin has %d papers (< %d): more data would help", metrics["min_bin_n"], analyze.MIN_BIN_N)
    return {"overall_direction": overall, "primary_verdicts": primary, "flagged_for_writer": flagged,
            "n_main": metrics["n_main"], "min_bin_n": metrics["min_bin_n"], "need_more_data": need_more}


def stage_writer(ctx: dict, gate: List[dict]) -> dict:
    result = {"mode": ctx["agent"]}
    if ctx["agent"] == "claude":
        subprocess.run([sys.executable, "src/build_report.py", "--list-placeholders"], cwd=ROOT, check=True)
        result["agent_message"] = run_claude_agent(
            "writer", "Read results/placeholders.md for the allowed placeholders and (re)write report/report_template.md."
        )
    import build_report

    require((ROOT / "report" / "report_template.md").exists(), "report/report_template.md exists", gate)
    info = build_report.build()  # raises on unknown placeholders
    text = (ROOT / "report" / "report.md").read_text()
    require("{{" not in text, "no unresolved placeholders in report/report.md", gate)
    require(4 <= info["pages"] <= 6, f"report has 4-6 pages (has {info['pages']})", gate)
    metrics = json.loads((ROOT / "results" / "metrics.json").read_text())
    require(build_report.OVERALL_PHRASE[metrics["direction"]["overall"]] in text, "report states the overall direction verdict", gate)
    for word in ["Limitations", "fig_a_disruption_vs_team_size.png", "fig_b_citations_vs_team_size.png"]:
        require(word in text, f"report contains '{word}'", gate)
    result.update(info)
    return result


STAGES: Dict[str, dict] = {
    "planner": {
        "fn": stage_planner,
        "inputs": ["prompts/planner.md", "prompts/task.md"],
        "outputs": ["results/plan.md", "artifacts/planner/paper_notes.md"],
    },
    "collector": {
        "fn": stage_collector,
        "inputs": ["prompts/collector.md", "results/plan.md", "src/collect_openalex.py", "src/openalex_client.py", "data/raw"],
        "outputs": ["data/focal_papers.parquet", "data/citers.parquet", "data/ref_citer_counts.parquet", "data/manifest.json"],
    },
    "analyst": {
        "fn": stage_analyst,
        "inputs": ["prompts/analyst.md", "results/plan.md", "src/disruption.py", "src/analyze.py", "tests/test_disruption.py",
                   "data/focal_papers.parquet", "data/citers.parquet", "data/ref_citer_counts.parquet"],
        "outputs": ["data/works_sample.parquet", "data/works_sample.csv", "results/summary_by_team_size.csv",
                    "results/fig_a_disruption_vs_team_size.png", "results/fig_b_citations_vs_team_size.png",
                    "results/fig_c_robustness.png", "results/metrics.json", "results/direction_check.json",
                    "results/analysis_notes.md"],
    },
    "writer": {
        "fn": stage_writer,
        "inputs": ["prompts/writer.md", "report/report_template.md", "results/metrics.json", "results/analysis_notes.md",
                   "src/build_report.py"],
        "outputs": ["report/report.md", "report/report.pdf", "README.md"],
    },
}
ORDER = ["planner", "collector", "analyst", "writer"]


def run_stage(name: str, ctx: dict, run_dir: Path) -> dict:
    spec = STAGES[name]
    last_error = None
    for attempt in range(1, MAX_RETRIES + 2):  # 1 try + at most 2 retries
        adir = run_dir / name / f"attempt_{attempt}"
        adir.mkdir(parents=True, exist_ok=True)
        (adir / "input.json").write_text(json.dumps(
            {"stage": name, "attempt": attempt, "prompt_file": f"prompts/{name}.md", "agent_backend": ctx["agent"],
             "online": ctx["online"], "inputs": describe(spec["inputs"])}, indent=2))
        gate: List[dict] = []
        t0 = time.time()
        log.info("[%s] attempt %d/%d started (prompt: prompts/%s.md)", name, attempt, MAX_RETRIES + 1, name)
        try:
            result = spec["fn"](ctx, gate)
            status, error = "ok", None
        except Exception as e:  # noqa: BLE001 - every failure is logged and retried
            result, status = {}, "failed"
            error = f"{type(e).__name__}: {e}"
            (adir / "traceback.txt").write_text(traceback.format_exc())
        dt = round(time.time() - t0, 1)
        (adir / "output.json").write_text(json.dumps(
            {"stage": name, "attempt": attempt, "status": status, "seconds": dt, "error": error, "gate": gate,
             "result": result, "outputs": describe(spec["outputs"])}, indent=2, default=str))
        if status == "ok":
            log.info("[%s] attempt %d ok in %.1fs: %d gate checks passed", name, attempt, dt, len(gate))
            return result
        last_error = error
        log.error("[%s] attempt %d FAILED after %.1fs: %s", name, attempt, dt, error)
        if isinstance(error, str) and error.startswith("AgentUnavailable"):
            break  # retrying cannot help
        if attempt <= MAX_RETRIES:
            time.sleep(min(2 ** attempt, 10))
    raise SystemExit(f"stage '{name}' failed after {attempt} attempt(s): {last_error}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--online", action="store_true", help="allow the Collector to call the OpenAlex API (spends credits)")
    ap.add_argument("--agent", choices=["replay", "claude"], default="replay")
    ap.add_argument("--stages", default=",".join(ORDER), help="comma-separated subset of: " + ",".join(ORDER))
    ap.add_argument("--reserve", type=int, default=6, help="OpenAlex credits to leave unused")
    args = ap.parse_args(argv)
    stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    for s in stages:
        if s not in STAGES:
            ap.error(f"unknown stage {s}")

    run_dir = ARTIFACTS / "runs" / datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for h in [logging.StreamHandler(sys.stdout), logging.FileHandler(run_dir / "pipeline.log")]:
        h.setFormatter(fmt)
        root.addHandler(h)

    ctx = {"online": args.online, "agent": args.agent, "reserve": args.reserve}
    log.info("pipeline start: stages=%s agent=%s online=%s run_dir=%s", stages, args.agent, args.online, run_dir.relative_to(ROOT))
    summary, t0 = {}, time.time()
    queue = [s for s in ORDER if s in stages]
    looped = False
    while queue:
        name = queue.pop(0)
        summary[name] = run_stage(name, ctx, run_dir)
        if name == "analyst" and summary[name].get("need_more_data") and args.online and not looped and "collector" in stages:
            looped = True
            log.warning("[harness] analyst asked for more data: returning to the Collector once")
            queue = ["collector", "analyst"] + queue
    log.info("pipeline finished in %.1fs", time.time() - t0)
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    latest = ARTIFACTS / "latest"
    if latest.exists():
        shutil.rmtree(latest)
    shutil.copytree(run_dir, latest)
    print(f"\nartifacts: {run_dir.relative_to(ROOT)} (mirrored to artifacts/latest)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
