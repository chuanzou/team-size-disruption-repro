"""Analyst: compute D per focal paper, aggregate by team size, draw figures, check directions.

Implements the acceptance checks of results/plan.md (written by the Planner agent).

Inputs  (written by the Collector): data/focal_papers.parquet, data/citers.parquet,
                                    data/ref_citer_counts.parquet, data/manifest.json
Outputs: data/works_sample.parquet + .csv         one row per focal paper
         results/summary_by_team_size.csv + .md   binned table with bootstrap 95% CIs
         results/sample_accounting.md             per-stratum sample accounting
         results/fig_a_disruption_vs_team_size.png
         results/fig_b_citations_vs_team_size.png
         results/fig_c_robustness.png
         results/metrics.json                     every number quoted in the report
         results/direction_check.json             hypothesis-by-hypothesis verdicts
         results/analysis_notes.md                short written interpretation

Usage: python src/analyze.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from disruption import DEFAULT_WINDOW, counts_from_api_counts, disruption_index, nf_nb_from_citers  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
BIN_ORDER = ["1", "2", "3", "4", "5", "6-10", "11-20", "21+"]
N_BOOT = 2000
SEED = 20261209
MIN_BIN_N = 30  # bins with fewer analysed papers are drawn hollow and flagged

INK = "#333333"
BLUE = "#3b6ea5"
ORANGE = "#c8782f"
GREY = "#8c8c8c"


# --------------------------------------------------------------------------- per-paper table
def weighted_midrank_percentile(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Percentile (0-100) of each x in the weighted distribution, mid-rank for ties."""
    order = np.argsort(x, kind="mergesort")
    xs, ws = x[order], w[order]
    cum = np.cumsum(ws)
    total = cum[-1]
    out = np.empty(len(xs), dtype=float)
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[i]:
            j += 1
        below = cum[i - 1] if i > 0 else 0.0
        out[i : j + 1] = 100.0 * (below + 0.5 * (cum[j] - below)) / total
        i = j + 1
    res = np.empty_like(out)
    res[order] = out
    return res


def stratum_weights(df: pd.DataFrame, mask: pd.Series) -> pd.Series:
    """w = N_h / n_h for the papers in `mask` (N_h stratum population, n_h papers of the stratum in `mask`).

    Called once with mask = "complete counts": every complete paper stands for N_h / n_complete,h papers of
    its stratum, and every analysis subset (e.g. papers with >= 1 citation in the window) keeps that weight.
    """
    sub = df[mask]
    n_h = sub.groupby("team_bin", observed=True)["focal_id"].transform("count")
    return sub["stratum_population"] / n_h


def build_works_table() -> pd.DataFrame:
    focal = pd.read_parquet(DATA / "focal_papers.parquet")
    citers = pd.read_parquet(DATA / "citers.parquet")
    counts = pd.read_parquet(DATA / "ref_citer_counts.parquet").set_index("focal_id")

    focal_ids = set(focal["focal_id"])
    by_focal: Dict[str, list] = {}
    for cid, year, rel in zip(citers["citer_id"], citers["publication_year"], citers["rel_refs"]):
        rel_set = frozenset(rel)
        yr = None if pd.isna(year) else int(year)
        for r in rel_set & focal_ids:
            by_focal.setdefault(r, []).append((yr, rel_set, cid))

    rows = []
    for p in focal.itertuples(index=False):
        nf = nb = nr = None
        source = None
        nr_clipped = False
        if p.citers_downloaded:
            nf, nb = nf_nb_from_citers(
                p.focal_id, p.publication_year, p.referenced_works, by_focal.get(p.focal_id, []), DEFAULT_WINDOW
            )
            source = "local"
        if p.focal_id in counts.index:
            c = counts.loc[p.focal_id]
            if nf is None and not pd.isna(c["n_citers_api"]):
                n_i, n_b = int(c["n_citers_api"]), int(c["n_both_api"])
                nf, nb = n_i - n_b, n_b
                source = "server"
            if nb is not None:
                try:
                    nr = counts_from_api_counts(nf + nb, nb, int(c["n_ref_citers_incl_focal"])).nr
                except ValueError:  # inconsistent counts: clip at zero and flag (reported in metrics)
                    nr = max(0, int(c["n_ref_citers_incl_focal"]) - 1 - nb)
                    nr_clipped = True
        c10 = None if nf is None else nf + nb
        rows.append(
            {
                "focal_id": p.focal_id,
                "doi": p.doi,
                "title": p.title,
                "publication_year": p.publication_year,
                "team_size": p.team_size,
                "team_size_truncated": p.team_size_truncated,
                "team_bin": p.team_bin,
                "domain": p.domain if p.domain else "Unknown",
                "field": p.field,
                "source_type": p.source_type,
                "n_refs": p.n_refs,
                "cited_by_count_lifetime": p.cited_by_count,
                "heavy": p.heavy,
                "wave": p.wave,
                "sample_rank": p.sample_rank,
                "stratum_population": p.stratum_population,
                "nf": nf, "nb": nb, "nr": nr, "c10": c10,
                "U_ref_citers_incl_focal": int(counts.loc[p.focal_id, "n_ref_citers_incl_focal"]) if p.focal_id in counts.index else None,
                "D": disruption_index(nf, nb, nr) if nr is not None else np.nan,
                "D_noNR": disruption_index(nf, nb, 0) if nf is not None else np.nan,
                "method": source,
                "nr_clipped": nr_clipped,
            }
        )
    df = pd.DataFrame(rows)
    for c in ["nf", "nb", "nr", "c10", "U_ref_citers_incl_focal"]:
        df[c] = df[c].astype("Int64")
    df["team_bin"] = pd.Categorical(df["team_bin"], categories=BIN_ORDER, ordered=True)
    df["log2_team"] = np.log2(df["team_size"].astype(float))
    df["period"] = np.where(df["publication_year"] <= 2004, "2000-2004", "2005-2010")
    df["is_journal"] = df["source_type"] == "journal"
    has_cit = df["c10"].fillna(0) >= 1
    # All analysis sets are subsets of the papers with complete counts. Those papers are a random prefix of
    # every stratum (the collector works in sample order). Papers whose citers were downloaded but whose NR
    # count was not reached are NOT used, even for c10 or D_noNR: among them the highly cited papers are
    # missing (they need count queries), so including them would bias citations downwards.
    complete = df["D"].notna()
    df["in_main"] = complete & has_cit  # D analysis: complete counts and >= 1 citation in the window
    df["in_cit"] = complete  # citation analysis (includes papers with zero citations in the window)
    df["in_noNR"] = complete & has_cit
    # population weights and weighted percentiles
    df["w"] = np.nan
    df.loc[complete, "w"] = stratum_weights(df, complete)
    for name, mask in [("w_main", df["in_main"]), ("w_cit", df["in_cit"]), ("w_noNR", df["in_noNR"])]:
        df[name] = df["w"].where(mask)
    m = df[df["in_main"]]
    df.loc[m.index, "DP"] = weighted_midrank_percentile(m["D"].to_numpy(), m["w_main"].to_numpy())
    df.loc[m.index, "c10_pct_main"] = weighted_midrank_percentile(m["c10"].astype(float).to_numpy(), m["w_main"].to_numpy())
    c = df[df["in_cit"]]
    df.loc[c.index, "c10_pct"] = weighted_midrank_percentile(c["c10"].astype(float).to_numpy(), c["w_cit"].to_numpy())
    n = df[df["in_noNR"]]
    df.loc[n.index, "DP_noNR"] = weighted_midrank_percentile(n["D_noNR"].to_numpy(), n["w_noNR"].to_numpy())
    df["log1p_c10"] = np.log1p(df["c10"].astype(float))
    df["log1p_lifetime"] = np.log1p(df["cited_by_count_lifetime"].astype(float))
    return df


