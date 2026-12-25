#!/usr/bin/env python3
"""
Measures what each cut brings in the PACKAGED app on the M1, then adds cuts until it reaches 60.
NOT TESTED with the real app. Started by tools/pg2_speed.sh; one start of the app per line.

  1. the old level with Lumen, and without it: what Lumen costs
  2. the new level as built, then with ONE cut at a time, then as built again (the difference is the noise)
  3. the cuts together, best gain for the least visible loss first, until the target is met;
     if that is not enough, lower resolutions

The time compared is the slowest of the three workers (game, drawing, graphics chip), not pictures a
second: a screen that stops at 60 would otherwise hide every gain.
"""
import csv
import json
import os
import re
import subprocess
import sys
import time

APP, OUT = sys.argv[1], sys.argv[2]
FRAMES = int(os.environ.get("PG2_FRAMES", "1200"))
LIMIT_S = float(os.environ.get("PG2_RUN_LIMIT_S", "180"))
TARGET_MS, TARGET_SLOW_MS = 15.5, 20.0      # 60 a second needs 16.7; a little air, and few late pictures
HOME = os.path.expanduser("~")
# Only folders named after the project: walking through others makes macOS ask for permission on top of the game.
SEARCH = [APP.split(".app/")[0] + ".app" if ".app/" in APP else os.path.dirname(APP)] + [
    p for base in ("Library/Application Support/Epic", "Library/Application Support", "Library/Logs", "Library/Preferences")
    for p in [os.path.join(HOME, base, "PlaygroundUE")]] + [p for p in os.environ.get("PG2_SEARCH", "").split(":") if p]
NEW, OLD = "/Game/Playground/Maps/L_Range2", "/Game/Playground/Maps/L_Range"
BASE = {"r.VSync": 0, "t.MaxFPS": 0, "r.ScreenPercentage": 100, "r.AntiAliasingMethod": 4}
# name, settings, how much a person sees of it (1 hardly, 2 a little, 3 clearly)
CUTS = [
    ("75 % resolution, upscaled by TSR", {"r.ScreenPercentage": 75}, 2),
    ("TAA instead of TSR", {"r.AntiAliasingMethod": 2}, 2),
    ("shadows: 2 steps, 1024", {"r.Shadow.CSM.MaxCascades": 2, "r.Shadow.MaxCSMResolution": 1024}, 2),
    ("no distance field shade", {"r.DistanceFieldAO": 0}, 1),
    ("no contact shadows", {"r.ContactShadows": 0}, 1),
    ("no shade in corners (SSAO)", {"r.AmbientOcclusionLevels": 0}, 2),
    ("no motion blur", {"r.MotionBlurQuality": 0}, 1),
    ("no bloom", {"r.BloomQuality": 0}, 2),
]
LAST_RESORT = [("67 % resolution", {"r.ScreenPercentage": 67}), ("60 % resolution", {"r.ScreenPercentage": 60}),
               ("50 % resolution", {"r.ScreenPercentage": 50})]
ROWS = []


def new_csv(since):
    best = None
    for root in SEARCH:
        for d, _, files in os.walk(root):
            for f in files:
                if f.lower().endswith(".csv") and "profil" in d.lower():
                    p = os.path.join(d, f)
                    try:
                        m = os.path.getmtime(p)
                    except OSError:
                        continue
                    if m >= since and (best is None or m > best[0]):
                        best = (m, p)
    return best[1] if best else None


def column(head, *names):
    clean = [re.sub(r"[^a-z]", "", h.lower()) for h in head]
    for n in names:
        if n in clean:
            return clean.index(n)
    return None


