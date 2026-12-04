#!/usr/bin/env python3
"""media_gate: a video ships only at its channel's size, with a real audio track, under the true-peak ceiling.

Thor's split (2026-11-19): three objective defects hard-fail; everything else is measured and held to the
no-regression ratchet (scripts/ratchet.py), because Research Gate 192295 found no published threshold for it.

Hard fails (exit 1):
  * resolution: not the channel's frame (reels, shorts, tiktok: 1080x1920 9:16; youtube, web: 1920x1080 16:9).
  * audio: no audio stream, or one that decodes to no measurable programme (silent or corrupt).
  * true peak: above -1.0 dBTP (EBU R 128 and its short-form Supplement 1, measured per ITU-R BS.1770 by
    ffmpeg's ebur128 filter, Research Gate 192295 items 1-3).

Measured, ratcheted (never block on their own):
  * loudness_off_target_lu: |integrated loudness - target|. The target defaults to -16 LUFS, Thor's house choice:
    no public YouTube, Meta or TikTok loudness target was found (192295 item 5). EBU's own figure is -23.
  * fps, intro_outro_black_s (black in the first and last second), frozen_s (frames frozen 0.5 s or longer),
    caption_missing (no .srt beside the video), caption_drift_s (median gap between each caption's start and the
    nearest start of speech). No published caption-sync tolerance exists (192295 item 4), so drift only ratchets.

    python scripts/media_gate.py OUT.json CHANNEL VIDEO... [--target -16] [--srt-dir DIR]
    python scripts/media_gate.py calibrate MANIFEST.json [--max-fp 0.05] [--target -16]

calibrate: MANIFEST is the approved videos, [{"id", "url", "channel"}]. Each is downloaded and checked; a hard rule
that fails more than --max-fp of the approved videos it could read fails the run, because a hard rule that fires on
approved work blocks good content and needs a person's decision (fix the rule, or agree the approved video was
defective and drop it). A video that can no longer be downloaded is listed, not counted.
"""
from __future__ import annotations

import json
import pathlib
import re
import statistics
import subprocess  # nosec B404 -- runs ffprobe and ffmpeg with fixed argv
import sys

CHANNELS = {
    "reels": (1080, 1920), "shorts": (1080, 1920), "tiktok": (1080, 1920),
    "youtube": (1920, 1080), "web": (1920, 1080),
}
TRUE_PEAK_MAX = -1.0
SILENT_LUFS = -69.9   # BS.1770 gates out everything under -70 LUFS: ffmpeg reports -70.0 for pure silence


def _run(argv: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(argv, capture_output=True, text=True, check=False)  # nosec B603


def probe(path: str) -> dict:
    r = _run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path])
    if r.returncode:
        raise ValueError(f"ffprobe cannot read {path}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def _fps(rate: str) -> float:
    n, _, d = rate.partition("/")
    return float(n) / float(d or 1) if float(d or 1) else 0.0


def loudness(path: str) -> dict:
    """Integrated loudness (LUFS) and true peak (dBTP) from ffmpeg's ebur128 summary. None when no programme."""
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0",
              "-filter:a", "ebur128=peak=true", "-f", "null", "-"])
    summary = r.stderr.rsplit("Summary:", 1)[-1] if "Summary:" in r.stderr else ""
    i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summary)
    tp = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    val = lambda m: None if not m or m.group(1) == "-inf" else float(m.group(1))  # noqa: E731
    return {"integrated": val(i), "true_peak": val(tp)}


def _intervals(stderr: str, start_key: str, end_key: str) -> list[tuple[float, float]]:
    starts = [float(x) for x in re.findall(rf"{start_key}:\s*(-?[\d.]+)", stderr)]
    ends = [float(x) for x in re.findall(rf"{end_key}:\s*(-?[\d.]+)", stderr)]
    return list(zip(starts, ends + [float("inf")] * (len(starts) - len(ends))))


def black_and_frozen(path: str, duration: float) -> tuple[float, float]:
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:v:0",
              "-vf", "blackdetect=d=0.1:pix_th=0.10,freezedetect=n=-60dB:d=0.5", "-f", "null", "-"])
    black = _intervals(r.stderr, "black_start", "black_end")
    frozen = _intervals(r.stderr, "freeze_start", "freeze_end")
    edge = 0.0
    for s, e in black:
        e = min(e, duration)
        edge += max(0.0, min(e, 1.0) - s) + max(0.0, e - max(s, duration - 1.0))
    froze = sum(min(e, duration) - s for s, e in frozen)
    return round(edge, 2), round(froze, 2)


def speech_onsets(path: str) -> list[float]:
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0",
              "-af", "silencedetect=noise=-35dB:d=0.3", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", r.stderr)]
    onsets = list(ends)
    if not starts or starts[0] > 0.05:
        onsets.insert(0, 0.0)  # sound from the first frame
    return onsets


def srt_starts(srt: pathlib.Path) -> list[float]:
    out = []
    for h, m, s, ms in re.findall(r"(\d+):(\d\d):(\d\d)[,.](\d{3}) -->", srt.read_text(encoding="utf-8", errors="replace")):
        out.append(int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000)
    return out


def caption_drift(cues: list[float], onsets: list[float]) -> float | None:
    if not cues or not onsets:
        return None
    return round(statistics.median(min(abs(c - o) for o in onsets) for c in cues), 2)


