#!/usr/bin/env python3
"""A9: LFO -> Filter 1 Cutoff depth, Blofeld vs Iridium.

Motivation (2026-11-26, docs/research/A001-LFO-2026-11-26.md): on A001 the
converted LFO->F1 Cutoff row (raw 103 -> amount 0.654) wobbles the Iridium
brightness by ~9.6 dB while the Blofeld shows NO LFO component at all. The
cutoff-mod depth was never calibrated (A8 covered Pitch destinations only).

Setup (INIT framework, mirrors calib_lfo_pitch.py): init A066, Osc1 SAW
(a sine has no harmonics - the filter would be invisible), F1 = LP 24 dB,
cutoff raw 64 (440 Hz, audibly filters the 261 Hz saw), resonance 0,
keytrack neutral, env amount neutral, FX off, LFO1 Sine raw 40 (Blofeld
~2.6 Hz, converted Iridium ~1.1 Hz), fade neutral.

Two Blofeld paths at the same raw amounts:
  direct : Filter 1 Mod Source = LFO 1, Filter 1 Mod Amount = raw (89/90)
           -> Iridium hard-wired row 21 (dst 109 'Filter1 Cutoff')
  matrix : Mod 1 = LFO 1 -> F1 Cutoff, Amount = raw (261..263)

Measure: centroid trajectory (50 ms window / 25 ms hop), depth = p2p in dB
(percentiles 5/95) and the lock-in depth at the dominant modulation peak.

Usage:
    python3 scripts/calib_lfo_cutoff.py --check
    python3 scripts/calib_lfo_cutoff.py --run
    python3 scripts/calib_lfo_cutoff.py --report
Writes recordings/lfo_cutoff_calib.jsonl.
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

LOG = REPO / "recordings/lfo_cutoff_calib.jsonl"
SR = audio.SAMPLERATE
SPEED_RAW = 40
DUR, PRE = 8.0, 0.25
AMOUNTS = [64, 74, 80, 88, 96, 103, 112, 120, 127]  # 64 = neutral
VARIANTS = ("direct", "matrix")


def base_sdata(variant: str, amount: int, speed: int = SPEED_RAW) -> bytes:
    """Init A066 + single saw + F1 at 440 Hz + one active cutoff mod path.

    Row 2 always carries a tiny reference vibrato (LFO1 -> Pitch, raw 74 =
    +10 steps, ~0.07 semi - inaudible): its heterodyne trajectory gives the
    exact LFO rate per side, so the cutoff depth can be measured as a
    lock-in at that rate. Without it, slow drift (0.4 Hz) masquerades as
    "depth" (first A9 round 2026-11-26: IR p2p flat 2.5-5 dB at EVERY
    amount including neutral).
    """
    b = {8: 2, 24: 0, 40: 0, 61: 127, 62: 0, 63: 0, 64: 0, 65: 0,
         77: 1, 78: 64, 80: 0, 86: 64, 87: 64, 89: 0, 97: 0,
         128: 0, 129: 0, 144: 0, 145: 0,
         6: 0, 10: 0, 50: 0, 109: 0, 123: 0,
         160: 0, 161: speed, 163: 0, 164: 0, 165: 0, 166: 0, 167: 64}
    for m in range(16):          # clear all init matrix rows
        b[261 + 3 * m] = 0
    # reference row (slot 2): LFO 1 -> Pitch, +6 raw steps
    b[264] = 1                   # Mod 2 Source = LFO 1
    b[265] = 0                   # Mod 2 Destination = Pitch
    b[266] = 74
    if variant == "direct":
        b[89] = 1                # Filter 1 Mod Source = LFO 1
        b[90] = amount           # Filter 1 Mod Amount (bipolar, 64 = 0)
    else:
        b[261] = 1               # Mod 1 Source = LFO 1
        b[262] = 20              # Mod 1 Destination = F1 Cutoff
        b[263] = amount
    return with_overrides(P.load_init()["sdata"], b)


def centroid_track(x: np.ndarray, win: int = 2400, hop: int = 1200) -> np.ndarray:
    n = max(0, (len(x) - win) // hop)
    out = np.empty(n)
    for i in range(n):
        seg = x[i * hop:i * hop + win] * np.hanning(win)
        X = np.abs(np.fft.rfft(seg))
        f = np.fft.rfftfreq(win, 1 / SR)
        out[i] = float((f * X).sum() / max(X.sum(), 1e-12))
    return out


def lfo_rate_from_pitch(x: np.ndarray, f0: float = 261.63,
                         lo: float = 0.5, hi: float = 5.0) -> float:
    """LFO rate (Hz) from the reference vibrato in the pitch trajectory.

    Band-limited peak search excludes slow drift (< 0.5 Hz) and artifacts.
    """
    from ab_a001_lfo import pitch_track
    traj = pitch_track(x, f0=f0)          # hop 256 -> 187.5 Hz frame rate
    if len(traj) < 16:
        return 0.0
    y = traj - traj.mean()
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    f = np.fft.rfftfreq(len(y), 256 / SR)
    m = (f >= lo) & (f <= hi)
    if not m.any():
        return 0.0
    fm, Ym = f[m], Y[m]
    k = int(np.argmax(Ym))
    if 0 < k < len(fm) - 1:
        a, b, c = Ym[k - 1], Ym[k], Ym[k + 1]
        den = a - 2 * b + c
        d = 0.5 * (a - c) / den if abs(den) > 1e-12 else 0.0
        return float(fm[k] + d * (fm[1] - fm[0]))
    return float(fm[k])


def cent_lockin(cent: np.ndarray, rate: float) -> float:
    """Synchronous centroid depth (dB) at the LFO rate - drift is orthogonal."""
    if len(cent) < 8 or rate <= 0:
        return 0.0
    frame_s = 1200 / SR
    y = cent - cent.mean()
    t = np.arange(len(cent)) * frame_s
    c = np.cos(2 * np.pi * rate * t)
    s = np.sin(2 * np.pi * rate * t)
    amp = 2 * abs(np.sum(y * (c - 1j * s))) / len(y)
    base = float(cent.mean())
    return float(20 * np.log10(max(base + amp, 20.0) / max(base - amp, 20.0)))


def cent_p2p(cent: np.ndarray) -> float:
    if len(cent) < 8:
        return 0.0
    lo, hi = float(np.percentile(cent, 5)), float(np.percentile(cent, 95))
    return float(20.0 * np.log10(max(hi, 20.0) / max(lo, 20.0)))


def detect_lfo_slots(ov: dict) -> list[int]:
    """All matrix slots whose source is LFO 1 (reference + test row)."""
    out = []
    for n in range(1, 41):
        src = ov.get(f"MatrixSrc{n}")
        if src and abs(src[0] - 7.0) < 1e-6:
            out.append(n)
    return out


def check() -> None:
    for variant in VARIANTS:
        ov = overrides_for(base_sdata(variant, 103))
        mat = {k: (round(v[0], 3), v[1]) for k, v in sorted(ov.items())
               if k.startswith("Matrix") and "Amount" in k or
               (k.startswith("Matrix") and ("Src" in k or "Dst" in k))}
        print(f"--- {variant} amount 103 -> converted rows:")
        for k in sorted(ov):
            if k.startswith("MatrixSrc") or k.startswith("MatrixDst"):
                print(f"  {k} = {ov[k][0]}  {ov[k][1]}")
        for k in sorted(ov):
            if k.startswith("MatrixAmount"):
                print(f"  {k} = {ov[k][0]:.4f}")


def run(amounts: list[int]) -> None:
    init_vals = base_values()
    base_sd = base_sdata("matrix", 64)
    base_ov = overrides_for(base_sd)
    irr = Iridium()
    bl = midi.connect("blofeld")
    state = IridiumState(irr, base_ov, init_vals)
    irr.cmd("init-patch", wait=0.8)
    time.sleep(1.2)                       # QUIR answers with garbage right after
    crit = [(k, v[0]) for k, v in sorted(base_ov.items())
            if k.startswith(("Matrix", "Lfo"))]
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
        for variant in VARIANTS:
            for amount in amounts:
                sd = base_sdata(variant, amount)
                actual = M.load_sndd_actual(bl, sd)
                if actual is None:
                    print(f"SKIP {variant} {amount}: no Blofeld readback", flush=True)
                    continue
                ov = overrides_for(actual)
                state.apply(state.desired(ov))
                for slot in detect_lfo_slots(ov):
                    row_pairs = [(k, v[0]) for k, v in sorted(ov.items())
                                 if k.startswith(("MatrixSrc", "MatrixDst",
                                                  "MatrixOnOff", "MatrixAmount",
                                                  "MatrixControl"))
                                 and k.endswith(str(slot))]
                    bad = verify_params(irr, row_pairs)
                    if bad:
                        irr.set_many(row_pairs)
                        time.sleep(0.15)
                        bad = verify_params(irr, row_pairs)
                    if bad:
                        print(f"  WARN {variant} {amount}: row {slot} not "
                              f"confirmed: {bad}", flush=True)
                apply_fx(irr, {"kind": "effect"})
                time.sleep(0.15)
                d = M.capture(bl, irr, note=60, vel=100, dur=DUR, pre=PRE)
                bx = np.mean(d[list(audio.CHANNELS["blofeld"]), :], axis=0)
                ix = np.mean(d[list(audio.CHANNELS["iridium"]), :], axis=0)
                rcb = lfo_rate_from_pitch(bx)
                rci = lfo_rate_from_pitch(ix)
                cb = centroid_track(bx)
                ci = centroid_track(ix)
                lb = cent_lockin(cb, rcb)
                li = cent_lockin(ci, rci)
                pb = cent_p2p(cb)
                pi = cent_p2p(ci)
                rb, ri = rcb, rci
                mat = {k: round(v[0], 4) for k, v in ov.items()
                       if k.startswith("MatrixAmount")}
                row = {"kind": "row", "variant": variant, "raw": amount,
                       "depth_b": round(lb, 3), "depth_i": round(li, 3),
                       "p2p_b": round(pb, 3), "p2p_i": round(pi, 3),
                       "rate_b": round(rb, 3), "rate_i": round(ri, 3),
                       "conv_amounts": mat}
                rows.append(row)
                with LOG.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"  {variant:6s} raw {amount:3d}  BF lock {lb:5.2f} dB "
                      f"@ {rb:4.2f} Hz (p2p {pb:5.2f})  IR lock {li:5.2f} dB "
                      f"@ {ri:4.2f} Hz (p2p {pi:5.2f})  conv {mat}", flush=True)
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
    out = ["# A9 — LFO->F1 Cutoff depth: Blofeld vs Iridium (2026-11-26)", "",
           "Init A066, Osc1 Saw, F1 LP24 @ 440 Hz (raw 64), resonance 0,",
           "keytrack/env neutral, FX off, LFO1 Sine raw 40 (BF ~2.6 Hz,",
           "IR ~1.1 Hz), note 60. depth = centroid p2p dB (5/95 percentiles),",
           "lock = synchronous depth at the dominant rate.", ""]
    for variant in VARIANTS:
        rs = [r for r in rows if r.get("variant") == variant]
        if not rs:
            continue
        out += [f"## {variant}", "",
                "| raw | BF lock dB | BF rate | BF p2p | IR lock dB | IR rate | IR p2p |",
                "|---:|---:|---:|---:|---:|---:|---:|"]
        for r in sorted(rs, key=lambda r: r["raw"]):
            out.append(f"| {r['raw']} | {r['depth_b']:.2f} | {r['rate_b']:.2f} | "
                       f"{r['p2p_b']:.2f} | {r['depth_i']:.2f} | {r['rate_i']:.2f} | "
                       f"{r['p2p_i']:.2f} |")
        out.append("")
    text = "\n".join(out)
    print(text)
    (REPO / "docs/research/LFO-CUTOFF-CALIB-2026-11-26.md").write_text(text + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--amounts", default=",".join(str(a) for a in AMOUNTS))
    args = ap.parse_args()
    if args.check:
        check()
    if args.run:
        run([int(a) for a in args.amounts.split(",")])
    if args.report:
        report()
    if not (args.check or args.run or args.report):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