def read(path):
    with open(path, newline="", errors="ignore") as f:
        rows = [r for r in csv.reader(f) if r]
    head = rows[0]
    if column(head, "frametime") is None and column(rows[-1], "frametime") is not None:
        head = rows[-1]                       # some versions repeat the names at the end
    want = {"frame": column(head, "frametime"), "game": column(head, "gamethreadtime"),
            "draw": column(head, "renderthreadtime"), "chip": column(head, "gputime")}
    if want["frame"] is None:
        raise ValueError("no FrameTime column in " + ", ".join(head[:12]))
    got = []
    for r in rows[1:]:
        try:
            got.append({k: float(r[i]) for k, i in want.items() if i is not None})
        except (ValueError, IndexError):
            continue
    got = got[int(len(got) * 0.4):]           # the start is loading and shader work
    if len(got) < 60:
        raise ValueError(f"only {len(got)} usable frames")
    mid = lambda k: sorted(g[k] for g in got)[len(got) // 2] if want[k] is not None else None
    slow = sorted(g["frame"] for g in got)[int(len(got) * 0.95)]
    out = {k: mid(k) for k in want}
    parts = {k: out[k] for k in ("game", "draw", "chip") if out[k]}
    # Without a chip time the frame time is the only honest number.
    out["work"] = max(parts.values()) if parts.get("chip") else out["frame"]
    out["limit"] = max(parts, key=parts.get) if parts.get("chip") else "unknown"
    out["slow"] = slow
    return {k: round(v, 2) if isinstance(v, float) else v for k, v in out.items()}


def measure(name, level, sets):
    cmds = ",".join(f"{k} {v}" for k, v in {**BASE, **sets}.items())
    args = [APP, level, "-windowed", "-ResX=1600", "-ResY=900", "-nosound", f"-ExecCmds={cmds}",
            f"-csvCaptureFrames={FRAMES}", "-ExitAfterCsvProfiling"]
    since = time.time() - 1
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        p.wait(LIMIT_S)
    except subprocess.TimeoutExpired:
        p.terminate()
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            p.kill()
    row = {"name": name, "level": level.rsplit("/", 1)[-1], "sets": sets}
    path = new_csv(since)
    try:
        if not path:
            raise ValueError("the app wrote no measurement")
        row.update(read(path))
        print(f"  {name}: {row['work']} ms work ({row['limit']}), {row['frame']} ms a picture", flush=True)
    except (ValueError, OSError) as exc:
        row["error"] = str(exc)
        print(f"  {name}: NOT MEASURED, {exc}", flush=True)
    ROWS.append(row)
    write("still running")
    return row


def write(verdict):
    who = {"game": "game code", "draw": "preparing the picture", "chip": "graphics chip", "unknown": "?"}
    L = ["# Speed of the packaged app", "", verdict, "",
         f"1600 x 900 window, standing at the start, {FRAMES} pictures each, the first 40 % left out.",
         "Work = the slowest of game code, preparing the picture, and graphics chip. 60 a second needs under 16.7 ms.", "",
         "| run | level | work ms | slowest worker | ms a picture | slowest 5 % | game | preparing | chip |", "|---|---|---|---|---|---|---|---|---|"]
    for r in ROWS:
        if "error" in r:
            L.append(f"| {r['name']} | {r['level']} | not measured: {r['error']} | | | | | | |")
        else:
            L.append(f"| {r['name']} | {r['level']} | **{r['work']}** | {who[r['limit']]} | {r['frame']} | {r['slow']} | {r['game']} | {r['draw']} | {r['chip']} |")
    with open(os.path.join(OUT, "report.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(OUT, "report.json"), "w") as f:
        json.dump({"verdict": verdict, "rows": ROWS}, f, indent=1)


def good(r):
    return "error" not in r and r["work"] <= TARGET_MS and r["slow"] <= TARGET_SLOW_MS


def main():
    os.makedirs(OUT, exist_ok=True)
    measure("old level, Lumen on", OLD, {})
    measure("old level, Lumen off", OLD, {"r.Lumen.DiffuseIndirect.Allow": 0, "r.Lumen.Reflections.Allow": 0})
    base = measure("new level as built", NEW, {})
    if "error" in base:
        write("**The new level could not be measured, so nothing can be concluded.**")
        return 1
    singles = [(measure(n, NEW, s), n, s, seen) for n, s, seen in CUTS]
    again = measure("new level as built, again", NEW, {})
    both = [r["work"] for r in (base, again) if "error" not in r]
    ref = sum(both) / len(both)
    noise = max(abs(both[0] - both[-1]), 0.3)
    ranked = sorted(((ref - r["work"]) / seen, ref - r["work"], n, s) for r, n, s, seen in singles if "error" not in r)[::-1]
    useful = [x for x in ranked if x[1] > noise]
    done, sets, last = [], {}, again if "error" not in again else base
    steps = [(n, s) for _, _, n, s in useful] + LAST_RESORT
    for n, s in steps:
        if good(last):
            break
        if n in [x[0] for x in LAST_RESORT] and last["limit"] not in ("chip", "unknown"):
            break                             # fewer pixels cannot help when the chip is not the slow one
        trial = measure("together: + " + n, NEW, {**sets, **s})
        if "error" in trial:
            continue
        if trial["work"] < last["work"]:
            sets.update(s)
            done.append(n)
            last = trial
    head = f"**{'Target met' if good(last) else 'Target NOT met'}: {last['work']} ms work, slowest 5 % {last['slow']} ms, with: {', '.join(done) or 'no cuts'}.**"
    order = "; ".join(f"{n} {g:+.1f} ms" for _, g, n, _ in ranked)
    who = {"game": "game code (animation, scripts)", "draw": "preparing the picture", "chip": "the graphics chip", "unknown": "unknown"}
    write(f"{head}\n\nSettings: `{json.dumps(sets)}`\n\nSaved by each cut alone, best for its visible loss first (noise {noise:.1f} ms): {order}.\n\n"
          f"What holds it back now: {who[last['limit']]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
