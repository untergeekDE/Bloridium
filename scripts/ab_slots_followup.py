#!/usr/bin/env python3
"""ab_slots_followup.py - user findings after the 0.7.7 import (2026-12-06).

1. A001 slot 300 / A002 slot 301: hard-wired Filter 1 Mod = LFO 1 raw 103 ->
   IRR row 21 (LFO 1 -> Filter1 Cutoff) at FULL amt_bipolar (0.882, display
   +76.4%). User: way too strong, ~8% display max; A002 also: BF 'Random'
   LFO shape vs Iridium 'S&H' needs a much higher rate to sound alike.
   Measurement: centroid trajectories (wobble depth + step rate) bf vs irr.
2. E002 slot 201: user reports NO vibrato when turning the physical mod
   wheel. Measurement with the user's PHYSICAL wheel at max - this script
   sends NO CC1 anywhere (only CC123 silence + CC7 to the Blofeld), so the
   Iridium take is gated purely by the physical wheel.

Log: recordings/ab_slots_followup/log.jsonl + raw npz (incl. the centroid
trajectories for offline step-rate analysis).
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

from bloridium import audio, blofeld_dump as bd, midi  # noqa: E402
import _measure as M  # noqa: E402
import measure_rf100 as R  # noqa: E402
from _device_tool import Iridium  # noqa: E402
from confirm_073_074 import (  # noqa: E402
    BLO_CH, IRR_CH, NOTE, bulk_get, mono,
)
from ab_e001_e003_report import vib_fft  # noqa: E402

SR = audio.SAMPLERATE
LOG_DIR = REPO / "recordings/ab_slots_followup"
RAW_DIR = LOG_DIR / "raw"
LOG = LOG_DIR / "log.jsonl"
NOTE_HZ = 261.63

# (loc, iridium slot, capture duration s, bf dump, discriminator)
TAKES = [
    ("A001", 300, 6.0, "dumps/banks/A/A001.bin",
     {"MatrixAmount21": 0.540, "MatrixAmount22": 0.544}),
    ("A002", 301, 6.0, "dumps/banks/A/A002.bin",
     {"MatrixAmount21": 0.540}),
    ("E002", 201, 4.0, "dumps/banks/E/E002.bin",
     {"MatrixAmount1": 0.5, "MatrixControlAmount1": 0.449}),
]


def centroid_traj(x: np.ndarray, t0=0.5, win_ms=93, hop_ms=46) -> np.ndarray:
    win, hop = int(win_ms / 1000 * SR), int(hop_ms / 1000 * SR)
    seg = x[int(t0 * SR):]
    w = np.hanning(win)
    out = []
    for i in range(0, max(len(seg) - win, 0) + 1, hop):
        X = np.abs(np.fft.rfft(seg[i:i + win] * w))
        f = np.fft.rfftfreq(win, 1 / SR)
        out.append((f * X).sum() / max(X.sum(), 1e-12))
    return np.asarray(out)


def step_rate(traj: np.ndarray, hop_ms=46) -> float:
    """S&H/random step estimate: count of |diff| above 2x MAD of the diffs."""
    if len(traj) < 8:
        return 0.0
    d = np.diff(traj)
    mad = float(np.median(np.abs(d - np.median(d))))
    thr = 2.0 * mad + 1e-9
    steps = int(np.sum(np.abs(d) > thr))
    return steps / (len(d) * hop_ms / 1000.0)


def traj_fft_hz(traj: np.ndarray, hop_ms=46, lo=0.05, hi=20.0):
    if len(traj) < 32:
        return (0.0, 0.0)
    y = traj - traj.mean()
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    f = np.fft.rfftfreq(len(y), hop_ms / 1000.0)
    m = (f >= lo) & (f <= hi)
    if not m.any() or Y[m].max() <= 0:
        return (0.0, 0.0)
    k = int(np.argmax(Y[m]))
    return round(float(f[m][k]), 3), round(float(Y[m][k]), 2)


def metrics(x: np.ndarray, hop_ms=46) -> dict:
    ct = centroid_traj(x)
    rate, amp = traj_fft_hz(ct, hop_ms=hop_ms)
    rate_v, amp_v = vib_fft(x)
    seg = x[int(0.5 * SR):]
    return {"cent_med": round(float(np.median(ct)), 1),
            "cent_p10": round(float(np.percentile(ct, 10)), 1),
            "cent_p90": round(float(np.percentile(ct, 90)), 1),
            "cent_step_hz": round(step_rate(ct, hop_ms=hop_ms), 2),
            "cent_fft": (rate, amp),
            "vib_rate": rate_v, "vib_amp": round(amp_v, 3),
            "rms_db": round(float(20 * np.log10(np.sqrt((seg ** 2).mean())
                                                  + 1e-12)), 1)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--takes", default="A001,A002,E002")
    ap.add_argument("--wheel", default=None, type=int,
                    help="CC1 value sent to BOTH devices after the loads "
                    "(measurement config); default: no CC1 at all (physical "
                    "wheel test)")
    args = ap.parse_args(argv)

    bl = midi.connect("blofeld")
    irr = Iridium()
    irr_midi = midi.connect("iridium")
    try:
        for loc, slot, dur, dump, disc in TAKES:
            if loc not in args.takes.split(","):
                continue
            sd = bd.parse_sndd((REPO / dump).read_bytes())["sdata"]
            print(f"== {loc} slot {slot} ({dur}s, CC1={'none' if args.wheel is None else args.wheel})",
                  flush=True)
            R.load_patch(irr, slot)
            time.sleep(0.5)
            irr.drain(quiet=0.3, max_s=3.0)
            got = bulk_get(irr, sorted(disc))
            print(f"   slot readback: {got} (want {disc})", flush=True)
            for s in (bl, irr_midi):
                for ch in range(16):
                    s.control_change(123, 0, channel=ch)
            for ch in range(16):
                bl.control_change(7, 127, channel=ch)
            if M.load_sndd_actual(bl, sd) is None:
                raise SystemExit("Blofeld readback failed")
            if args.wheel is not None:
                bl.control_change(1, args.wheel, channel=BLO_CH)
                irr_midi.control_change(1, args.wheel, channel=IRR_CH)
            time.sleep(0.2)
            bl.note_on(note=NOTE, velocity=100, channel=BLO_CH)
            irr_midi.note_on(note=NOTE, velocity=100, channel=IRR_CH)
            time.sleep(0.35)
            d = audio.record(duration=dur, channels=None)
            bl.note_off(note=NOTE, channel=BLO_CH)
            irr_midi.note_off(note=NOTE, channel=IRR_CH)
            time.sleep(0.15)
            RAW_DIR.mkdir(parents=True, exist_ok=True)
            np.savez(RAW_DIR / f"{loc}.npz",
                     bf=mono(d, "blofeld").astype(np.float32),
                     irr=mono(d, "iridium").astype(np.float32),
                     bf_ct=centroid_traj(mono(d, "blofeld")),
                     irr_ct=centroid_traj(mono(d, "iridium")))
            bf, ir = mono(d, "blofeld"), mono(d, "iridium")
            rec = {"sound": loc, "slot": slot,
                   "ts": time.strftime("%Y%m%d_%H%M%S"),
                   "bf": metrics(bf), "irr": metrics(ir)}
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with LOG.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"  bf : {rec['bf']}", flush=True)
            print(f"  irr: {rec['irr']}", flush=True)
    finally:
        bl.close()
        irr_midi.close()
        irr.close()
    print("done.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
