#!/usr/bin/env python3
"""A10: Filter 1 Env Amount -> static cutoff shift, Blofeld vs Iridium.

Motivation (2026-11-26, docs/research/A001-LFO-2026-11-26.md + A9): on A001
the Iridium shows a 9.6 dB brightness wobble at the LFO rate that is NOT the
cutoff-mod row (A9 measured that row inert at A001's amount). Prime suspect:
the STATIC cutoff position, set by base cutoff + Filter 1 Env Amount x
sustain - and the env-amount scale was never calibrated (the 0.6.5 bipolar
experiment was ear-reverted in 0.6.7, the "clean scale test" stayed open in
TODO_MEASURE since 2026-11-22).

Setup (INIT framework): init A066, Osc1 Saw, F1 LP24, cutoff raw 64 (440 Hz),
resonance 0, keytrack neutral, sustain 127 (full), FX off, no LFO rows.
Sweep Filter 1 Env Amount raw (bipolar, 64 = neutral). Both devices receive
their converted values (shipped converter). Measure the sustained centroid
(skip the first 1.5 s) - the static spectral position.

Round 2 (--irr-sweep): set Iridium Filter1EnvAmount directly
(0.50 .. 1.00, bypassing the converter) to build the IR calibration curve;
the Blofeld stays at its raw sweep -> the matching IR norm per raw amount
can be read off both curves.

Usage:
    python3 scripts/calib_filter_env.py --run           # converter sweep
    python3 scripts/calib_filter_env.py --run --irr-sweep
    python3 scripts/calib_filter_env.py --report
Writes recordings/filter_env_calib.jsonl.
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
import _measure as M  # noqa: E402
import profile_init_sweep as P  # noqa: E402
from profile_todo_measure import (  # noqa: E402
    IridiumState, apply_fx, base_values, overrides_for, with_overrides,
)
from _device_tool import Iridium  # noqa: E402
from calib_lfo_pitch import verify_params  # noqa: E402

LOG = REPO / "recordings/filter_env_calib.jsonl"
SR = audio.SAMPLERATE
DUR, PRE, SKIP_S = 5.0, 0.2, 1.5
AMOUNTS = [64, 74, 80, 88, 96, 100, 103, 112, 120, 127]  # 64 = neutral
IRR_NORMS = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 1.00]


def base_sdata(env_amount: int) -> bytes:
    """Init A066 + single saw + F1 at 440 Hz + full sustain + env amount only."""
    b = {8: 2, 24: 0, 40: 0, 61: 127, 62: 0, 63: 0, 64: 0, 65: 0,
         77: 1, 78: 64, 80: 0, 86: 64, 87: env_amount, 89: 0, 97: 0,
         128: 0, 129: 0, 144: 0, 145: 0,
         6: 0, 10: 0, 50: 0, 109: 0, 123: 0,
         160: 0, 161: 40, 163: 0, 164: 0, 165: 0, 166: 0, 167: 64,
         199: 0, 201: 32, 202: 127, 203: 0, 204: 127}  # FE: fast attack, sustain 127
    for m in range(16):          # clear all init matrix rows
        b[261 + 3 * m] = 0
    return with_overrides(P.load_init()["sdata"], b)


def sustained_centroid(x: np.ndarray, skip_s: float = SKIP_S,
                       win: int = 4800, hop: int = 2400) -> float:
    """Mean spectral centroid of the sustained part (static filter position)."""
    a = int(skip_s * SR)
    x = x[a:] if a < len(x) else x[:0]
    if len(x) < win:
        return 0.0
    vals = []
    for i in range(0, len(x) - win + 1, hop):
        seg = x[i:i + win] * np.hanning(win)
        X = np.abs(np.fft.rfft(seg))
        f = np.fft.rfftfreq(win, 1 / SR)
        vals.append(float((f * X).sum() / max(X.sum(), 1e-12)))
    return float(np.mean(vals)) if vals else 0.0


def run(irr_sweep: bool) -> None:
    init_vals = base_values()
    base_sd = base_sdata(64)
    base_ov = overrides_for(base_sd)
    irr = Iridium()
    bl = midi.connect("blofeld")
    state = IridiumState(irr, base_ov, init_vals)
    irr.cmd("init-patch", wait=0.8)
    time.sleep(1.2)
    crit = [(k, v[0]) for k, v in sorted(base_ov.items())
            if k.startswith(("Matrix", "Lfo", "Filt", "Filter"))]
    bad = None
    for attempt in range(4):
        irr.set_many(crit)
        time.sleep(0.25)
        bad = verify_params(irr, crit)
        if not bad:
            break
        print(f"  base apply retry {attempt + 1}: bad={bad[:4]}", flush=True)
        time.sleep(0.8)
    if bad:
        raise SystemExit(f"base application failed, power-cycle: {bad[:6]}")
    rows = []
    try:
        if not irr_sweep:
            # converter sweep: Blofeld raw -> shipped IR mapping
            for amount in AMOUNTS:
                sd = base_sdata(amount)
                actual = M.load_sndd_actual(bl, sd)
                if actual is None:
                    print(f"SKIP {amount}: no Blofeld readback", flush=True)
                    continue
                ov = overrides_for(actual)
                state.apply(state.desired(ov))
                apply_fx(irr, {"kind": "effect"})
                time.sleep(0.15)
                d = M.capture(bl, irr, note=60, vel=100, dur=DUR, pre=PRE)
                bx = np.mean(d[list(audio.CHANNELS["blofeld"]), :], axis=0)
                ix = np.mean(d[list(audio.CHANNELS["iridium"]), :], axis=0)
                cb, ci = sustained_centroid(bx), sustained_centroid(ix)
                row = {"kind": "row", "mode": "converter", "raw": amount,
                       "cent_b": round(cb, 1), "cent_i": round(ci, 1),
                       "irr_env": round(ov.get("Filter1EnvAmount", (0,))[0], 4)}
                rows.append(row)
                with LOG.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"  raw {row['raw']:3d}  BF cent {row['cent_b']:7.1f} Hz  "
                      f"IR cent {row['cent_i']:7.1f} Hz  (IR env {row['irr_env']})",
                      flush=True)
        else:
            # IR calibration sweep: set Filter1EnvAmount directly; Blofeld
            # sweeps its raw amounts in parallel -> two curves to match
            for amount, inorm in zip(AMOUNTS, IRR_NORMS):
                sd = base_sdata(amount)
                actual = M.load_sndd_actual(bl, sd)
                if actual is None:
                    print(f"SKIP {amount}: no Blofeld readback", flush=True)
                    continue
                irr.set_many([("Filter1EnvAmount", inorm)])
                time.sleep(0.1)
                apply_fx(irr, {"kind": "effect"})
                d = M.capture(bl, irr, note=60, vel=100, dur=DUR, pre=PRE)
                bx = np.mean(d[list(audio.CHANNELS["blofeld"]), :], axis=0)
                ix = np.mean(d[list(audio.CHANNELS["iridium"]), :], axis=0)
                cb, ci = sustained_centroid(bx), sustained_centroid(ix)
                row = {"kind": "row", "mode": "irr_sweep", "raw": amount,
                       "cent_b": round(cb, 1), "cent_i": round(ci, 1),
                       "irr_env": inorm}
                rows.append(row)
                with LOG.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"  raw {row['raw']:3d}  BF cent {row['cent_b']:7.1f} Hz  "
                      f"IR cent {row['cent_i']:7.1f} Hz  (IR env {row['irr_env']})",
                      flush=True)
    finally:
        try:
            irr.cmd("load-patch 200", wait=0.6)
        except Exception:
            pass
        irr.close()
        bl.close()
    print(f"\n{len(rows)} rows -> {LOG}")


def report() -> None:
    rows = [json.loads(l) for l in LOG.read_text().splitlines()
            if l.strip().startswith("{") and '"row"' in l]
    print(f"{'raw':>4} {'BF cent':>9} {'IR cent':>9} {'IR env':>7}  mode")
    for r in rows:
        print(f"{r['raw']:>4} {r['cent_b']:>9.1f} {r['cent_i']:>9.1f} "
              f"{r['irr_env']:>7.3f}  {r.get('mode')}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--irr-sweep", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    if args.run:
        run(args.irr_sweep)
    if args.report:
        report()
    if not (args.run or args.report):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
