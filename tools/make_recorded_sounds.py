#!/usr/bin/env python3
"""Build assets_src/audio/recorded/*.wav from the raw CC0 / public-domain recordings.

Usage: python3 -I tools/make_recorded_sounds.py RAW_DIR [OUT_DIR]

Needs ffmpeg and numpy. No randomness and no dither: the same raw files and the same
ffmpeg/numpy versions give the same bytes. Sources, licences and URLs: CREDITS.md in OUT_DIR.

Files expected in RAW_DIR (left: name here, right: file inside the archive.org item):
  snm/raw/X_*.wav        the-free-firearm-sound-effects-library-by-still-north-media
                         ("Raw Master Tracks.zip", folder "Master Tracks/Walther PPQ")
  sse/gallery_metal.wav  SSE_Library_BULLETS  IMPACT/...Shooting gallery; hitting metal targets...
  sse/gallery_anvil.wav  SSE_Library_METAL    IMPACT/...Shooting gallery or anvil...
  sse/shells357.wav      SSE_Library_BULLETS  SHELL/...Ejecting shells from 357 magnum pistol...
  red/R10-50-Footsteps.wav  Red_Library_Footsteps_2  R10-50-Footsteps On Hard Stone.wav
  red/R10-49-Heavy.wav      Red_Library_Footsteps_2  R10-49-Heavy Steady Steps.wav
  aporee/Egliseroute47.wav  aporee_69032_80101
"""
import os
import subprocess
import sys
import wave

import numpy as np

SR = 48000


def run(args):
    return subprocess.run(["ffmpeg", "-v", "error", "-nostdin"] + args, stdout=subprocess.PIPE, check=True).stdout


def load(path, start, dur, chans="left", filt=None):
    """Decode a cut to float64, shape (samples, channels)."""
    pan = {"left": "pan=mono|c0=c0", "stereo": "aformat=channel_layouts=stereo"}[chans]
    # filters see 0.5 s of context before the cut, so that denoisers and high-passes are settled
    pre = min(0.5, start)
    af = ",".join([pan] + ([filt] if filt else []))
    raw = run(["-ss", f"{start - pre:.4f}", "-t", f"{dur + pre + 0.2:.4f}", "-i", path,
               "-af", af, "-ar", str(SR), "-f", "f64le", "-"])
    x = np.frombuffer(raw, "<f8").reshape(-1, 2 if chans == "stereo" else 1)
    a = int(round(pre * SR))
    return x[a:a + int(round(dur * SR))].copy()


def db(v):
    return 10 ** (v / 20)


def fade(x, fin, fout):
    a, b = int(fin * SR), int(fout * SR)
    if a:
        x[:a] *= np.linspace(0, 1, a)[:, None]
    x[-b:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, b)))[:, None]
    return x


def trim(x, rel_db, pre=0.003):
    """Start the file pre seconds before the first sample above rel_db (relative to the peak)."""
    a = np.abs(x[:, 0])
    return x[max(0, int(np.argmax(a > a.max() * db(rel_db))) - int(pre * SR)):].copy()


def compress(x, ratio=2.2, max_gain=24.0, release=700.0):
    """Level the quiet tail against the spike by gain only (no waveform clipping)."""
    n = SR // 1000
    m = len(x) // n + 1
    a = np.pad(np.abs(x[:, 0]), (0, m * n - len(x))).reshape(m, n).max(1)
    e = 20 * np.log10(a / a.max() + 1e-9)
    e = np.maximum(np.maximum(e, np.roll(e, 1)), np.roll(e, -1))  # 1 ms look-ahead / hold
    for i in range(1, m):
        e[i] = max(e[i], e[i - 1] - release / 1000)               # dB per ms
    g = np.minimum(-e * (1 - 1 / ratio), max_gain)
    return x * db(np.interp(np.arange(len(x)), (np.arange(m) + 0.5) * n, g))[:, None]


def peak(x, level):
    return x * (db(level) / np.abs(x).max())


def loud(x, rms_db, cap_db=-1.0):
    """Match the loudest 50 ms RMS, but never exceed cap_db peak."""
    n = int(0.05 * SR)
    c = np.cumsum(np.concatenate([[0.0], (x[:, 0] ** 2)]))
    r = np.sqrt((c[n:] - c[:-n]).max() / n)
    return x * min(db(rms_db) / r, db(cap_db) / np.abs(x).max())


def save(name, x):
    if name.startswith("S_Boot_") and "--steps" not in sys.argv:
        return    # dull film recordings: the Game Animation Sample's own steps are better
    pcm = np.round(np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    wav = os.path.join(OUT, name + ".wav")            # lossless FLAC: the repository has no room left for LFS files
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-bitexact", "-compression_level", "8",
                    os.path.join(OUT, name + ".flac")], check=True)
    os.remove(wav)


