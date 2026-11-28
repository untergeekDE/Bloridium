#!/usr/bin/env python3
"""Probe: which matrix Dst value is really 'Filter1 Cutoff' on OS 4.1.0b2?

User knowledge (2026-11-27): in patch 300 (A001) the filter env is routed
via the mod matrix to the DF; re-pointing the routing to Filter 1 makes the
env affect Filter 1. Our written Dst 109 ('Filter1 Cutoff', from older
export enums) measured inert in A9 - suspect: renumbered enum on SOM2.

Part 1: verified Filter1EnvAmount sweep in the PURE init context (no
converter matrix rows at all) - does the hard-wired param carry the sustain
when nothing interferes?

Part 2: matrix row Src=Filter1 Env (static at sustain 1.0), Amount 0.95,
sweep Dst 100..135; the Dst where the sustained centroid moves is the real
filter-cutoff destination. Audio is the ground truth.

Usage: python3 scripts/probe_matrix_dst.py --run
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from bloridium import audio, midi  # noqa: E402
import _measure as M  # noqa: E402
import measure_rf100 as R  # noqa: E402
from _device_tool import Iridium  # noqa: E402

SR = audio.SAMPLERATE
LOG = REPO / "recordings/probe_matrix_dst.jsonl"
DUR, PRE = 3.5, 0.2

SETUP = [
    ("Osc1WaveformShape", 0.0),     # Saw
    ("Filter12Type", 4.0),           # 24dB sat. LP
    ("Filter1CutOff", 0.511),        # 440 Hz
    ("Filter1Reso", 0.0),
    ("Filter1EnvAttack", 0.0),
    ("Filter1EnvDecay", 1.0),        # long decay
    ("Filter1EnvSustain", 1.0),
    ("Filter1EnvRelease", 0.5),
    ("Filter1EnvAmount", 0.5),       # neutral for part 2
    ("FX1Type", 0.0), ("FX2Type", 0.0), ("FX1Bypass", 0.0), ("FX2Bypass", 0.0),
]


def verified_set(irr, pairs, tries=3):
    bad = None
    for _ in range(tries):
        irr.set_many(pairs)
        time.sleep(0.2)
        bad = []
        for k, v in pairs:
            try:
                g = irr.get(k)
            except Exception:
                bad.append((k, "read error"))
                continue
            if abs(g - v) > 5e-3:
                bad.append((k, g))
        if not bad:
            return True
        time.sleep(0.5)
    print(f"  WARN set failed: {bad[:4]}", flush=True)
    return False


def cent_rms(x):
    a = int(1.0 * SR)
    x = x[a:]
    win = 4800
    vals = []
    for i in range(0, max(0, len(x) - win + 1), 2400):
        seg = x[i:i + win] * np.hanning(win)
        X = np.abs(np.fft.rfft(seg))
        f = np.fft.rfftfreq(win, 1 / SR)
        vals.append((f * X).sum() / max(X.sum(), 1e-12))
    rms = float(np.sqrt(np.mean(x ** 2)))
    return (float(np.mean(vals)) if vals else 0.0), rms


def run():
    irr = Iridium()
    bl = midi.connect("blofeld")
    try:
        irr.cmd("init-patch", wait=0.8)
        time.sleep(1.2)
        if not verified_set(irr, SETUP):
            raise SystemExit("setup failed, power-cycle the Iridium")
        # part 1: pure-init env amount sweep, verified
        print("== part 1: Filter1EnvAmount in pure init (no matrix rows)", flush=True)
        base_c = None
        for v in (0.5, 0.7, 1.0):
            if not verified_set(irr, [("Filter1EnvAmount", v)]):
                continue
            d = M.capture(bl, irr, note=60, vel=100, dur=DUR, pre=PRE)
            ix = np.mean(d[list(audio.CHANNELS["iridium"]), :], axis=0)
            c, r = cent_rms(ix)
            if base_c is None:
                base_c = c
            print(f"  Filter1EnvAmount {v}: centroid {c:7.1f} Hz (rms {r:.4f})", flush=True)
            LOG.open("a").write(json.dumps(
                {"kind": "env_init", "amount": v, "cent": round(c, 1),
                 "rms": round(r, 5)}) + "\n")
        verified_set(irr, [("Filter1EnvAmount", 0.5)])
        # part 2: dst hunt
        print("== part 2: matrix row Src=FilterEnv(2), Amount 0.95, sweep Dst", flush=True)
        movers = []
        for dst in range(100, 136):
            if not verified_set(irr, [("MatrixSrc1", 2.0), (f"MatrixDst1", float(dst)),
                                     ("MatrixOnOff1", 1.0), ("MatrixAmount1", 0.95)]):
                print(f"  dst {dst}: SET FAILED", flush=True)
                continue
            d = M.capture(bl, irr, note=60, vel=100, dur=DUR, pre=PRE)
            ix = np.mean(d[list(audio.CHANNELS["iridium"]), :], axis=0)
            c, r = cent_rms(ix)
            moved = abs(c - base_c) > 120 and 1e-4 < r < 0.5
            if moved:
                movers.append((dst, c, r))
            print(f"  dst {dst:3d}: centroid {c:7.1f} Hz (rms {r:.4f})"
                  f"{'   <-- MOVER' if moved else ''}", flush=True)
            LOG.open("a").write(json.dumps(
                {"kind": "dst_hunt", "dst": dst, "cent": round(c, 1),
                 "rms": round(r, 5), "mover": moved}) + "\n")
        # direction check on movers with amount 0.05 (should darken)
        for dst, c, r in movers:
            if not verified_set(irr, [("MatrixAmount1", 0.05)]):
                continue
            d = M.capture(bl, irr, note=60, vel=100, dur=DUR, pre=PRE)
            ix = np.mean(d[list(audio.CHANNELS["iridium"]), :], axis=0)
            c2, r2 = cent_rms(ix)
            print(f"  mover dst {dst}: amount 0.95 -> {c:.1f} Hz, "
                  f"amount 0.05 -> {c2:.1f} Hz "
                  f"({'cutoff-like (darkens)' if c2 < c - 100 else 'other'})", flush=True)
        verified_set(irr, [("MatrixOnOff1", 0.0), ("MatrixAmount1", 0.5),
                           ("MatrixDst1", 0.0), ("MatrixSrc1", 0.0)])
    finally:
        try:
            irr.cmd("load-patch 200", wait=0.6)
        except Exception:
            pass
        irr.close()
        bl.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if args.run:
        run()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