# --------------------------------------------------------------------------- statistics
def boot_mean_ci(x, rng, n_boot: int = N_BOOT):
    x = np.asarray(x, dtype=float)
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    if len(x) == 1:
        return float(x[0]), np.nan, np.nan
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    means = x[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(x.mean()), float(lo), float(hi)


def _wls(y, X, w):
    sw = np.sqrt(w)
    beta, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)
    return beta


def boot_slope(sub: pd.DataFrame, y_col: str, w_col: str, rng, controls=(), n_boot: int = N_BOOT) -> dict:
    """Population-weighted slope of y on log2(team size); bootstrap resampling papers within strata."""
    sub = sub[sub[y_col].notna() & sub[w_col].notna()]
    n = len(sub)
    if n < 20 or sub["log2_team"].nunique() < 3:
        return {"n": int(n), "slope": np.nan, "lo": np.nan, "hi": np.nan}
    y = sub[y_col].to_numpy(dtype=float)
    w = sub[w_col].to_numpy(dtype=float)
    cols = [np.ones(n), sub["log2_team"].to_numpy()]
    if controls is True:
        controls = ("n_refs", "year", "domain")
    if "n_refs" in controls:
        cols.append(sub["n_refs"].to_numpy(dtype=float) - sub["n_refs"].mean())
    if "year" in controls:
        cols.append(sub["publication_year"].to_numpy(dtype=float) - 2005.0)
    if "domain" in controls:
        dom = pd.get_dummies(sub["domain"], drop_first=True, dtype=float)
        cols.extend(dom[c].to_numpy() for c in dom.columns)
    if "c10" in controls:
        cols.append(sub["log1p_c10"].to_numpy(dtype=float) - sub["log1p_c10"].mean())
    X = np.column_stack(cols)
    slope = float(_wls(y, X, w)[1])
    strata = [np.flatnonzero(sub["team_bin"].to_numpy() == b) for b in BIN_ORDER]
    strata = [s for s in strata if len(s)]
    reps = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.concatenate([s[rng.integers(0, len(s), len(s))] for s in strata])
        try:
            reps[b] = _wls(y[idx], X[idx], w[idx])[1]
        except np.linalg.LinAlgError:
            reps[b] = np.nan
    lo, hi = np.nanpercentile(reps, [2.5, 97.5])
    return {"n": int(n), "slope": slope, "lo": float(lo), "hi": float(hi)}


def boot_spearman(x, y, rng, n_boot: int = 1000) -> dict:
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    if n < 10:
        return {"n": int(n), "rho": np.nan, "lo": np.nan, "hi": np.nan, "p": np.nan}
    rho, p = stats.spearmanr(x, y)
    reps = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, n, n)
        rx, ry = stats.rankdata(x[idx]), stats.rankdata(y[idx])
        reps[b] = np.corrcoef(rx, ry)[0, 1] if rx.std() > 0 and ry.std() > 0 else np.nan
    lo, hi = np.nanpercentile(reps, [2.5, 97.5])
    return {"n": int(n), "rho": float(rho), "lo": float(lo), "hi": float(hi), "p": float(p)}