def shot(name, src, t):
    # A real gunshot is one huge spike and a very quiet tail; bring the tail up.
    x = load(f"{RAW}/snm/raw/{src}.wav", t, 2.2, filt="highpass=f=35")
    x = compress(trim(x, -20, 0.002))
    save(name, peak(fade(x, 0.0005, 0.9), -1))


def mech(name, src, t, dur):
    x = load(f"{RAW}/snm/raw/{src}.wav", t, dur, filt="highpass=f=80")
    save(name, peak(fade(trim(x, -32), 0.002, 0.08), -3))


def film(path, t, dur, hp, denoise, fout):
    x = load(f"{RAW}/{path}", t, dur, filt=f"highpass=f={hp},afftdn=nr={denoise}:nf=-50,lowpass=f=12000")
    return fade(trim(x, -22), 0.002, fout)


def main():
    for i, t in enumerate((0.895, 6.275, 10.495), 1):
        shot(f"S_Pistol_Shot_{i:02d}", "X_38", t)
    for i, t in enumerate((1.395, 6.425, 10.645), 1):
        shot(f"S_Pistol_Shot_Front_{i:02d}", "X_39", t)

    mech("S_Pistol_Slide_Rack_01", "X_21", 0.62, 0.50)
    mech("S_Pistol_Slide_Rack_02", "X_21", 2.55, 0.50)
    mech("S_Pistol_Slide_Release_01", "X_15", 0.63, 0.35)
    mech("S_Pistol_Slide_Release_02", "X_16", 0.87, 0.35)
    mech("S_Pistol_Mag_In_01", "X_4", 0.80, 0.50)
    mech("S_Pistol_Mag_In_02", "X_4", 2.93, 0.50)
    mech("S_Pistol_Mag_Out_01", "X_5", 1.30, 0.55)
    mech("S_Pistol_Mag_Out_02", "X_5", 3.57, 0.55)
    mech("S_Pistol_DryFire_01", "X_18", 0.53, 0.30)
    mech("S_Pistol_DryFire_02", "X_19", 2.89, 0.30)

    hits = [("gallery_metal", t) for t in (8.44, 11.05, 17.01, 21.75)]
    hits += [("gallery_anvil", t) for t in (0.20, 3.84, 17.03)]
    for i, (src, t) in enumerate(hits, 1):
        save(f"S_Steel_Hit_{i:02d}", peak(film(f"sse/{src}.wav", t, 1.2, 100, 10, 0.5), -1))

    for i, (t, d) in enumerate(((9.28, 0.30), (15.66, 0.35), (19.65, 0.45), (21.49, 0.45), (22.78, 0.40)), 1):
        save(f"S_Casing_{i:02d}", peak(film("sse/shells357.wav", t, d, 300, 10, 0.12), -6))

    for i, t in enumerate((0.11, 4.29, 5.02, 13.81, 28.19, 29.57), 1):
        save(f"S_Boot_Walk_{i:02d}", loud(film("red/R10-50-Footsteps.wav", t, 0.34, 50, 14, 0.12), -20))
    heavy = [film("red/R10-49-Heavy.wav", t, 0.36, 50, 14, 0.14) for t in (0.53, 1.11, 1.64, 2.24, 2.86, 3.49)]
    for i, x in enumerate(heavy, 1):
        save(f"S_Boot_Run_{i:02d}", loud(x, -17))

    # Landing: both feet = two of the heavy steps, 18 ms apart, played 12 % slower (lower).
    for i, (a, b) in enumerate(((1, 5), (4, 0)), 1):
        d = int(0.018 * SR)
        x = np.zeros((d + max(len(heavy[a]), len(heavy[b])), 1))
        x[:len(heavy[a])] += loud(heavy[a], -17)
        x[d:d + len(heavy[b])] += 0.8 * loud(heavy[b], -17)
        n = int(len(x) * 1.12)
        x = np.interp(np.arange(n) / 1.12, np.arange(len(x)), x[:, 0])[:, None]
        save(f"S_Boot_Land_{i:02d}", loud(x, -13))

    # Wind: 24 s loop. The last 3 s of a 27 s cut are cross-faded (equal power) into the start.
    cut, over = 27 * SR, 3 * SR
    w = load(f"{RAW}/aporee/Egliseroute47.wav", 2.0, 27.0, chans="stereo", filt="highpass=f=40")[:cut]
    g = np.linspace(0, np.pi / 2, over)[:, None]
    loop = w[:cut - over].copy()
    loop[:over] = w[:over] * np.sin(g) + w[cut - over:] * np.cos(g)
    save("S_Wind_Field_Loop", loop * (db(-27) / np.sqrt((loop ** 2).mean())))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    RAW = os.path.abspath(sys.argv[1])
    OUT = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "--steps" else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets_src", "audio", "recorded")
    os.makedirs(OUT, exist_ok=True)
    main()
