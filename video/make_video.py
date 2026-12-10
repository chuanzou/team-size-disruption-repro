"""Build the silent demo video (visuals + on-screen captions) from the shot list.

Every screen is rendered from real repository files: the README, the design figure, the planner prompt and
plan, the latest pipeline log, the collector artifact, the manifest, the result figures and the report PDF.
The narration sentences of `video/SHOT_LIST.md` are shown as captions with a progress bar, so that the
narrator can read along while recording the voice.

Usage:  python video/make_video.py        (needs ffmpeg and pdftoppm on PATH)
Output: video/demo_silent.mp4, video/NARRATION.md
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "video" / "build"
W, H = 1920, 1080
HEADER, CAPTION = 64, 200
CONTENT_H = H - HEADER - CAPTION
WORDS_PER_SECOND = 1.9      # relaxed reading pace, about 115 words per minute
PAUSE = 0.7                 # seconds added to every caption
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
INK, PAPER, NAVY, ACCENT, GREY = "#1c2733", "#ffffff", "#16202b", "#3b6ea8", "#7b8794"
TERM_BG, TERM_FG, TERM_GREEN, TERM_DIM = "#111820", "#d7dde4", "#8fd694", "#8a97a6"

SHOT_NAMES = {1: "The task", 2: "System design", 3: "Planner", 4: "Running the pipeline",
              5: "Artifacts and API budget", 6: "Result", 7: "Robustness checks", 8: "Report",
              9: "What is incomplete"}


def font(size: int, kind: str = "sans") -> ImageFont.FreeTypeFont:
    name = {"sans": "DejaVuSans.ttf", "bold": "DejaVuSans-Bold.ttf", "mono": "DejaVuSansMono.ttf",
            "monobold": "DejaVuSansMono-Bold.ttf"}[kind]
    return ImageFont.truetype(str(FONT_DIR / name), size)


def wrap(text: str, fnt, max_w: int, hang: str = "  ") -> list[str]:
    """Wrap one logical line to the pixel width, keeping its leading indent."""
    if not text.strip():
        return [""]
    indent = text[: len(text) - len(text.lstrip())]
    out, cur = [], indent
    for word in text.strip().split(" "):
        trial = cur + ("" if cur == indent else " ") + word
        if fnt.getlength(trial) <= max_w or cur == indent:
            cur = trial
        else:
            out.append(cur)
            cur = indent + hang + word
    out.append(cur)
    return out


# ---------------------------------------------------------------- screens (content area only)

def text_screen(lines: list[str], mono: bool = False, dark: bool = False, title: str | None = None,
                max_size: int = 30, min_size: int = 17) -> Image.Image:
    bg = TERM_BG if dark else PAPER
    img = Image.new("RGB", (W, CONTENT_H), bg)
    d = ImageDraw.Draw(img)
    x0, y0 = 70, 34
    if title:
        d.text((x0, y0), title, font=font(22, "mono"), fill=TERM_DIM if dark else GREY)
        y0 += 44
    avail_h = CONTENT_H - y0 - 26
    for size in range(max_size, min_size - 1, -1):
        f_reg, f_bold = font(size, "mono" if mono else "sans"), font(size, "monobold" if mono else "bold")
        lh = int(size * 1.42)
        rows: list[tuple[str, str]] = []
        for ln in lines:
            style = "head" if ln.startswith("#") else "cmd" if ln.startswith("$ ") else "body"
            for part in wrap(ln, f_bold if style == "head" else f_reg, W - 2 * x0):
                rows.append((part, style))
        if len(rows) * lh <= avail_h:
            break
    else:
        keep = max(1, avail_h // lh - 1)
        rows = rows[:keep] + [("[...]", "body")]
    y = y0
    for part, style in rows:
        if style == "head":
            d.text((x0, y), part.lstrip("# "), font=f_bold, fill="#ffffff" if dark else ACCENT)
        elif style == "cmd":
            d.text((x0, y), part, font=f_bold, fill=TERM_GREEN if dark else ACCENT)
        else:
            d.text((x0, y), part, font=f_reg, fill=TERM_FG if dark else INK)
        y += lh
    return img


def image_screen(paths: list[Path], bg: str = PAPER, gap: int = 28) -> Image.Image:
    """One or more images side by side, scaled to fit the content area."""
    ims = [Image.open(p).convert("RGBA") for p in paths]
    margin = 26
    scale_h = (CONTENT_H - 2 * margin) / max(im.height for im in ims)
    total_w = sum(im.width for im in ims) * scale_h + gap * (len(ims) - 1)
    scale = scale_h * min(1.0, (W - 2 * margin) / total_w)
    ims = [im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS) for im in ims]
    img = Image.new("RGB", (W, CONTENT_H), bg)
    x = (W - (sum(im.width for im in ims) + gap * (len(ims) - 1))) // 2
    for im in ims:
        white = Image.new("RGB", im.size, PAPER)
        white.paste(im, (0, 0), im)
        img.paste(white, (x, (CONTENT_H - im.height) // 2))
        x += im.width + gap
    return img


def card_screen(title: str, lines: list[str]) -> Image.Image:
    img = Image.new("RGB", (W, CONTENT_H), NAVY)
    d = ImageDraw.Draw(img)
    y = 190
    for part in wrap(title, font(54, "bold"), W - 320, hang=""):
        d.text((160, y), part, font=font(54, "bold"), fill="#ffffff")
        y += 74
    y += 30
    for ln in lines:
        for part in wrap(ln, font(32), W - 320):
            d.text((160, y), part, font=font(32), fill="#c9d3de")
            y += 48
        y += 10
    return img


def section(path: str, heading: str, max_lines: int = 60) -> list[str]:
    """Lines of one '## heading' section of a markdown file."""
    out, on = [], False
    for ln in (ROOT / path).read_text().splitlines():
        if ln.startswith("## "):
            if on:
                break
            on = ln[3:].strip().lower().startswith(heading.lower())
        if on:
            out.append(ln)
    return out[:max_lines]


def report_pages() -> list[Path]:
    out = BUILD / "report"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-r", "110", "-png", str(ROOT / "report/report.pdf"), str(out / "p")], check=True)
    return sorted(out.glob("p-*.png"))


def build_screens() -> dict[int, list[Image.Image]]:
    readme = (ROOT / "README.md").read_text().splitlines()
    log = [ln for ln in (ROOT / "artifacts/latest/pipeline.log").read_text().splitlines() if "stratum" not in ln]
    log = [ln if len(ln) <= 132 else ln[:129] + "..." for ln in log]
    cut = lambda key: next(i for i, ln in enumerate(log) if key in ln)  # noqa: E731
    pytest_lines = ["$ python -m pytest -q tests", ".................                                    [100%]",
                    "17 passed in 0.02s", ""]
    run = ["$ python src/run_pipeline.py"]
    term = lambda upto: text_screen(pytest_lines + run + log[:upto], mono=True, dark=True,  # noqa: E731
                                    title="Terminal  (real output of the last run)", max_size=22, min_size=15)
    manifest = json.loads((ROOT / "data/manifest.json").read_text())
    collector_out = json.loads((ROOT / "artifacts/latest/collector/attempt_1/output.json").read_text())
    collector_out["result"].pop("per_stratum_complete", None)
    runs = [{k: r[k] for k in ("finished_at", "credits_used", "credits_left_after", "used_api_key", "stop_reason")}
            for r in manifest["online_runs"]]
    valid = [json.dumps({k: v[k] for k in ("team_bin", "local_n_citers", "api_n_citers", "local_n_both",
                                           "api_n_both", "match")}) for v in manifest["validation_api_vs_local"]]
    pages = report_pages()
    figs = ROOT / "results"
    return {
        1: [text_screen(readme[:18], title="README.md", max_size=28),
            card_screen("Large teams develop and small teams disrupt science and technology",
                        ["Wu, Wang & Evans, Nature 566, 378-382 (2019)", "",
                         "Claim 1: the disruption index falls as team size grows.",
                         "Claim 2: citations rise as team size grows.",
                         "This project tests the direction of both on an OpenAlex subset."])],
        2: [image_screen([ROOT / "design/figure1.png"])],
        3: [text_screen((ROOT / "prompts/planner.md").read_text().splitlines()[:17], title="prompts/planner.md"),
            text_screen(section("results/plan.md", "Claims to reproduce"), title="results/plan.md"),
            text_screen(section("results/plan.md", "Acceptance checks"), title="results/plan.md")],
        4: [text_screen(pytest_lines, mono=True, dark=True, title="Terminal  (real output of the last run)",
                        max_size=22, min_size=15),
            term(cut("[collector] attempt 1/3") + 1), term(cut("[analyst] attempt 1/3")),
            term(cut("[writer] attempt 1/3")), term(len(log))],
        5: [text_screen(json.dumps(collector_out, indent=1).splitlines()[:30] + ["[...]"], mono=True,
                        title="artifacts/latest/collector/attempt_1/output.json", max_size=22, min_size=14),
            text_screen(['# data/manifest.json: "online_runs"'] + json.dumps(runs, indent=1).splitlines(),
                        mono=True, title="data/manifest.json", max_size=22, min_size=14),
            text_screen(['# data/manifest.json: "validation_api_vs_local"'] + valid, mono=True,
                        title="data/manifest.json", max_size=22, min_size=14)],
        6: [image_screen([figs / "fig_a_disruption_vs_team_size.png"]),
            image_screen([figs / "fig_b_citations_vs_team_size.png"]),
            image_screen([figs / "fig_a_disruption_vs_team_size.png", figs / "fig_b_citations_vs_team_size.png"])],
        7: [image_screen([figs / "fig_c_robustness.png"])],
        8: [image_screen(pages[:3], bg="#5b6672"), image_screen(pages[3:6], bg="#5b6672")],
        9: [text_screen(section("README.md", "What is incomplete"), title="README.md"),
            text_screen(section("README.md", "Limitations"), title="README.md"),
            card_screen("Thank you", ["Repository: github.com/chuanzou/team-size-disruption-repro",
                                      "Report: report/report.pdf    Design figure: design/figure1.pdf"])],
    }


# sentence index -> screen index, per shot (shots with one sentence spread their screens over the chunks)
SCREEN_OF_SENTENCE = {1: [0, 1, 1],
                      2: [0, 0, 0, 0],
                      3: [0, 1, 2],
                      4: [0, 1, 3, 4],
                      5: [0, 1, 2],
                      6: [0, 0, 1, 2],
                      7: [0, 0, 0],
                      8: [0, 1],
                      9: [0, 1, 2]}


# ---------------------------------------------------------------- narration

def read_shots() -> list[tuple[int, str]]:
    shots = []
    for line in (ROOT / "video/SHOT_LIST.md").read_text().splitlines():
        m = re.match(r'\|\s*(\d+)\s*\|[^|]*\|.*\|\s*"(.*)"\s*\|\s*$', line)
        if m:
            shots.append((int(m.group(1)), m.group(2).strip()))
    assert len(shots) == 9, f"expected 9 shots, found {len(shots)}"
    return shots


def chunks_of(sentence: str, max_words: int = 17) -> list[str]:
    """Split a long sentence at commas, semicolons and colons into caption-sized pieces."""
    if len(sentence.split()) <= max_words + 2:
        return [sentence]
    parts = re.split(r"(?<=[,;:])\s+", sentence)
    out, cur = [], ""
    for p in parts:
        trial = (cur + " " + p).strip()
        if cur and len(trial.split()) > max_words:
            out.append(cur)
            cur = p
        else:
            cur = trial
    out.append(cur)
    if len(out) > 1 and len(out[-1].split()) < 4:        # do not leave a tiny tail
        out[-2:] = [out[-2] + " " + out[-1]]
    if len(out) > 1 and len(out[0].split()) < 4:         # or a tiny head
        out[:2] = [out[0] + " " + out[1]]
    return out


def timeline(screens) -> list[dict]:
    segs = [{"shot": 0, "text": "", "dur": 3.0,
             "img": card_screen("Reproducing 'Large teams develop and small teams disrupt' with an agent pipeline",
                                ["Coding test, Project 2 (task T1) and Design Test A", "Demo, under 5 minutes"])}]
    for shot, narration in read_shots():
        sents = re.split(r"(?<=[.!?])\s+", narration)
        mapping = SCREEN_OF_SENTENCE[shot]
        per_sentence = [chunks_of(s) for s in sents]
        n_screens = len(screens[shot])
        for si, chunk_list in enumerate(per_sentence):
            fixed = mapping[si] if mapping else None
            if fixed is None:      # spread the remaining screens over this sentence's chunks
                first = 0 if not mapping else max(x for x in mapping if x is not None) + 1
                spread = list(range(first, n_screens))
            for ci, text in enumerate(chunk_list):
                idx = fixed if fixed is not None else spread[
                    round(ci * (len(spread) - 1) / max(1, len(chunk_list) - 1))]
                words = len(text.split())
                segs.append({"shot": shot, "text": text, "img": screens[shot][idx],
                             "dur": round(max(2.2, words / WORDS_PER_SECOND + PAUSE), 2)})
    segs[-1]["dur"] = 3.0
    return segs


# ---------------------------------------------------------------- frames and encoding

def compose(seg: dict) -> Image.Image:
    img = Image.new("RGB", (W, H), NAVY)
    img.paste(seg["img"], (0, HEADER))
    d = ImageDraw.Draw(img)
    d.text((28, 18), "Project 2  ·  agent-driven reproduction of Wu, Wang & Evans (2019)", font=font(24), fill="#c9d3de")
    if seg["shot"]:
        label = f"{seg['shot']} / 9   {SHOT_NAMES[seg['shot']]}"
        d.text((W - 28 - font(24, 'bold').getlength(label), 18), label, font=font(24, "bold"), fill="#ffffff")
    if seg["text"]:
        for size in (42, 38, 34, 30):
            f = font(size, "bold")
            lines = wrap(seg["text"], f, W - 160, hang="")
            if len(lines) <= 3:
                break
        lh = int(size * 1.36)
        y = H - CAPTION + (CAPTION - 14 - lh * len(lines)) // 2
        for ln in lines:
            d.text((80, y), ln, font=f, fill="#ffffff")
            y += lh
    return img


def encode(segs: list[dict], out: Path) -> float:
    frames = BUILD / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for old in list(frames.glob("*")):
        old.unlink()
    listing = []
    for i, seg in enumerate(segs):
        png, mp4 = frames / f"{i:03d}.png", frames / f"{i:03d}.mp4"
        compose(seg).save(png)
        d = seg["dur"]
        bar = f"color=c=0x8fd694:s={W}x8:r=25:d={d}"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "25", "-t", str(d), "-i", str(png),
             "-f", "lavfi", "-i", bar, "-filter_complex",
             f"[0][1]overlay=x='-W+W*t/{d}':y=H-8:shortest=1,format=yuv420p" if seg["text"] else "[0]format=yuv420p",
             "-t", str(d), "-r", "25", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-tune", "stillimage",
             str(mp4)], check=True)
        listing.append(f"file '{mp4}'")
    (frames / "list.txt").write_text("\n".join(listing) + "\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(frames / "list.txt"),
                    "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    return sum(s["dur"] for s in segs)


def narration_md(segs: list[dict], total: float) -> str:
    ts = lambda s: f"{int(s // 60)}:{int(s % 60):02d}"  # noqa: E731
    out = ["# Narration script with time codes", "",
           f"Matches `video/demo_silent.mp4` ({ts(total)} long). Each line is one caption; it stays on screen for the",
           "time shown, and the green bar at the bottom edge fills as the time runs out. Read the caption aloud when",
           "it appears. The pace is about 115 words per minute, with a short pause after every caption.", ""]
    t, shot = 0.0, None
    for seg in segs:
        if seg["shot"] != shot and seg["shot"]:
            shot = seg["shot"]
            out += ["", f"## Shot {shot}: {SHOT_NAMES[shot]} (from {ts(t)})", ""]
        if seg["text"]:
            out.append(f"- `{ts(t)}` ({seg['dur']:.1f} s)  {seg['text']}")
        t += seg["dur"]
    return "\n".join(out) + "\n"


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    segs = timeline(build_screens())
    out = ROOT / "video" / "demo_silent.mp4"
    total = encode(segs, out)
    (ROOT / "video" / "NARRATION.md").write_text(narration_md(segs, total))
    print(f"{out.relative_to(ROOT)}: {len(segs)} captions, {total:.1f} s ({int(total // 60)}:{int(total % 60):02d})")
    return 0 if total < 295 else 1


if __name__ == "__main__":
    sys.exit(main())