def boot_diff_means(a, b, rng, n_boot: int = N_BOOT) -> dict:
    """mean(b) - mean(a) with a bootstrap CI."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if len(a) < 2 or len(b) < 2:
        return {"n": int(len(a) + len(b)), "slope": np.nan, "lo": np.nan, "hi": np.nan}
    reps = b[rng.integers(0, len(b), (n_boot, len(b)))].mean(axis=1) - a[rng.integers(0, len(a), (n_boot, len(a)))].mean(axis=1)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return {"n": int(len(a) + len(b)), "slope": float(b.mean() - a.mean()), "lo": float(lo), "hi": float(hi)}


def boot_diff_weighted(a: pd.DataFrame, b: pd.DataFrame, col: str, w_col: str, rng, n_boot: int = N_BOOT) -> dict:
    """Population-weighted mean of `col` in group b minus group a; papers resampled within team-size strata."""
    def prep(g):
        g = g[g[col].notna() & g[w_col].notna()]
        y, w, bins = g[col].to_numpy(dtype=float), g[w_col].to_numpy(dtype=float), g["team_bin"].to_numpy()
        return y, w, [np.flatnonzero(bins == k) for k in BIN_ORDER if (bins == k).any()]
    (ya, wa, sa), (yb, wb, sb) = prep(a), prep(b)
    if len(ya) < 2 or len(yb) < 2:
        return {"n": int(len(ya) + len(yb)), "slope": np.nan, "lo": np.nan, "hi": np.nan}
    wmean = lambda y, w, idx: float(np.sum(y[idx] * w[idx]) / np.sum(w[idx]))  # noqa: E731
    draw = lambda strata: np.concatenate([s_[rng.integers(0, len(s_), len(s_))] for s_ in strata])  # noqa: E731
    reps = np.array([wmean(yb, wb, draw(sb)) - wmean(ya, wa, draw(sa)) for _ in range(n_boot)])
    lo, hi = np.percentile(reps, [2.5, 97.5])
    full = lambda y: np.arange(len(y))  # noqa: E731
    return {"n": int(len(ya) + len(yb)), "slope": wmean(yb, wb, full(yb)) - wmean(ya, wa, full(ya)), "lo": float(lo), "hi": float(hi)}


def verdict(value: float, lo: float, hi: float, expected_sign: int) -> str:
    """Verdict rule fixed in results/plan.md (section 'Acceptance checks')."""
    if value is None or np.isnan(value) or np.isnan(lo) or np.isnan(hi):
        return "not testable"
    right_sign = value * expected_sign > 0
    excludes_zero = (lo > 0 and hi > 0) or (lo < 0 and hi < 0)
    if right_sign and excludes_zero:
        return "match"
    if right_sign:
        return "match, not resolved"
    if excludes_zero:
        return "mismatch"
    return "inconclusive"


def summary_by_bin(df: pd.DataFrame, rng) -> pd.DataFrame:
    rows = []
    for b in BIN_ORDER:
        m = df[(df["team_bin"] == b) & df["in_main"]]
        c = df[(df["team_bin"] == b) & df["in_cit"]]
        dp = boot_mean_ci(m["DP"], rng)
        d = boot_mean_ci(m["D"], rng)
        cm = boot_mean_ci(c["c10"].astype(float), rng)
        rows.append(
            {
                "team_size": b,
                "n_D": len(m),
                "mean_DP": dp[0], "DP_ci_lo": dp[1], "DP_ci_hi": dp[2],
                "mean_D": d[0], "D_ci_lo": d[1], "D_ci_hi": d[2],
                "median_D": float(m["D"].median()) if len(m) else np.nan,
                "share_D_positive": float((m["D"] > 0).mean()) if len(m) else np.nan,
                "top10_D_ratio": float((m["DP"] >= 90).mean() / 0.10) if len(m) else np.nan,
                "n_cit": len(c),
                "median_c10": float(c["c10"].median()) if len(c) else np.nan,
                "mean_c10": cm[0], "c10_ci_lo": cm[1], "c10_ci_hi": cm[2],
                "top10_c10_ratio": float((c["c10_pct"] >= 90).mean() / 0.10) if len(c) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def run_checks(df: pd.DataFrame, rng) -> List[dict]:
    """One row per test. `kind` = primary / secondary / subgroup / sensitivity."""
    m = df[df["in_main"]]
    cit = df[df["in_cit"]]
    nor = df[df["in_noNR"]]
    rows: List[dict] = []

    def add(hid, label, stat, expected, kind, outcome, panel=None, unit="per doubling of team size"):
        value = stat.get("slope", stat.get("rho"))
        rows.append(
            {
                "id": hid, "label": label, "outcome": outcome, "kind": kind, "panel": panel, "unit": unit,
                "expected_sign": expected, "n": stat["n"], "value": value, "lo": stat["lo"], "hi": stat["hi"],
                "verdict": verdict(value, stat["lo"], stat["hi"], expected),
            }
        )

    # H1 / H2: headline trends
    add("H1", "All papers", boot_slope(m, "DP", "w_main", rng), -1, "primary", "disruption percentile DP", "D")
    add("H1", "All papers, raw D", boot_slope(m, "D", "w_main", rng), -1, "secondary", "raw D")
    s = boot_spearman(m["team_size"], m["D"], rng)
    add("H1", "Spearman rho(team size, D), unweighted stratified sample", s, -1, "secondary", "raw D", unit="rank correlation")
    add("H1", "Bin 6-10 minus bin 1, mean DP",
        boot_diff_means(m[m["team_bin"] == "1"]["DP"], m[m["team_bin"] == "6-10"]["DP"], rng), -1, "secondary",
        "disruption percentile DP", unit="percentile points")
    add("H1c", "With controls (references, year, domain)", boot_slope(m, "DP", "w_main", rng, controls=True), -1,
        "primary", "disruption percentile DP", "D")
    add("H1d", "With control for 10-year citations", boot_slope(m, "DP", "w_main", rng, controls=("c10",)), -1,
        "primary", "disruption percentile DP", "D")
    add("H1e", "With all controls (references, year, domain, citations)",
        boot_slope(m, "DP", "w_main", rng, controls=("n_refs", "year", "domain", "c10")), -1,
        "secondary", "disruption percentile DP", "D")
    add("H2", "All papers", boot_slope(cit, "log1p_c10", "w_cit", rng), +1, "primary", "log(1 + c10)", "C")
    add("H2", "All papers, lifetime citations", boot_slope(cit, "log1p_lifetime", "w_cit", rng), +1, "secondary", "log(1 + lifetime citations)")
    s = boot_spearman(cit["team_size"], cit["c10"].astype(float), rng)
    add("H2", "Spearman rho(team size, c10), unweighted stratified sample", s, +1, "secondary", "c10", unit="rank correlation")
    add("H2", "With controls (references, year, domain)", boot_slope(cit, "log1p_c10", "w_cit", rng, controls=True), +1,
        "secondary", "log(1 + c10)", "C")
    # H3: extremes
    mt = m.assign(top=(m["DP"] >= 90).astype(float))
    ct = cit.assign(top=(cit["c10_pct"] >= 90).astype(float))
    add("H3", "Share in top 10% of D: teams of 6+ minus solo authors",
        boot_diff_weighted(mt[mt["team_size"] == 1], mt[mt["team_size"] >= 6], "top", "w_main", rng), -1,
        "primary", "top-10% D share", unit="share difference, population-weighted")
    add("H3", "Share in top 10% of c10: teams of 6+ minus solo authors",
        boot_diff_weighted(ct[ct["team_size"] == 1], ct[ct["team_size"] >= 6], "top", "w_cit", rng), +1,
        "primary", "top-10% c10 share", unit="share difference, population-weighted")
    # H4: citation terciles (weighted terciles of c10 inside the D-analysis set)
    for name, lo_, hi_ in [("bottom", 0, 100 / 3), ("middle", 100 / 3, 200 / 3), ("top", 200 / 3, 100.01)]:
        sub = m[(m["c10_pct_main"] >= lo_) & (m["c10_pct_main"] < hi_)]
        add("H4", f"Citation tercile: {name}", boot_slope(sub, "DP", "w_main", rng), -1, "subgroup", "disruption percentile DP", "D")
    # H5: domains
    for dom in ["Physical Sciences", "Life Sciences", "Health Sciences", "Social Sciences"]:
        add("H5", dom, boot_slope(m[m["domain"] == dom], "DP", "w_main", rng), -1, "subgroup", "disruption percentile DP", "D")
        add("H2", dom, boot_slope(cit[cit["domain"] == dom], "log1p_c10", "w_cit", rng), +1, "subgroup", "log(1 + c10)", "C")
    # H6: periods
    for per in ["2000-2004", "2005-2010"]:
        add("H6", f"Published {per}", boot_slope(m[m["period"] == per], "DP", "w_main", rng), -1, "subgroup", "disruption percentile DP", "D")
        add("H2", f"Published {per}", boot_slope(cit[cit["period"] == per], "log1p_c10", "w_cit", rng), +1, "subgroup", "log(1 + c10)", "C")
    # H7: variant without NR
    add("H7", "D without NR term (percentile)", boot_slope(nor, "DP_noNR", "w_noNR", rng), -1, "primary", "percentile of D_noNR", "D")
    # sensitivity
    add("S1", "Journal sources only", boot_slope(m[m["is_journal"]], "DP", "w_main", rng), -1, "sensitivity", "disruption percentile DP", "D")
    add("S1", "Journal sources only", boot_slope(cit[cit["is_journal"]], "log1p_c10", "w_cit", rng), +1, "sensitivity", "log(1 + c10)", "C")
    add("S2", "Locally computed NF/NB only", boot_slope(m[m["method"] == "local"], "DP", "w_main", rng), -1, "sensitivity", "disruption percentile DP", "D")
    add("S2", "Locally computed NF/NB only", boot_slope(cit[cit["method"] == "local"], "log1p_c10", "w_cit", rng), +1, "sensitivity", "log(1 + c10)", "C")
    add("S3", "At least 5 citations in window", boot_slope(m[m["c10"] >= 5], "DP", "w_main", rng), -1, "sensitivity", "disruption percentile DP", "D")
    add("S4", "Teams of 1-10 only", boot_slope(m[m["team_size"] <= 10], "DP", "w_main", rng), -1, "sensitivity", "disruption percentile DP", "D")
    add("S4", "Teams of 1-10 only", boot_slope(cit[cit["team_size"] <= 10], "log1p_c10", "w_cit", rng), +1, "sensitivity", "log(1 + c10)", "C")
    return rows


def integrity_checks(df: pd.DataFrame, manifest: dict) -> dict:
    done = df[df["D"].notna()]
    val = manifest.get("validation_api_vs_local", [])
    self_in = [v.get("focal_in_ref_citer_set") for v in val if v.get("focal_in_ref_citer_set") is not None]
    out = {
        "nr_non_negative": bool((done["nr"] >= 0).all()),
        "n_nr_clipped": int(df["nr_clipped"].sum()),
        "nf_plus_nb_equals_c10": bool(((done["nf"] + done["nb"]) == done["c10"]).all()),
        "d_within_bounds": bool(((done["D"] >= -1) & (done["D"] <= 1)).all()),
        "team_size_consistent_with_stratum": bool(
            (df["team_size"].map(lambda n: str(n) if n <= 5 else "6-10" if n <= 10 else "11-20" if n <= 20 else "21+")
             == df["team_bin"].astype(str)).all()
        ),
        "no_duplicate_focal_ids": bool(not df["focal_id"].duplicated().any()),
        "validation_papers": len(val),
        "validation_matches": sum(1 for v in val if v.get("match")),
        "validation_focal_in_union_checked": len(self_in),
        "validation_focal_in_union_ok": sum(1 for x in self_in if x == 1),
    }
    out["all_ok"] = bool(
        out["nr_non_negative"] and out["nf_plus_nb_equals_c10"] and out["d_within_bounds"]
        and out["team_size_consistent_with_stratum"] and out["no_duplicate_focal_ids"]
        and out["validation_matches"] == out["validation_papers"]
    )
    return out


# --------------------------------------------------------------------------- figures
def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GREY)
    ax.tick_params(colors=INK, labelsize=9)
    ax.xaxis.label.set_color(INK)
    ax.yaxis.label.set_color(INK)
    ax.title.set_color(INK)


def _bin_axis(ax, summ, n_col):
    x = np.arange(len(BIN_ORDER))
    ax.set_xticks(x)
    ax.set_xticklabels([f"{b}\nn={n}" for b, n in zip(summ["team_size"], summ[n_col])])
    ax.set_xlabel("Team size (number of authors)", fontsize=10)
    return x


def _points(ax, x, y, lo, hi, n, color, label=None):
    err = np.vstack([y - lo, hi - y])
    ax.plot(x, y, color=color, lw=1.6, zorder=2)
    ax.errorbar(x, y, yerr=err, fmt="none", ecolor=color, capsize=3, lw=1.2, zorder=3)
    solid = np.asarray(n) >= MIN_BIN_N
    ax.plot(x[solid], y[solid], "o", color=color, ms=5.5, zorder=4, label=label)
    if (~solid).any():
        ax.plot(x[~solid], y[~solid], "o", mfc="white", mec=color, ms=5.5, zorder=4, label=f"n < {MIN_BIN_N}")


def fig_a(summ, checks, dp_at_zero, path: Path):
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.1))
    h1 = next(c for c in checks if c["id"] == "H1" and c["kind"] == "primary")
    h1d = next(c for c in checks if c["label"] == "All papers, raw D")
    ax = axes[0]
    x = _bin_axis(ax, summ, "n_D")
    _points(ax, x, summ["mean_DP"].to_numpy(), summ["DP_ci_lo"].to_numpy(), summ["DP_ci_hi"].to_numpy(), summ["n_D"], BLUE)
    ax.axhline(dp_at_zero, color=GREY, lw=0.8, ls=(0, (4, 3)), zorder=1)
    ax.text(x[0] - 0.3, dp_at_zero, "percentile at which D = 0", fontsize=8, color=GREY, va="bottom", ha="left")
    ax.set_ylim(top=max(dp_at_zero + 6, ax.get_ylim()[1]))
    ax.set_ylabel("Mean disruption percentile (population-weighted)", fontsize=9.5)
    ax.set_title("a  Disruption percentile", loc="left", fontsize=11, fontweight="bold")
    ax.text(0.03, 0.04, f"slope {h1['value']:+.2f} pts per doubling\n95% CI [{h1['lo']:+.2f}, {h1['hi']:+.2f}]",
            transform=ax.transAxes, ha="left", va="bottom", fontsize=9, color=INK)
    _style(ax)
    ax = axes[1]
    x = _bin_axis(ax, summ, "n_D")
    _points(ax, x, summ["mean_D"].to_numpy(), summ["D_ci_lo"].to_numpy(), summ["D_ci_hi"].to_numpy(), summ["n_D"], BLUE, "Mean (95% CI)")
    ax.plot(x, summ["median_D"], "s", mfc="white", mec=BLUE, ms=5, zorder=4, label="Median")
    ax.axhline(0, color=GREY, lw=0.8, ls=(0, (4, 3)), zorder=1)
    ax.set_ylabel("Disruption index D", fontsize=9.5)
    ax.set_title("b  Raw disruption index", loc="left", fontsize=11, fontweight="bold")
    ax.text(0.98, 0.97, f"slope {h1d['value']:+.4f} per doubling\n95% CI [{h1d['lo']:+.4f}, {h1d['hi']:+.4f}]",
            transform=ax.transAxes, ha="right", va="top", fontsize=9, color=INK)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    _style(ax)
    fig.text(0.01, 0.006, "Points: bin means; bars: bootstrap 95% CI. OpenAlex articles 2000-2010, stratified random sample, 10-year citation window.",
             fontsize=8, color=GREY)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def fig_b(summ, checks, path: Path):
    fig, ax = plt.subplots(figsize=(5.8, 4.1))
    h2 = next(c for c in checks if c["id"] == "H2" and c["kind"] == "primary")
    x = _bin_axis(ax, summ, "n_cit")
    _points(ax, x, summ["mean_c10"].to_numpy(), summ["c10_ci_lo"].to_numpy(), summ["c10_ci_hi"].to_numpy(), summ["n_cit"], ORANGE, "Mean (95% CI)")
    ax.plot(x, summ["median_c10"], "s", mfc="white", mec=ORANGE, ms=5, zorder=4, label="Median")
    ax.set_yscale("log")
    ymax = float(np.nanmax(summ["c10_ci_hi"]))
    ticks = [t for t in (5, 10, 20, 50, 100, 200, 500, 1000) if t <= ymax * 1.6]
    ax.set_yticks(ticks)
    ax.set_yticklabels([str(t) for t in ticks])
    ax.minorticks_off()
    ax.set_ylabel("Citations within 10 years, c10 (log scale)", fontsize=9.5)
    ax.set_title("Citations received", loc="left", fontsize=11, fontweight="bold")
    ax.text(0.03, 0.97, f"slope of log(1 + c10): {h2['value']:+.3f} per doubling\n95% CI [{h2['lo']:+.3f}, {h2['hi']:+.3f}]",
            transform=ax.transAxes, ha="left", va="top", fontsize=9, color=INK)
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def fig_c(checks, path: Path):
    d_rows = [c for c in checks if c["panel"] == "D"]
    c_rows = [c for c in checks if c["panel"] == "C"]
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 5.0))
    for ax, rows, color, title, xlabel in [
        (axes[0], d_rows, BLUE, "a  Disruption percentile", "Percentile points per doubling"),
        (axes[1], c_rows, ORANGE, "b  10-year citations", "Change in log(1 + c10) per doubling"),
    ]:
        ypos = np.arange(len(rows))[::-1]
        for y, r in zip(ypos, rows):
            if r["value"] is None or np.isnan(r["value"]):
                ax.text(0, y, "too few papers", fontsize=7.5, color=GREY, va="center", ha="center")
                continue
            ax.plot([r["lo"], r["hi"]], [y, y], color=color, lw=1.4)
            resolved = r["verdict"] in ("match", "mismatch")
            ax.plot(r["value"], y, "o", color=color, mfc=color if resolved else "white", ms=5.5)
            ax.text(1.01, y, f"n={r['n']}", transform=ax.get_yaxis_transform(), fontsize=7.5, color=GREY, va="center")
        ax.axvline(0, color=GREY, lw=0.8, ls=(0, (4, 3)))
        ax.set_yticks(ypos)
        ax.set_yticklabels([f"{r['id']}  {r['label']}" for r in rows], fontsize=8.5)
        ax.set_xlabel(xlabel, fontsize=9)
        ax.set_title(title, loc="left", fontsize=11, fontweight="bold")
        ax.set_ylim(-0.7, len(rows) - 0.3)
        _style(ax)
    fig.text(0.01, 0.006, "Population-weighted regression slopes with bootstrap 95% CIs. Filled marker: CI excludes zero. Expected sign: negative in a, positive in b.",
             fontsize=8, color=GREY)
    fig.tight_layout(rect=(0, 0.03, 1, 1), w_pad=3)
    fig.savefig(path, dpi=200)
    plt.close(fig)


# --------------------------------------------------------------------------- reporting
def f2(x, nd=2, signed=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/a"
    return f"{x:+.{nd}f}" if signed else f"{x:.{nd}f}"


def summary_markdown(summ: pd.DataFrame) -> str:
    lines = [
        "| Team size | n | Mean DP [95% CI] | Mean D [95% CI] | Median D | D > 0 | Top-10% D ratio | n (cit.) | Median c10 | Mean c10 [95% CI] | Top-10% c10 ratio |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in summ.itertuples(index=False):
        lines.append(
            f"| {r.team_size} | {r.n_D} | {f2(r.mean_DP, 1)} [{f2(r.DP_ci_lo, 1)}, {f2(r.DP_ci_hi, 1)}] | "
            f"{f2(r.mean_D, 4)} [{f2(r.D_ci_lo, 4)}, {f2(r.D_ci_hi, 4)}] | {f2(r.median_D, 4)} | "
            f"{f2(100 * r.share_D_positive, 0)}% | {f2(r.top10_D_ratio, 2)} | {r.n_cit} | {f2(r.median_c10, 0)} | "
            f"{f2(r.mean_c10, 1)} [{f2(r.c10_ci_lo, 1)}, {f2(r.c10_ci_hi, 1)}] | {f2(r.top10_c10_ratio, 2)} |"
        )
    return "\n".join(lines)


def accounting_markdown(df: pd.DataFrame) -> str:
    lines = [
        "| Team size | N_h | Sampled | Complete | Analysed | Uncited | Weight | Server route | Mean refs | Journal |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for b in BIN_ORDER:
        g = df[df["team_bin"] == b]
        comp = g[g["D"].notna()]
        main = g[g["in_main"]]
        w = g["stratum_population"].iloc[0] / max(len(comp), 1)
        lines.append(
            f"| {b} | {int(g['stratum_population'].iloc[0]):,} | {len(g)} | {len(comp)} | {len(main)} | {len(comp) - len(main)} | "
            f"{w:,.0f} | {int((main['method'] == 'server').sum())} | {f2(main['n_refs'].mean(), 1)} | {f2(100 * main['is_journal'].mean(), 0)}% |"
        )
    return "\n".join(lines)


def run() -> dict:
    RESULTS.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    manifest = json.loads((DATA / "manifest.json").read_text())
    df = build_works_table()

    out = df.copy()
    out["team_bin"] = out["team_bin"].astype(str)
    out.to_parquet(DATA / "works_sample.parquet", index=False)
    out.to_csv(DATA / "works_sample.csv", index=False)

    summ = summary_by_bin(df, rng)
    summ.to_csv(RESULTS / "summary_by_team_size.csv", index=False)
    table_md = summary_markdown(summ)
    (RESULTS / "summary_by_team_size.md").write_text(table_md + "\n")
    acc_md = accounting_markdown(df)
    (RESULTS / "sample_accounting.md").write_text(acc_md + "\n")

    checks = run_checks(df, rng)
    integrity = integrity_checks(df, manifest)
    m = df[df["in_main"]]
    wm = m["w_main"] / m["w_main"].sum()
    dp_at_zero = float(100 * ((wm * (m["D"] < 0)).sum() + 0.5 * (wm * (m["D"] == 0)).sum()))

    def primary(hid):
        return [c for c in checks if c["id"] == hid and c["kind"] == "primary"]

    h1, h2 = primary("H1")[0], primary("H2")[0]
    core = [h1["verdict"], h2["verdict"]]
    if core == ["match", "match"]:
        overall = "match"
    elif "mismatch" in core:
        overall = "mismatch"
    elif all(v in ("match", "match, not resolved") for v in core):
        overall = "direction matches, not fully resolved"
    else:
        overall = "inconclusive"
    direction = {"overall": overall, "verdict_rule": "results/plan.md, section Acceptance checks", "checks": checks}
    (RESULTS / "direction_check.json").write_text(json.dumps(direction, indent=2, default=lambda o: None))

    fig_a(summ, checks, dp_at_zero, RESULTS / "fig_a_disruption_vs_team_size.png")
    fig_b(summ, checks, RESULTS / "fig_b_citations_vs_team_size.png")
    fig_c(checks, RESULTS / "fig_c_robustness.png")

    cit = df[df["in_cit"]]
    metrics = {
        "window_years": DEFAULT_WINDOW,
        "n_focal_sampled": int(len(df)),
        "n_focal_complete": int(df["D"].notna().sum()),
        "n_main": int(df["in_main"].sum()),
        "n_cit": int(df["in_cit"].sum()),
        "n_noNR": int(df["in_noNR"].sum()),
        "n_complete_zero_citations_in_window": int((df["D"].notna() & (df["c10"] == 0)).sum()),
        "n_server_route_in_main": int((m["method"] == "server").sum()),
        "n_citing_works": int(manifest["totals"]["citing_works"]),
        "min_bin_n": int(summ["n_D"].min()),
        "max_bin_n": int(summ["n_D"].max()),
        "dp_at_D_zero": dp_at_zero,
        "sample_D_mean": float(m["D"].mean()),
        "sample_D_median": float(m["D"].median()),
        "popweighted_D_mean": float((m["D"] * wm).sum()),
        "popweighted_share_D_positive": float(((m["D"] > 0) * wm).sum()),
        "share_journal_main": float(m["is_journal"].mean()),
        "n_team_size_truncated_main": int(m["team_size_truncated"].sum()),
        "weight_share_teams_1_to_10": float(wm[m["team_size"] <= 10].sum()),
        "kish_effective_n": float(m["w_main"].sum() ** 2 / (m["w_main"] ** 2).sum()),
        "n_checks": len(checks),
        "by_bin": json.loads(summ.to_json(orient="records")),
        "checks": checks,
        "direction": {"overall": overall},
        "integrity": integrity,
        "validation_api_vs_local": manifest.get("validation_api_vs_local", []),
        "strata": manifest["strata"],
        "stop_reason": (manifest.get("online_runs") or [{}])[-1].get("stop_reason", manifest["stop_reason"]),
        "online_runs": manifest.get("online_runs", []),
        "collector_config": manifest["config"],
        "bootstrap_resamples": N_BOOT,
        "seed": SEED,
    }
    (RESULTS / "metrics.json").write_text(json.dumps(metrics, indent=2, default=lambda o: None))

    # ---- written notes (deterministic text; every sentence is backed by metrics.json)
    first, last = summ.iloc[0], summ.iloc[-1]
    notes = [
        "# Analyst notes",
        "",
        "Generated by `src/analyze.py`; every number below is also in `results/metrics.json`.",
        "",
        f"**Sample.** {metrics['n_focal_sampled']} focal papers drawn (200 per team-size stratum); "
        f"{metrics['n_focal_complete']} have complete NF/NB/NR counts; {metrics['n_main']} of these have at least one citation "
        f"in the {DEFAULT_WINDOW}-year window and enter the D analysis ({metrics['min_bin_n']}-{metrics['max_bin_n']} per bin); "
        f"all {metrics['n_cit']} complete papers, including those with no citation in the window, enter the citation analysis.",
        "",
        "## Direction checks (verdict rule from results/plan.md)",
        "",
        "| Hyp. | Test | Outcome | Expected | Estimate [95% CI] | n | Verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in checks:
        nd = 4 if c["outcome"] == "raw D" and c["unit"] != "rank correlation" else 3
        notes.append(
            f"| {c['id']} | {c['label']} | {c['outcome']} | {'negative' if c['expected_sign'] < 0 else 'positive'} | "
            f"{f2(c['value'], nd, True)} [{f2(c['lo'], nd, True)}, {f2(c['hi'], nd, True)}] | {c['n']} | {c['verdict']} |"
        )
    n_by = lambda hid, v: sum(1 for c in checks if c["id"] == hid and c["kind"] in ("subgroup", "primary") and c["verdict"] == v)  # noqa: E731
    h4 = [c for c in checks if c["id"] == "H4"]
    steepest_top = bool(h4 and not any(np.isnan(c["value"]) for c in h4) and h4[-1]["value"] == min(c["value"] for c in h4))
    monot_dp = bool(np.all(np.diff(summ["mean_DP"].to_numpy()) < 0))
    monot_c = bool(np.all(np.diff(summ["median_c10"].to_numpy()) >= 0))
    notes += [
        "",
        f"**Overall verdict on the two headline trends (H1, H2): {overall}.**",
        "",
        "## Size of the effects in this sample",
        "",
        f"- Mean disruption percentile: {f2(first.mean_DP, 1)} for solo authors, {f2(last.mean_DP, 1)} for teams of 21+ "
        f"(DP at which D = 0: {f2(dp_at_zero, 1)}).",
        f"- Mean raw D: {f2(first.mean_D, 4)} (solo) vs {f2(last.mean_D, 4)} (21+). Raw D values are tiny because NR is large in OpenAlex.",
        f"- Share of papers with D > 0: {f2(100 * first.share_D_positive, 0)}% (solo) vs {f2(100 * last.share_D_positive, 0)}% (21+).",
        f"- Median 10-year citations: {f2(first.median_c10, 0)} (solo) vs {f2(last.median_c10, 0)} (21+); "
        f"mean {f2(first.mean_c10, 1)} vs {f2(last.mean_c10, 1)}.",
        "",
        "## Mismatches, unresolved checks and caveats",
        "",
    ]
    bad = [c for c in checks if c["verdict"] in ("mismatch", "inconclusive")]
    unresolved = [c for c in checks if c["verdict"] == "match, not resolved"]
    if bad:
        for c in bad:
            notes.append(f"- **{c['verdict']}**: {c['id']} {c['label']} ({c['outcome']}): {f2(c['value'], 3, True)} "
                         f"[{f2(c['lo'], 3, True)}, {f2(c['hi'], 3, True)}], n = {c['n']}.")
    else:
        notes.append("- No check has the opposite sign to the paper.")
    if unresolved:
        notes.append(f"- {len(unresolved)} checks have the expected sign but a CI that includes zero (not resolved at this sample size): "
                     + "; ".join(f"{c['id']} {c['label']}" for c in unresolved) + ".")
    notes.append(f"- Bin means of DP are {'strictly' if monot_dp else 'not strictly'} decreasing across the 8 bins; "
                 f"bin medians of c10 are {'non-decreasing' if monot_c else 'not monotone'}.")
    notes.append(f"- H4: the top citation tercile {'has' if steepest_top else 'does not have'} the most negative slope.")
    notes.append(f"- H5: {n_by('H5', 'match')} of 4 domains resolve a negative slope; H6: {n_by('H6', 'match')} of 2 periods.")
    notes.append(f"- Integrity: NR >= 0 for all papers: {integrity['nr_non_negative']} ({integrity['n_nr_clipped']} clipped); "
                 f"NF + NB = c10: {integrity['nf_plus_nb_equals_c10']}; D within [-1, 1]: {integrity['d_within_bounds']}; "
                 f"local vs server-side counts agree on {integrity['validation_matches']} of {integrity['validation_papers']} validation papers; "
                 f"focal paper found inside its own reference-citer set in {integrity['validation_focal_in_union_ok']} of "
                 f"{integrity['validation_focal_in_union_checked']} checked cases.")
    h1d = next(c for c in checks if c["id"] == "H1d")
    notes.append(f"- Part of the DP trend runs through citation volume (most papers have D < 0, and for those more citations "
                 f"push D further down). Holding log(1 + c10) fixed, the slope is {f2(h1d['value'], 2, True)} "
                 f"[{f2(h1d['lo'], 2, True)}, {f2(h1d['hi'], 2, True)}] ({h1d['verdict']}) against {f2(h1['value'], 2, True)} without it.")
    notes.append(f"- The population-weighted slopes mostly describe teams of 1-10: these carry "
                 f"{f2(100 * metrics['weight_share_teams_1_to_10'], 1)}% of the weight (Kish effective n = {f2(metrics['kish_effective_n'], 0)}). "
                 "The per-bin means are the evidence for the 11-20 and 21+ bins.")
    notes.append(f"- {metrics['n_team_size_truncated_main']} analysed papers have exactly 100 listed authors (the API truncates author lists "
                 "in list responses); they are all in the 21+ bin, and log2(team size) is understated for them.")
    notes.append(f"- {len(checks)} checks are judged at the 95% level without a multiplicity adjustment; verdicts whose interval "
                 "ends close to zero are fragile.")
    notes.append("- An independent review of the code and data is in results/analyst_review.md.")
    notes.append("- Deviation from the plan: plan figures 3-7 (extremes, terciles, domains, periods, D without NR) are condensed into "
                 "one forest plot (fig_c) plus table columns, because a per-bin curve for each subgroup would rest on very few papers.")
    notes.append(f"- Collection status: {metrics['stop_reason']}.")
    (RESULTS / "analysis_notes.md").write_text("\n".join(notes) + "\n")

    print(table_md)
    print()
    for c in checks:
        print(f"{c['id']:4s} {c['label'][:52]:52s} {f2(c['value'], 4, True):>9s} [{f2(c['lo'], 4, True)}, {f2(c['hi'], 4, True)}] n={c['n']:4d} {c['verdict']}")
    print("overall:", overall, "| integrity ok:", integrity["all_ok"])
    return metrics


if __name__ == "__main__":
    run()
