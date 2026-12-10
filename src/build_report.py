"""Writer tool: render report/report_template.md with numbers from results/metrics.json, then build the PDF.

The template (written by the Writer agent) contains {{placeholders}}. Every placeholder must exist in the
dictionary built by `placeholders()` below, otherwise the build fails. This guarantees that no number in the
report was typed by hand and that the text is regenerated whenever the data change.

Usage:
    python src/build_report.py                      # report/report.md + report/report.pdf
    python src/build_report.py --list-placeholders  # write results/placeholders.md (input for the Writer agent)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
REPORT = ROOT / "report"

VERDICT_PHRASE = {
    "match": "matches the direction reported in the paper (the 95% confidence interval excludes zero)",
    "match, not resolved": "has the sign reported in the paper, but the 95% confidence interval includes zero, so it is not resolved at this sample size",
    "mismatch": "has the opposite sign to the paper, with a 95% confidence interval that excludes zero",
    "inconclusive": "has the opposite sign to the paper, but the 95% confidence interval includes zero, so it is inconclusive",
    "not testable": "could not be tested (too few papers)",
}
OVERALL_PHRASE = {
    "match": "Both headline trends of the paper are reproduced in direction: disruption falls and citations rise as teams get larger.",
    "direction matches, not fully resolved": "Both headline trends have the sign reported in the paper, but at least one of them is not statistically resolved at this sample size.",
    "mismatch": "At least one headline trend has the opposite sign to the paper; the reproduction does not match.",
    "inconclusive": "The reproduction is inconclusive on at least one headline trend.",
}


def _f(x, nd=2, signed=False):
    if x is None or x != x:
        return "n/a"
    return f"{x:+.{nd}f}" if signed else f"{x:.{nd}f}"


def _ci(c, nd, signed=True):
    return f"[{_f(c['lo'], nd, signed)}, {_f(c['hi'], nd, signed)}]"


def placeholders(metrics: dict) -> Dict[str, str]:
    m = metrics
    checks = m["checks"]

    def find(hid, kind=None, label=None):
        for c in checks:
            if c["id"] == hid and (kind is None or c["kind"] == kind) and (label is None or c["label"].startswith(label)):
                return c
        raise KeyError((hid, kind, label))

    bins = {b["team_size"]: b for b in m["by_bin"]}
    solo, big, mid = bins["1"], bins["21+"], bins["6-10"]
    h1 = find("H1", "primary")
    h1raw = find("H1", label="All papers, raw D")
    h1rho = find("H1", label="Spearman")
    h1c = find("H1c")
    h1d = find("H1d")
    h1e = find("H1e")
    h2 = find("H2", "primary")
    h2rho = find("H2", label="Spearman")
    h2life = find("H2", label="All papers, lifetime")
    h3d = find("H3", label="Share in top 10% of D")
    h3c = find("H3", label="Share in top 10% of c10")
    h7 = find("H7")
    cfg = m["collector_config"]
    integ = m["integrity"]
    runs = m.get("online_runs", [])

    def count_verdict(hid, v, kinds=("subgroup",)):
        return sum(1 for c in checks if c["id"] == hid and c["kind"] in kinds and c["verdict"] == v)

    def sign_count(hid, sign):
        return sum(1 for c in checks if c["id"] == hid and c["kind"] == "subgroup" and c["value"] is not None and c["value"] == c["value"] and c["value"] * sign > 0)

    p = {
        # sample
        "n_focal_sampled": f"{m['n_focal_sampled']:,}",
        "n_focal_complete": f"{m['n_focal_complete']:,}",
        "n_main": f"{m['n_main']:,}",
        "n_cit": f"{m['n_cit']:,}",
        "n_noNR": f"{m['n_noNR']:,}",
        "n_zero_cit": str(m["n_complete_zero_citations_in_window"]),
        "n_server_route": str(m["n_server_route_in_main"]),
        "n_citing_works": f"{m['n_citing_works']:,}",
        "min_bin_n": str(m["min_bin_n"]),
        "max_bin_n": str(m["max_bin_n"]),
        "window_years": str(m["window_years"]),
        "year_min": str(cfg["year_min"]),
        "year_max": str(cfg["year_max"]),
        "refs_min": str(cfg["refs_min"]),
        "refs_max": str(cfg["refs_max"]),
        "per_stratum": str(cfg["per_stratum"]),
        "heavy_threshold": str(cfg["heavy_threshold"]),
        "sample_seed": str(cfg["seed"]),
        "share_journal_main": _f(100 * m["share_journal_main"], 0) + "%",
        "population_total": f"{sum(s['population'] for s in m['strata']):,}",
        "bootstrap_resamples": f"{m['bootstrap_resamples']:,}",
        "n_online_runs": str(len(runs)),
        "credits_used_total": str(sum(r.get("credits_used", 0) for r in runs)),
        "stop_reason": m["stop_reason"],
        # headline numbers
        "dp_solo": _f(solo["mean_DP"], 1), "dp_solo_ci": f"[{_f(solo['DP_ci_lo'], 1)}, {_f(solo['DP_ci_hi'], 1)}]",
        "dp_mid": _f(mid["mean_DP"], 1),
        "dp_big": _f(big["mean_DP"], 1), "dp_big_ci": f"[{_f(big['DP_ci_lo'], 1)}, {_f(big['DP_ci_hi'], 1)}]",
        "dp_at_zero": _f(m["dp_at_D_zero"], 1),
        "d_solo": _f(solo["mean_D"], 4), "d_big": _f(big["mean_D"], 4),
        "d_pos_solo": _f(100 * solo["share_D_positive"], 0) + "%", "d_pos_big": _f(100 * big["share_D_positive"], 0) + "%",
        "popweighted_D_mean": _f(m["popweighted_D_mean"], 4),
        "popweighted_share_D_positive": _f(100 * m["popweighted_share_D_positive"], 0) + "%",
        "c10_median_solo": _f(solo["median_c10"], 0), "c10_median_big": _f(big["median_c10"], 0),
        "c10_mean_solo": _f(solo["mean_c10"], 1), "c10_mean_big": _f(big["mean_c10"], 1),
        "c10_mean_mid": _f(mid["mean_c10"], 1), "c10_median_mid": _f(mid["median_c10"], 0),
        # checks
        "h1_slope": _f(h1["value"], 2, True), "h1_ci": _ci(h1, 2), "h1_n": str(h1["n"]), "h1_verdict": h1["verdict"],
        "h1_sentence": f"The disruption trend {VERDICT_PHRASE[h1['verdict']]}.",
        "h1raw_slope": _f(h1raw["value"], 4, True), "h1raw_ci": _ci(h1raw, 4), "h1raw_verdict": h1raw["verdict"],
        "h1_rho": _f(h1rho["value"], 3, True), "h1_rho_ci": _ci(h1rho, 3), "h1_rho_verdict": h1rho["verdict"],
        "h1c_slope": _f(h1c["value"], 2, True), "h1c_ci": _ci(h1c, 2), "h1c_verdict": h1c["verdict"],
        "h1c_sentence": f"After adding the controls the slope {VERDICT_PHRASE[h1c['verdict']]}.",
        "h1d_slope": _f(h1d["value"], 2, True), "h1d_ci": _ci(h1d, 2), "h1d_verdict": h1d["verdict"],
        "h1d_sentence": f"With 10-year citations held fixed the slope {VERDICT_PHRASE[h1d['verdict']]}.",
        "h1e_slope": _f(h1e["value"], 2, True), "h1e_ci": _ci(h1e, 2), "h1e_verdict": h1e["verdict"],
        "n_team_truncated": str(m["n_team_size_truncated_main"]),
        "weight_share_1_to_10": _f(100 * m["weight_share_teams_1_to_10"], 1) + "%",
        "kish_effective_n": _f(m["kish_effective_n"], 0),
        "n_checks": str(m["n_checks"]),
        "h2_slope": _f(h2["value"], 3, True), "h2_ci": _ci(h2, 3), "h2_n": str(h2["n"]), "h2_verdict": h2["verdict"],
        "h2_sentence": f"The citation trend {VERDICT_PHRASE[h2['verdict']]}.",
        "h2_pct_per_doubling": _f(100 * (2.718281828 ** h2["value"] - 1), 0, True) + "%",
        "h2_rho": _f(h2rho["value"], 3, True), "h2_rho_ci": _ci(h2rho, 3),
        "h2life_slope": _f(h2life["value"], 3, True), "h2life_ci": _ci(h2life, 3), "h2life_verdict": h2life["verdict"],
        "h3d_diff": _f(100 * h3d["value"], 1, True), "h3d_ci": f"[{_f(100 * h3d['lo'], 1, True)}, {_f(100 * h3d['hi'], 1, True)}]", "h3d_verdict": h3d["verdict"],
        "h3c_diff": _f(100 * h3c["value"], 1, True), "h3c_ci": f"[{_f(100 * h3c['lo'], 1, True)}, {_f(100 * h3c['hi'], 1, True)}]", "h3c_verdict": h3c["verdict"],
        "h4_negative_count": str(sign_count("H4", -1)), "h4_resolved_count": str(count_verdict("H4", "match")),
        "h5_negative_count": str(sign_count("H5", -1)), "h5_resolved_count": str(count_verdict("H5", "match")),
        "h6_negative_count": str(sign_count("H6", -1)), "h6_resolved_count": str(count_verdict("H6", "match")),
        "h7_slope": _f(h7["value"], 2, True), "h7_ci": _ci(h7, 2), "h7_n": str(h7["n"]), "h7_verdict": h7["verdict"],
        "overall_verdict": m["direction"]["overall"],
        "overall_sentence": OVERALL_PHRASE[m["direction"]["overall"]],
        # integrity
        "validation_matches": str(integ["validation_matches"]), "validation_papers": str(integ["validation_papers"]),
        "validation_union_ok": str(integ["validation_focal_in_union_ok"]), "validation_union_checked": str(integ["validation_focal_in_union_checked"]),
        "n_nr_clipped": str(integ["n_nr_clipped"]),
    }
    # tables
    t = ["| Team size | n | Mean DP [95% CI] | Mean D | D > 0 | n (cit.) | Median c10 | Mean c10 [95% CI] |", "|---|---|---|---|---|---|---|---|"]
    for b in m["by_bin"]:
        t.append(
            f"| {b['team_size']} | {b['n_D']} | {_f(b['mean_DP'], 1)} [{_f(b['DP_ci_lo'], 1)}, {_f(b['DP_ci_hi'], 1)}] | {_f(b['mean_D'], 4)} | "
            f"{_f(100 * b['share_D_positive'], 0)}% | {b['n_cit']} | {_f(b['median_c10'], 0)} | "
            f"{_f(b['mean_c10'], 1)} [{_f(b['c10_ci_lo'], 1)}, {_f(b['c10_ci_hi'], 1)}] |"
        )
    p["table_by_team_size"] = "\n".join(t)
    t = ["| Hyp. | Test | Outcome | Estimate [95% CI] | n | Verdict |", "|---|---|---|---|---|---|"]
    for c in checks:
        if c["kind"] == "sensitivity" or (c["id"] == "H2" and c["kind"] == "subgroup"):
            continue
        nd = 4 if c["outcome"] == "raw D" and c["unit"] != "rank correlation" else 3 if abs(c["value"] or 0) < 1 else 2
        t.append(f"| {c['id']} | {c['label']} | {c['outcome']} | {_f(c['value'], nd, True)} {_ci(c, nd)} | {c['n']} | {c['verdict']} |")
    p["table_checks"] = "\n".join(t)
    t = ["| Check | Outcome | Estimate [95% CI] | n | Verdict |", "|---|---|---|---|---|"]
    for c in checks:
        if c["kind"] == "sensitivity":
            t.append(f"| {c['label']} | {c['outcome']} | {_f(c['value'], 3, True)} {_ci(c, 3)} | {c['n']} | {c['verdict']} |")
    p["table_sensitivity"] = "\n".join(t)
    p["table_accounting"] = (RESULTS / "sample_accounting.md").read_text().strip()
    return p


def render_markdown() -> str:
    metrics = json.loads((RESULTS / "metrics.json").read_text())
    values = placeholders(metrics)
    template = (REPORT / "report_template.md").read_text()
    unknown = sorted({k for k in re.findall(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}", template) if k not in values})
    if unknown:
        raise KeyError(f"report_template.md uses unknown placeholders: {unknown}")
    text = re.sub(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}", lambda mo: values[mo.group(1)], template)
    (REPORT / "report.md").write_text(text)
    return text


# --------------------------------------------------------------------------- markdown -> PDF (reportlab)
def _inline(s: str) -> str:
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"`([^`]+)`", r'<font face="DejaVuMono" size="-1">\1</font>', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<link href="\2" color="#2f5d8a">\1</link>', s)
    return s


def build_pdf(md_text: str, out_path: Path) -> int:
    import matplotlib
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_JUSTIFY
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    pdfmetrics.registerFont(TTFont("DejaVu", str(font_dir / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(font_dir / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Oblique", str(font_dir / "DejaVuSans-Oblique.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-BoldOblique", str(font_dir / "DejaVuSans-BoldOblique.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVuMono", str(font_dir / "DejaVuSansMono.ttf")))
    pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu-Oblique", boldItalic="DejaVu-BoldOblique")

    ink = colors.HexColor("#222222")
    grey = colors.HexColor("#666666")
    body = ParagraphStyle("body", fontName="DejaVu", fontSize=9.2, leading=12.9, textColor=ink, alignment=TA_JUSTIFY, spaceAfter=4.5)
    styles = {
        "body": body,
        "title": ParagraphStyle("title", parent=body, fontName="DejaVu-Bold", fontSize=16, leading=20, alignment=0, spaceAfter=4),
        "subtitle": ParagraphStyle("subtitle", parent=body, fontSize=8.8, leading=12, textColor=grey, alignment=0, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=body, fontName="DejaVu-Bold", fontSize=11.5, leading=15, alignment=0, spaceBefore=9, spaceAfter=4),
        "h3": ParagraphStyle("h3", parent=body, fontName="DejaVu-Bold", fontSize=9.6, leading=13, alignment=0, spaceBefore=5, spaceAfter=3),
        "bullet": ParagraphStyle("bullet", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=2.5),
        "caption": ParagraphStyle("caption", parent=body, fontSize=8.2, leading=11, textColor=grey, alignment=0, spaceAfter=8),
        "cell": ParagraphStyle("cell", parent=body, fontSize=7.4, leading=9.4, alignment=0, spaceAfter=0),
        "cellb": ParagraphStyle("cellb", parent=body, fontName="DejaVu-Bold", fontSize=7.4, leading=9.4, alignment=0, spaceAfter=0),
    }
    page_w = A4[0] - 36 * mm
    story: List = []
    lines = md_text.splitlines()
    i, para, seen_title = 0, [], False

    def flush():
        if para:
            story.append(Paragraph(_inline(" ".join(para)), styles["body"]))
            para.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            flush()
        elif line.startswith("# "):
            flush()
            story.append(Paragraph(_inline(line[2:]), styles["title"]))
            seen_title = True
        elif line.startswith("## "):
            flush()
            story.append(Paragraph(_inline(line[3:]), styles["h2"]))
        elif line.startswith("### "):
            flush()
            story.append(Paragraph(_inline(line[4:]), styles["h3"]))
        elif line.startswith("> "):
            flush()
            story.append(Paragraph(_inline(line[2:]), styles["subtitle"]))
        elif re.match(r"^\s*[-*] ", line):
            flush()
            item = [re.sub(r"^\s*[-*] ", "", line)]
            while i + 1 < len(lines) and lines[i + 1].startswith("  ") and lines[i + 1].strip():
                i += 1
                item.append(lines[i].strip())
            story.append(Paragraph(_inline(" ".join(item)), styles["bullet"], bulletText="•"))
        elif line.startswith("!["):
            flush()
            mo = re.match(r"!\[(.*)\]\((.+?)\)(\{width=(\d+)%\})?", line)
            caption, src, pct = mo.group(1), mo.group(2), int(mo.group(4) or 100)
            img_path = (REPORT / src).resolve()
            iw, ih = ImageReader(str(img_path)).getSize()
            w = page_w * pct / 100.0
            block = [Image(str(img_path), width=w, height=w * ih / iw)]
            if caption:
                block.append(Paragraph(_inline(caption), styles["caption"]))
            story.append(KeepTogether(block))
        elif line.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            i -= 1
            data = [[Paragraph(_inline(c), styles["cellb" if r == 0 else "cell"]) for c in row] for r, row in enumerate(rows)]
            ncol = len(rows[0])
            # column weight: never narrower than its longest word (no mid-word wraps), long cells may wrap
            longest_word = [max(len(wd) for row in rows for wd in (row[k].split() or [""])) for k in range(ncol)]
            longest_cell = [max(len(row[k]) for row in rows) for k in range(ncol)]
            lens = [max(lw + 2.5, min(lc, 30) ** 0.85) for lw, lc in zip(longest_word, longest_cell)]
            widths = [page_w * n / sum(lens) for n in lens]
            tbl = Table(data, colWidths=widths, repeatRows=1)
            tbl.setStyle(TableStyle([
                ("LINEBELOW", (0, 0), (-1, 0), 0.7, ink),
                ("LINEABOVE", (0, 0), (-1, 0), 0.7, ink),
                ("LINEBELOW", (0, -1), (-1, -1), 0.7, ink),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f5f7")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(tbl)
            story.append(Spacer(1, 6))
        else:
            para.append(line.strip())
        i += 1
    flush()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("DejaVu", 7.5)
        canvas.setFillColor(grey)
        canvas.drawString(18 * mm, 10 * mm, "Reproduction of Wu, Wang & Evans (2019) on an OpenAlex subset")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
        title="Large teams develop and small teams disrupt: a reproduction on an OpenAlex subset",
        author="LLM agent pipeline (Planner, Collector, Analyst, Writer)",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return doc.page


README_START, README_END = "<!-- results:start -->", "<!-- results:end -->"


def update_readme() -> bool:
    """Rewrite the results block of README.md (between the two markers) from results/metrics.json."""
    readme = ROOT / "README.md"
    text = readme.read_text()
    if README_START not in text or README_END not in text:
        return False
    v = placeholders(json.loads((RESULTS / "metrics.json").read_text()))
    block = "\n".join([
        README_START,
        f"*This block is rewritten by the Writer stage from `results/metrics.json`. Current data: {v['n_focal_complete']} of "
        f"{v['n_focal_sampled']} sampled focal papers have complete counts; {v['n_main']} enter the disruption analysis.*",
        "",
        v["table_by_team_size"],
        "",
        "DP = disruption percentile (population-weighted), D = raw disruption index, c10 = citations within 10 years.",
        "",
        "Headline tests (population-weighted regression on log2 team size, bootstrap 95% CI):",
        "",
        f"- **H1, disruption falls with team size:** {v['h1_slope']} percentile points per doubling of team size {v['h1_ci']}, "
        f"n = {v['h1_n']}. Verdict: {v['h1_verdict']}. With 10-year citations held fixed: {v['h1d_slope']} {v['h1d_ci']} "
        f"({v['h1d_verdict']}); with references, year, domain and citations all held fixed: {v['h1e_slope']} {v['h1e_ci']} ({v['h1e_verdict']}).",
        f"- **H2, citations rise with team size:** {v['h2_slope']} in log(1 + c10) per doubling {v['h2_ci']}, n = {v['h2_n']}. "
        f"Verdict: {v['h2_verdict']}.",
        f"- **Overall:** {v['overall_sentence']}",
        README_END,
    ])
    new_text = text[: text.index(README_START)] + block + text[text.index(README_END) + len(README_END):]
    if new_text != text:
        readme.write_text(new_text)
    return True


def build() -> dict:
    text = render_markdown()
    pages = build_pdf(text, REPORT / "report.pdf")
    readme_updated = update_readme()
    return {"pages": pages, "markdown_chars": len(text), "pdf": str(REPORT / "report.pdf"), "readme_results_block": readme_updated}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-placeholders", action="store_true")
    args = ap.parse_args(argv)
    if args.list_placeholders:
        values = placeholders(json.loads((RESULTS / "metrics.json").read_text()))
        lines = ["# Placeholders available to report/report_template.md", "",
                 "Write `{{name}}` in the template. Current values are shown for orientation only.", ""]
        for k, v in values.items():
            shown = v if "\n" not in v else f"(markdown table, {len(v.splitlines())} lines)"
            lines.append(f"- `{{{{{k}}}}}` = {shown}")
        (RESULTS / "placeholders.md").write_text("\n".join(lines) + "\n")
        print(f"wrote results/placeholders.md ({len(values)} placeholders)")
        return 0
    print(json.dumps(build(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
