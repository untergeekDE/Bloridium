#!/usr/bin/env python3
"""measure_sh_lfo.py - Compare S&H LFO step rate: Blofeld vs Iridium.

For E098 "Enter the Matrix": LFO 2 is S&H, clocked to "1/32." (dotted 1/32),
routed via Filter 2 Mod Source (direct) -> Filter2 Cutoff.

The 0.8.0 BLO_LFO_BARS off-by-one fix corrected SyncRatio 24->25.
This script verifies the audible result.

SETUP (manual, before running):
  1. Load E098 on the Blofeld (bank E, program 98)
  2. Load slot 297 on the Iridium (already updated with the fix)
  3. Start MIDI clock (clocked LFO needs it) — e.g. from the DAW or:
     the Blofeld can generate clock in SINGLE mode (check Global menu)
  4. Blofeld audio -> Scarlett inputs 7/8
     Iridium audio -> Scarlett inputs 5/6

The script plays a note on both synths sequentially, records, and
estimates the S&H step rate from the spectral centroid trajectory.

Usage:
  python3 scripts/measure_sh_lfo.py
  python3 scripts/measure_sh_lfo.py --duration 10 --note 60
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from bloridium import audio, midi  # noqa: E402

SR = audio.SAMPLERATE
# User note 2026-12: Blofeld on Scarlett inputs 7/8 (0-based channels 6/7)
BLO_CH = (6, 7)
IRR_CH = (4, 5)  # Iridium on inputs 5/6 (0-based channels 4/5)


def centroid_trajectory(x: np.ndarray, sr: int, win_ms: float = 50.0,
                        hop_ms: float = 25.0) -> tuple[np.ndarray, np.ndarray]:
    """Spectral centroid over time. Returns (times_s, centroids_hz)."""
    win = int(win_ms * sr / 1000)
    hop = int(hop_ms * sr / 1000)
    n_frames = max(0, (len(x) - win) // hop + 1)
    if n_frames < 4:
        return np.array([]), np.array([])
    cents = np.zeros(n_frames)
    times = np.zeros(n_frames)
    window = np.hanning(win)
    freqs = np.fft.rfftfreq(win, 1 / sr)
    for i in range(n_frames):
        frame = x[i * hop:i * hop + win] * window
        X = np.abs(np.fft.rfft(frame))
        total = np.sum(X)
        cents[i] = np.sum(freqs * X) / total if total > 1e-10 else 0
        times[i] = (i * hop + win / 2) / sr
    return times, cents


def estimate_sh_step_rate(cents: np.ndarray, hop_ms: float = 25.0) -> dict:
    """Estimate S&H step rate from centroid trajectory.

    S&H produces stepped random values -> step edges in the centroid.
    Method 1: derivative peaks = step edges -> median interval -> rate.
    Method 2: autocorrelation -> dominant period.
    """
    if len(cents) < 8:
        return {"step_rate_hz": float("nan"), "autocorr_hz": float("nan"),
                "n_steps": 0}

    c = np.log2(np.maximum(cents, 20.0))
    c = c - np.mean(c)
    hop_s = hop_ms / 1000.0

    # Method 1: derivative peaks
    dc = np.diff(c)
    kernel = np.ones(3) / 3
    dc_smooth = np.convolve(dc, kernel, mode="same")
    threshold = np.std(dc_smooth) * 1.5
    peaks = []
    for i in range(1, len(dc_smooth) - 1):
        if (abs(dc_smooth[i]) > threshold
                and abs(dc_smooth[i]) >= abs(dc_smooth[i - 1])
                and abs(dc_smooth[i]) >= abs(dc_smooth[i + 1])):
            peaks.append(i)
    # Merge peaks < 30ms apart
    merged = []
    for p in peaks:
        if not merged or (p - merged[-1]) * hop_s > 0.030:
            merged.append(p)
    if len(merged) >= 2:
        intervals = np.diff(merged) * hop_s
        median_interval = np.median(intervals)
        step_rate = 1.0 / median_interval if median_interval > 0 else float("nan")
    else:
        step_rate = float("nan")

    # Method 2: autocorrelation
    n = len(c)
    ac = np.correlate(c, c, mode="full")[n - 1:]
    ac = ac / ac[0] if ac[0] > 0 else ac
    ac_hz = float("nan")
    for i in range(2, min(len(ac) - 1, n // 2)):
        if ac[i] > ac[i - 1] and ac[i] > ac[i + 1] and ac[i] > 0.1:
            period_s = i * hop_s
            ac_hz = 1.0 / period_s if period_s > 0 else float("nan")
            break

    return {
        "step_rate_hz": float(step_rate),
        "autocorr_hz": float(ac_hz),
        "n_steps": len(merged),
        "centroid_mean_hz": float(np.mean(cents)),
        "centroid_std_hz": float(np.std(cents)),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--duration", type=float, default=8.0)
    ap.add_argument("--note", type=int, default=60)
    ap.add_argument("--blo-ch", type=int, nargs=2, default=list(BLO_CH),
                    help="Blofeld audio channels 0-based (default: 6 7 = inputs 7/8)")
    ap.add_argument("--irr-ch", type=int, nargs=2, default=list(IRR_CH),
                    help="Iridium audio channels 0-based (default: 4 5 = inputs 5/6)")
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args(argv)

    print("=== S&H LFO step rate measurement ===")
    print(f"Blofeld audio ch: {args.blo_ch} (inputs {args.blo_ch[0]+1}/{args.blo_ch[1]+1})")
    print(f"Iridium audio ch: {args.irr_ch} (inputs {args.irr_ch[0]+1}/{args.irr_ch[1]+1})")
    print(f"Duration: {args.duration}s, Note: {args.note}")
    print()
    print("Make sure:")
    print("  1. E098 is loaded on the Blofeld")
    print("  2. Slot 297 is loaded on the Iridium")
    print("  3. MIDI clock is running (clocked LFO!)")
    print()
    input("Press Enter to start measurement...")

    blo = midi.connect("blofeld")
    irr = midi.connect("iridium")

    try:
        # Hygiene
        for s in (blo, irr):
            for ch in range(16):
                s.control_change(123, 0, channel=ch)
        for ch in range(16):
            blo.control_change(7, 127, channel=ch)
        # NOTE: do NOT send CC7 to Iridium (rdb-.mimap: CC7 = Filter1 Amount!)
        time.sleep(0.4)

        # Record Blofeld
        print(f"\nRecording BLOFELD ({args.duration}s)...", flush=True)
        blo.note_on(note=args.note, velocity=100, channel=blo.channel)
        time.sleep(0.15)
        d = audio.record(duration=args.duration, channels=None)
        blo.note_off(note=args.note, channel=blo.channel)
        blo_x = np.asarray(d[list(args.blo_ch), :], dtype=np.float64).mean(axis=0)
        print(f"  RMS: {np.sqrt(np.mean(blo_x**2)):.4f}")
        time.sleep(0.5)

        # Record Iridium (Part 1 = ch 5 0-based)
        print(f"Recording IRIDIUM ({args.duration}s)...", flush=True)
        irr.note_on(note=args.note, velocity=100, channel=5)
        time.sleep(0.15)
        d = audio.record(duration=args.duration, channels=None)
        irr.note_off(note=args.note, channel=5)
        irr_x = np.asarray(d[list(args.irr_ch), :], dtype=np.float64).mean(axis=0)
        print(f"  RMS: {np.sqrt(np.mean(irr_x**2)):.4f}")

        for s in (blo, irr):
            for ch in range(16):
                s.control_change(123, 0, channel=ch)
    finally:
        blo.close()
        irr.close()

    # Analyze
    print("\n=== Analysis ===")
    results = {}
    for name, x in (("blofeld", blo_x), ("iridium", irr_x)):
        times, cents = centroid_trajectory(x, SR)
        r = estimate_sh_step_rate(cents)
        results[name] = r
        print(f"\n{name.upper()}:")
        print(f"  Step rate (derivative):  {r['step_rate_hz']:.2f} Hz ({r['n_steps']} steps)")
        print(f"  Autocorr rate:           {r['autocorr_hz']:.2f} Hz")
        print(f"  Centroid mean:           {r['centroid_mean_hz']:.0f} Hz")
        print(f"  Centroid std:            {r['centroid_std_hz']:.0f} Hz")

    # Compare
    print("\n=== Comparison ===")
    blo_rate = results["blofeld"]["step_rate_hz"]
    irr_rate = results["iridium"]["step_rate_hz"]
    blo_ac = results["blofeld"]["autocorr_hz"]
    irr_ac = results["iridium"]["autocorr_hz"]

    if not (np.isnan(blo_rate) or np.isnan(irr_rate)):
        ratio = irr_rate / blo_rate if blo_rate > 0 else float("nan")
        print(f"  Step rate:  BLO {blo_rate:.2f} Hz  |  IRR {irr_rate:.2f} Hz  |  ratio {ratio:.3f}")
        if 0.8 <= ratio <= 1.25:
            print(f"  ✓ MATCH (within 25%)")
        else:
            print(f"  ✗ MISMATCH")
    if not (np.isnan(blo_ac) or np.isnan(irr_ac)):
        ratio_ac = irr_ac / blo_ac if blo_ac > 0 else float("nan")
        print(f"  Autocorr:   BLO {blo_ac:.2f} Hz  |  IRR {irr_ac:.2f} Hz  |  ratio {ratio_ac:.3f}")

    # Save
    out = args.output or REPO / "recordings" / "sh_lfo_E098.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    results["note"] = args.note
    results["duration"] = args.duration
    out.write_text(json.dumps(results, indent=2))
    print(f"\nResults: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