def check(path: str, channel: str, target: float, srt_dir: str | None) -> tuple[list[str], dict]:
    """Return (hard failures, measured values) for one video."""
    hard, m = [], {}
    info = probe(path)
    video = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    audio = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    duration = float(info.get("format", {}).get("duration") or 0)
    want = CHANNELS[channel]
    if not video:
        hard.append("no video stream")
    else:
        got = (int(video["width"]), int(video["height"]))
        if got != want:
            hard.append(f"resolution {got[0]}x{got[1]}, {channel} needs {want[0]}x{want[1]}")
        m["fps"] = round(_fps(video.get("avg_frame_rate", "0/1")), 2)
    if not audio:
        hard.append("no audio track")
    else:
        lv = loudness(path)
        if lv["integrated"] is None or lv["integrated"] <= SILENT_LUFS:
            hard.append("audio track has no measurable programme (silent or corrupt)")
        else:
            m["loudness_off_target_lu"] = round(abs(lv["integrated"] - target), 2)
            m["integrated_lufs"] = lv["integrated"]
        if lv["true_peak"] is not None:
            m["true_peak_dbtp"] = lv["true_peak"]
            if lv["true_peak"] > TRUE_PEAK_MAX:
                hard.append(f"true peak {lv['true_peak']:+.1f} dBTP is above {TRUE_PEAK_MAX:+.1f} dBTP (EBU R 128)")
    if video and duration:
        m["intro_outro_black_s"], m["frozen_s"] = black_and_frozen(path, duration)
    srt = pathlib.Path(srt_dir or pathlib.Path(path).parent) / (pathlib.Path(path).stem + ".srt")
    m["caption_missing"] = 0 if srt.exists() else 1
    if srt.exists() and audio:
        d = caption_drift(srt_starts(srt), speech_onsets(path))
        if d is not None:
            m["caption_drift_s"] = d
    return hard, m


DIRECTION = {"fps": ("higher", 0), "loudness_off_target_lu": ("lower", 0.5), "intro_outro_black_s": ("lower", 0.05),
             "frozen_s": ("lower", 0.1), "caption_missing": ("lower", 0), "caption_drift_s": ("lower", 0.1)}


def rule_of(failure: str) -> str:
    """The hard rule a failure message belongs to."""
    for rule in ("resolution", "no video stream", "no audio track", "no measurable programme", "true peak"):
        if rule in failure:
            return rule
    return failure


def calibrate(manifest: str, target: float, max_fp: float, fetch=None) -> int:
    import tempfile
    import urllib.request

    def _fetch(url: str, dest: pathlib.Path) -> None:
        if not url.startswith("https://"):
            raise ValueError("refusing a url that is not https")
        with urllib.request.urlopen(url, timeout=120) as r, open(dest, "wb") as f:  # nosec B310 # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected -- https only, checked just above
            f.write(r.read())

    fetch = fetch or _fetch
    items = json.loads(pathlib.Path(manifest).read_text(encoding="utf-8"))
    fired, gone, read = {}, [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for it in items:
            dest = pathlib.Path(tmp) / f"{it['id']}.mp4"
            try:
                fetch(it["url"], dest)
                hard, _ = check(str(dest), it.get("channel", "reels"), target, None)
            except Exception as exc:  # a download or probe failure: the file is gone or unreadable
                gone.append(f"{it['id']}: {str(exc)[:80]}")
                continue
            read += 1
            for h in hard:
                fired.setdefault(rule_of(h), []).append(it["id"])
    print(f"### Media gate calibration on {read} approved videos ({len(gone)} could not be read)\n")
    print("| hard rule | approved videos it fails | rate | result |\n|---|---|---|---|")
    noisy = 0
    for rule in ("resolution", "no video stream", "no audio track", "no measurable programme", "true peak"):
        n = len(fired.get(rule, []))
        rate = n / read if read else 0.0
        bad = rate > max_fp
        noisy += bad
        print(f"| {rule} | {n} of {read} | {rate:.0%} | {'NOISY: decide' if bad else 'ok'} |")
    for rule, ids in fired.items():
        print(f"\n- {rule}: " + ", ".join(ids[:10]))
    for g in gone:
        print(f"- unavailable: {g}")
    if not read:
        print("\nNo approved video could be read, so no hard rule has been measured.")
        return 1
    return 1 if noisy else 0


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "calibrate":
        opts = dict(zip(argv[3::2], argv[4::2]))
        return calibrate(argv[2], float(opts.get("--target", -16)), float(opts.get("--max-fp", 0.05)))
    args, opts, it = [], {}, iter(argv[1:])
    for a in it:
        if a.startswith("--"):
            opts[a[2:]] = next(it)
        else:
            args.append(a)
    if len(args) < 3 or args[1] not in CHANNELS:
        print(__doc__)
        return 2
    out, channel, videos = args[0], args[1], args[2:]
    target = float(opts.get("target", -16))
    metrics, failures = {}, 0
    print(f"### Media gate ({channel}, loudness target {target:g} LUFS)\n")
    for v in videos:
        hard, m = check(v, channel, target, opts.get("srt-dir"))
        name = pathlib.Path(v).name
        for k, val in m.items():
            if k in DIRECTION:
                better, tol = DIRECTION[k]
                metrics[f"{name}|{k}"] = {"value": val, "better": better, "tolerance": tol}
        failures += bool(hard)
        print(f"- `{name}`: " + ("FAIL: " + "; ".join(hard) if hard else "ok") + f" ({json.dumps(m)})")
    pathlib.Path(out).write_text(json.dumps({"tool": "media-gate", "metrics": metrics}, indent=1), encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
