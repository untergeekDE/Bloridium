#!/usr/bin/env python3
"""ab_e001_e003_report.py - robust offline analysis of the ab_e001_e003 takes.

The in-script quick-look estimators are snapshots (50 ms centroid window) or
jitter-contaminated (percentile trajectory depth counts ~50 Hz tracker noise
as crossings). This script re-analyses the saved raw npz takes with robust
sustain metrics:

  rms_db      RMS over the sustain (1.0-3.8 s)
  cent_med    median spectral centroid over 93 ms windows in the sustain
  cent_p10/p90  10th/90th percentile of the windowed centroids (spread)
  vib_rate    strongest trajectory-FFT peak in 0.2-10 Hz
  vib_amp     amplitude (semi) of that peak (band-limited vibrato depth)

Then it prints one table per sound: variant x wheel, Blofeld vs Iridium.

Usage: python3 scripts/ab_e001_e003_report.py [--sounds E001,E002,E003]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from bloridium import audio  # noqa: E402
from ab_a001_lfo import pitch_track  # noqa: E402

SR = audio.SAMPLERATE
RAW_DIR = REPO / "recordings/ab_e001_e003/raw"
LOG = REPO / "recordings/ab_e001_e003/log.jsonl"
NOTE_HZ = 261.63
SOUNDS = {
    "E001": ["current", "quarter", "stale", "eighth", "three16"],
    "E002": ["current", "struct", "user_quarter", "ca440", "ca455", "ca464"],
    "E003": ["current", "no_spurious"],
}
WHEELS = (0, 64, 127)


def sustain(x: np.ndarray, t0=1.0, t1=3.8) -> np.ndarray:
    return x[int(t0 * SR):int(t1 * SR)]


def windowed_centroids(x: np.ndarray, win_ms=93) -> np.ndarray:
    seg = sustain(x)
    win = int(win_ms / 1000 * SR)
    step = win // 2
    out = []
    for i in range(0, len(seg) - win + 1, step):
        w = np.hanning(win)
        X = np.abs(np.fft.rfft(seg[i:i + win] * w))
        f = np.fft.rfftfreq(win, 1 / SR)
        out.append((f * X).sum() / max(X.sum(), 1e-12))
    return np.asarray(out)


def rms_db(x: np.ndarray) -> float:
    seg = sustain(x)
    return float(20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-12))


def vib_fft(x: np.ndarray, lo=0.2, hi=10.0) -> tuple[float, float]:
    """Band-limited vibrato from the pitch trajectory: strongest FFT peak
    in [lo, hi] Hz -> (rate_hz, amplitude_semi)."""
    t = pitch_track(x.astype(np.float64), f0=NOTE_HZ)
    if len(t) < 128:
        return 0.0, 0.0
    y = t - t.mean()
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    f = np.fft.rfftfreq(len(y), 256 / SR)
    m = (f >= lo) & (f <= hi)
    if not m.any() or Y[m].max() <= 0:
        return 0.0, 0.0
    k = int(np.argmax(Y[m]))
    # amplitude of a sinusoid from a Hann-windowed rfft: amp ~ 2*|Y|/sum(win)
    amp = 2.0 * Y[m][k] / (len(y) / 2)
    return float(f[m][k]), float(amp)


def metrics(x: np.ndarray) -> dict:
    c = windowed_centroids(x)
    rate, amp = vib_fft(x)
    return {"rms_db": round(rms_db(x), 1),
            "cent_med": round(float(np.median(c)), 1),
            "cent_p10": round(float(np.percentile(c, 10)), 1),
            "cent_p90": round(float(np.percentile(c, 90)), 1),
            "vib_rate": round(rate, 2), "vib_amp": round(amp, 3)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sounds", default="E001,E002,E003")
    args = ap.parse_args(argv)
    out = {}
    for loc in args.sounds.split(","):
        variants = SOUNDS[loc]
        print(f"== {loc}", flush=True)
        hdr = (f"  {'variant':<13}{'w':>4} | {'bf cent':>16} | "
               f"{'irr cent':>16} | {'bf vib':>14} | {'irr vib':>14}")
        print(hdr, flush=True)
        for variant in variants:
            for w in WHEELS:
                p = RAW_DIR / f"{loc}_{variant}_{w}.npz"
                if not p.exists():
                    continue
                z = np.load(p)
                bf, irr = metrics(z["bf"]), metrics(z["irr"])
                out[f"{loc}/{variant}/{w}"] = {"bf": bf, "irr": irr}

                def cent(m):
                    return (f"{m['cent_med']:>7.1f} "
                            f"[{m['cent_p10']:.0f},{m['cent_p90']:.0f}]")

                def vib(m):
                    return f"{m['vib_amp']:>5.2f}@{m['vib_rate']:>5.2f}"

                print(f"  {variant:<13}{w:>4} | {cent(bf)} | {cent(irr)} | "
                      f"{vib(bf)} | {vib(irr)}", flush=True)
    (REPO / "recordings/ab_e001_e003/report.json").write_text(
        json.dumps(out, indent=1))
    print("saved report.json", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
