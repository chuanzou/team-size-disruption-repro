"""Collector: build the OpenAlex subset needed to compute the disruption index.

Design (driven by the keyless API budget of ~1,000 list requests per day; see README):

1. SAMPLE   8 team-size strata x 200 random focal papers (`sample` + `seed`), 2 requests per stratum
            (one for the sample, one for the stratum population count used for re-weighting).
2. CITERS   Download the citing works (id, year, referenced_works) of the focal papers in batches of 50
            focal ids per query (OR filter), 200 works/page with page-number paging (cursor paging
            needs an API key). A batch is accepted only if the number of distinct works equals the
            server-side count. Used for NF and NB.
            Focal papers with more than HEAVY_THRESHOLD lifetime citations are not downloaded.
3. COUNTS   One exact server-side count per focal paper: the number of works in the citation window
            that cite at least one of its references (OR filter over <=100 reference ids). Gives NR.
            For "heavy" focal papers two more count queries give NF + NB and NB.
4. VALIDATE For 8 downloaded papers, ask the API for the same counts and compare with the local ones.

Focal papers are processed in "waves" (25 per stratum = 200 papers) and round-robin across strata
inside a wave, so the data set is balanced whenever the credit budget runs out. Everything is cached
in data/raw/, so re-running continues where the last run stopped (online) or replays it (offline).

Usage:
    python src/collect_openalex.py            # offline replay from data/raw/ (no network)
    python src/collect_openalex.py --online   # spend API credits to extend the data set
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from openalex_client import BudgetExhausted, CacheMiss, OpenAlexClient, short_id  # noqa: E402

log = logging.getLogger("collector")

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"

CONFIG = {
    "year_min": 2000,
    "year_max": 2010,
    "window_years": 10,  # citing works published in [t, t + 10]
    "per_stratum": 200,
    "seed": 42,
    "refs_min": 5,
    "refs_max": 100,  # one OR-filter query can hold 100 ids -> NR is one exact count per paper
    "heavy_threshold": 500,  # lifetime citations above which citers are not downloaded
    "wave_size": 25,  # focal papers per stratum per wave
    "batch_size": 50,  # focal ids per citer-download query
    "n_validation": 8,
}

# (bin label, OpenAlex authors_count filter expression)
STRATA = [
    ("1", "1"),
    ("2", "2"),
    ("3", "3"),
    ("4", "4"),
    ("5", "5"),
    ("6-10", "6-10"),
    ("11-20", "11-20"),
    ("21+", ">20"),
]
BIN_ORDER = [s[0] for s in STRATA]

SAMPLE_SELECT = (
    "id,doi,title,type,publication_year,authorships,referenced_works,cited_by_count,"
    "referenced_works_count,primary_topic,primary_location"
)
CITER_SELECT = "id,publication_year,referenced_works"


def team_bin(n: int) -> str:
    if n <= 5:
        return str(n)
    if n <= 10:
        return "6-10"
    if n <= 20:
        return "11-20"
    return "21+"


def stratum_filter(expr: str) -> str:
    c = CONFIG
    return (
        f"publication_year:{c['year_min']}-{c['year_max']},type:article,is_paratext:false,"
        f"cited_by_count:>0,referenced_works_count:{c['refs_min']}-{c['refs_max']},authors_count:{expr}"
    )


def window_filter(year_from: int, year_to: Optional[int] = None) -> str:
    y1 = (year_to if year_to is not None else year_from) + CONFIG["window_years"]
    return f"publication_year:{year_from}-{y1}"


# --------------------------------------------------------------------------- stage 1: sample
def sample_focal(client: OpenAlexClient) -> (pd.DataFrame, Dict[str, int], Dict[str, int]):
    rows, population, dropped = [], {}, {}
    for s_idx, (label, expr) in enumerate(STRATA):
        flt = stratum_filter(expr)
        population[label] = client.count(flt)
        data = client.get(
            "/works",
            {
                "filter": flt,
                "select": SAMPLE_SELECT,
                "sample": CONFIG["per_stratum"],
                "seed": CONFIG["seed"],
                "per-page": CONFIG["per_stratum"],
            },
        )
        n_drop, rank = 0, 0
        for w in data["results"]:
            wid = short_id(w["id"])
            team = len(w.get("authorships") or [])
            refs = sorted({short_id(r) for r in (w.get("referenced_works") or [])} - {wid})
            year = w.get("publication_year")
            ok = (
                team_bin(team) == label
                and year is not None
                and CONFIG["year_min"] <= year <= CONFIG["year_max"]
                and CONFIG["refs_min"] <= len(refs) <= CONFIG["refs_max"]
            )
            if not ok:  # record disagrees with the filter that returned it (data inconsistency)
                n_drop += 1
                continue
            topic = w.get("primary_topic") or {}
            source = (w.get("primary_location") or {}).get("source") or {}
            rows.append(
                {
                    "focal_id": wid,
                    "doi": w.get("doi"),
                    "title": (w.get("title") or "")[:300],
                    "source_type": source.get("type"),
                    "publication_year": int(year),
                    "team_size": team,
                    "team_size_truncated": team >= 100,  # list responses carry at most 100 authorships
                    "team_bin": label,
                    "stratum_index": s_idx,
                    "sample_rank": rank,
                    "wave": rank // CONFIG["wave_size"],
                    "cited_by_count": int(w.get("cited_by_count") or 0),
                    "n_refs": len(refs),
                    "referenced_works": refs,
                    "domain": (topic.get("domain") or {}).get("display_name"),
                    "field": (topic.get("field") or {}).get("display_name"),
                }
            )
            rank += 1
        dropped[label] = n_drop
        log.info("stratum %-5s population=%d sampled=%d dropped=%d", label, population[label], rank, n_drop)
    focal = pd.DataFrame(rows)
    focal["heavy"] = focal["cited_by_count"] > CONFIG["heavy_threshold"]
    if focal["focal_id"].duplicated().any():
        raise RuntimeError("duplicate focal ids in sample")
    return focal, population, dropped


# --------------------------------------------------------------------------- stage 2: citers
def fetch_citers_for_wave(client, focal: pd.DataFrame, wave: int, relevant: set, citers: Dict[str, tuple]):
    """Download citers of the light focal papers of one wave.

    Returns (focal ids whose citers are complete, focal ids whose batch failed the completeness check).
    """
    sub = focal[(focal["wave"] == wave) & (~focal["heavy"])].sort_values(["publication_year", "focal_id"])
    # greedy chunks: at most `batch_size` focal ids and at most ~8,000 expected citers per query
    chunks, cur, cur_cites = [], [], 0
    for row in sub.itertuples(index=False):
        if cur and (len(cur) >= CONFIG["batch_size"] or cur_cites + row.cited_by_count > 8000):
            chunks.append(cur)
            cur, cur_cites = [], 0
        cur.append((row.focal_id, row.publication_year))
        cur_cites += row.cited_by_count
    if cur:
        chunks.append(cur)
    done, failed = [], []
    for chunk in chunks:
        ids = [c[0] for c in chunk]
        ych = [c[1] for c in chunk]
        flt = f"cites:{'|'.join(ids)},{window_filter(min(ych), max(ych))}"
        works, total = client.paged(flt, CITER_SELECT)  # may raise BudgetExhausted / CacheMiss mid-batch
        batch: Dict[str, tuple] = {}
        for w in works:
            cid = short_id(w["id"])
            rel = sorted({short_id(r) for r in (w.get("referenced_works") or [])} & relevant)
            batch[cid] = (w.get("publication_year"), rel)
        if len(batch) != total:  # page-number paging lost or duplicated rows: do not trust this batch
            log.warning("batch incomplete (%d distinct of %d): falling back to count queries for %d papers",
                        len(batch), total, len(ids))
            failed.extend(ids)
            continue
        for cid, (yr, rel) in batch.items():
            if cid in citers:
                rel = sorted(set(rel) | set(citers[cid][1]))
            citers[cid] = (yr, rel)
        done.extend(ids)
    return done, failed


# --------------------------------------------------------------------------- stage 3: counts
def ref_citers_filter(row) -> str:
    return f"cites:{'|'.join(row.referenced_works)},{window_filter(row.publication_year)}"


def fetch_counts_for_wave(client, focal: pd.DataFrame, wave: int, counts: Dict[str, dict], citers_done: set) -> None:
    sub = focal[focal["wave"] == wave].sort_values(["sample_rank", "stratum_index"])  # round-robin
    for row in sub.itertuples(index=False):
        rec = {"focal_id": row.focal_id, "n_citers_api": None, "n_both_api": None}
        rec["n_ref_citers_incl_focal"] = client.count(ref_citers_filter(row))
        if row.focal_id not in citers_done:  # heavy paper, or its download batch failed the check
            rec["n_citers_api"] = client.count(f"cites:{row.focal_id},{window_filter(row.publication_year)}")
            rec["n_both_api"] = client.count(
                f"cites:{row.focal_id},cites:{'|'.join(row.referenced_works)},{window_filter(row.publication_year)}"
            )
        counts[row.focal_id] = rec


# --------------------------------------------------------------------------- stage 4: validation
def validate(client, focal: pd.DataFrame, citers: Dict[str, tuple], citers_done: set) -> List[dict]:
    """Compare API counts with local counts for a few downloaded papers (2-3 credits each)."""
    from disruption import nf_nb_from_citers

    by_focal: Dict[str, list] = {}
    for cid, (yr, rel) in citers.items():
        for r in rel:
            by_focal.setdefault(r, []).append((yr, rel))
    out = []
    cand = focal[(focal["sample_rank"] == 0) & focal["focal_id"].isin(citers_done)].head(CONFIG["n_validation"])
    for row in cand.itertuples(index=False):
        win = window_filter(row.publication_year)
        refs = "|".join(row.referenced_works)
        nf, nb = nf_nb_from_citers(
            row.focal_id, row.publication_year, row.referenced_works, by_focal.get(row.focal_id, [])
        )
        rec = {"focal_id": row.focal_id, "team_bin": row.team_bin, "local_n_citers": nf + nb, "local_n_both": nb}
        rec["api_n_citers"] = client.count(f"cites:{row.focal_id},{win}")
        rec["api_n_both"] = client.count(f"cites:{row.focal_id},cites:{refs},{win}")
        try:
            rec["focal_in_ref_citer_set"] = client.count(f"cites:{refs},{win},ids.openalex:{row.focal_id}")
        except RuntimeError as e:  # filter not supported: leave unchecked rather than guess
            rec["focal_in_ref_citer_set"] = None
            rec["note"] = str(e)[:120]
        rec["match"] = rec["local_n_citers"] == rec["api_n_citers"] and rec["local_n_both"] == rec["api_n_both"]
        out.append(rec)
    return out


# --------------------------------------------------------------------------- driver
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def collect(online: bool = False, max_waves: Optional[int] = None, reserve: int = 10) -> dict:
    """Run the collection. Offline (default) replays the cache; online extends it within the budget."""
    client = OpenAlexClient(RAW, offline=not online, reserve_credits=reserve)
    n_waves = CONFIG["per_stratum"] // CONFIG["wave_size"]
    if max_waves is not None:
        n_waves = min(n_waves, max_waves)

    focal, population, dropped = sample_focal(client)
    relevant = set(focal["focal_id"])
    for refs in focal["referenced_works"]:
        relevant.update(refs)

    citers: Dict[str, tuple] = {}
    counts: Dict[str, dict] = {}
    citers_done: set = set()
    citers_failed: set = set()
    validation: List[dict] = []
    stop_reason = "all waves complete"
    try:
        for wave in range(n_waves):
            done, failed = fetch_citers_for_wave(client, focal, wave, relevant, citers)
            citers_done.update(done)
            citers_failed.update(failed)
            if wave == 0:
                validation = validate(client, focal, citers, citers_done)
            fetch_counts_for_wave(client, focal, wave, counts, citers_done)
            log.info(
                "wave %d done: citers for %d focal papers, counts for %d (credits left: %s)",
                wave, len(citers_done), len(counts), client.remaining_credits,
            )
    except BudgetExhausted as e:
        stop_reason = f"API credit budget exhausted: {e}"
        log.warning(stop_reason)
    except CacheMiss:
        stop_reason = "offline replay reached the end of the cached data (run with --online to extend)"
        log.info(stop_reason)

    # ---- tables
    focal["citers_downloaded"] = focal["focal_id"].isin(citers_done)
    focal["has_ref_citer_count"] = focal["focal_id"].isin(counts)
    focal["download_check_failed"] = focal["focal_id"].isin(citers_failed)
    focal["stratum_population"] = focal["team_bin"].map(population)
    focal_path = DATA / "focal_papers.parquet"
    focal.to_parquet(focal_path, index=False)

    citers_df = pd.DataFrame(
        [(cid, yr, rel) for cid, (yr, rel) in citers.items()], columns=["citer_id", "publication_year", "rel_refs"]
    )
    citers_df["publication_year"] = citers_df["publication_year"].astype("Int64")
    citers_path = DATA / "citers.parquet"
    citers_df.to_parquet(citers_path, index=False)

    counts_df = pd.DataFrame(
        list(counts.values()), columns=["focal_id", "n_ref_citers_incl_focal", "n_citers_api", "n_both_api"]
    )
    for c in ["n_ref_citers_incl_focal", "n_citers_api", "n_both_api"]:
        counts_df[c] = counts_df[c].astype("Int64")
    counts_path = DATA / "ref_citer_counts.parquet"
    counts_df.to_parquet(counts_path, index=False)

    # ---- manifest
    complete = focal[focal["has_ref_citer_count"]]  # counts are fetched only when NF/NB are obtainable
    history_path = DATA / "collection_history.json"
    history = json.loads(history_path.read_text()) if history_path.exists() else []
    if client.stats["network_calls"] > 0:
        history.append(
            {
                "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "network_calls": client.stats["network_calls"],
                "credits_used": client.stats["credits_used"],
                "retries": client.stats["retries"],
                "credits_left_after": client.remaining_credits,
                "used_api_key": bool(client.api_key),
                "stop_reason": stop_reason,
            }
        )
        history_path.write_text(json.dumps(history, indent=2))
    raw_files = list(RAW.glob("*.json.gz"))
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "OpenAlex REST API, https://api.openalex.org/works",
        "mode": "online" if online else "offline replay from data/raw",
        "config": CONFIG,
        "strata": [
            {
                "team_bin": label,
                "filter": stratum_filter(expr),
                "population": population[label],
                "sampled": int((focal["team_bin"] == label).sum()),
                "dropped_inconsistent": dropped[label],
                "citers_downloaded": int(((focal["team_bin"] == label) & focal["citers_downloaded"]).sum()),
                "heavy": int(((focal["team_bin"] == label) & focal["heavy"]).sum()),
                "complete": int((complete["team_bin"] == label).sum()),
            }
            for label, expr in STRATA
        ],
        "totals": {
            "focal_sampled": int(len(focal)),
            "focal_complete": int(len(complete)),
            "focal_with_citers_downloaded": int(focal["citers_downloaded"].sum()),
            "citing_works": int(len(citers_df)),
            "ref_citer_count_queries": int(len(counts_df)),
        },
        "stop_reason": stop_reason,
        "this_run": dict(client.stats, credits_left=client.remaining_credits),
        "online_runs": history,
        "raw_cache": {"files": len(raw_files), "bytes": sum(f.stat().st_size for f in raw_files)},
        "validation_api_vs_local": validation,
        "approximations": [
            f"Focal papers restricted to {CONFIG['refs_min']}-{CONFIG['refs_max']} references so that the set of "
            "works citing >= 1 reference can be counted exactly with one OR-filter query.",
            f"Focal papers with more than {CONFIG['heavy_threshold']} lifetime citations ('heavy') are not "
            "downloaded; their NF + NB and NB come from exact server-side count queries instead.",
            "NR = (works in window citing >= 1 reference) - 1 (the focal paper itself) - NB.",
            "Citation window is at year resolution: citing year in [t, t + 10].",
            "Team size is the length of `authorships`; list responses carry at most 100 authorships, which "
            "cannot move a paper out of the 21+ bin.",
        ],
        "files": {
            p.name: {"sha256": sha256(p), "rows": n}
            for p, n in [(focal_path, len(focal)), (citers_path, len(citers_df)), (counts_path, len(counts_df))]
        },
    }
    (DATA / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def estimate_cost(focal: pd.DataFrame) -> pd.DataFrame:
    """Upper bound of list requests per wave (lifetime citations >= window citations)."""
    rows = []
    for wave, g in focal.groupby("wave"):
        light = g[~g["heavy"]]
        pages = int(light["cited_by_count"].sum() / 200) + len(light) // CONFIG["batch_size"] + 1
        rows.append(
            {"wave": wave, "focal": len(g), "heavy": int(g["heavy"].sum()), "citer_pages_max": pages,
             "count_queries": len(g) + 2 * int(g["heavy"].sum())}
        )
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--online", action="store_true", help="allow network calls (spends OpenAlex credits)")
    ap.add_argument("--max-waves", type=int, default=None, help="process at most this many waves (25 papers/stratum each)")
    ap.add_argument("--reserve", type=int, default=10, help="stop when this many credits are left")
    ap.add_argument("--sample-only", action="store_true", help="only draw the sample and print a cost estimate")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    if args.sample_only:
        client = OpenAlexClient(RAW, offline=not args.online, reserve_credits=args.reserve)
        focal, population, dropped = sample_focal(client)
        print(estimate_cost(focal).to_string(index=False))
        print(focal.groupby("team_bin")[["cited_by_count", "n_refs", "team_size"]].mean().round(1).loc[BIN_ORDER])
        print("credits left:", client.remaining_credits, client.stats)
        return 0
    m = collect(online=args.online, max_waves=args.max_waves, reserve=args.reserve)
    print(json.dumps({k: m[k] for k in ["totals", "stop_reason", "this_run"]}, indent=2))
    print(pd.DataFrame(m["strata"]).drop(columns=["filter"]).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
