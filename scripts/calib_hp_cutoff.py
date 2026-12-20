#!/usr/bin/env python3
"""calib_hp_cutoff.py - Calibrate HP filter cutoff: Blofeld HP 12dB vs Iridium 24dB HP.

Problem: The Iridium FILTER12_TYPE has no 12dB HP — only 24dB HP. The steeper
slope changes the perceived cutoff point. This script measures the actual
spectral centroid for both devices across a range of cutoff values, then
derives a compensation curve.

Method:
  - User sets up INIT patches manually (F2=HP, F1=Bypass, Saw osc)
  - Script automatically sweeps F2 cutoff via MIDI CC (Blofeld) / QUIR (Iridium)
  - Measures spectral centroid + low-band energy of the output
  - HP filter removes lows -> centroid rises with cutoff
  - Compare trajectories -> derive offset curve

Usage:
  python3 scripts/calib_hp_cutoff.py --check     # verify connections
  python3 scripts/calib_hp_cutoff.py --run       # run measurement (auto sweep)
  python3 scripts/calib_hp_cutoff.py --report    # show results

Writes recordings/hp_cutoff_calib.jsonl.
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
from _device_tool import Iridium  # noqa: E402

SR = audio.SAMPLERATE
LOG = REPO / "recordings" / "hp_cutoff_calib.jsonl"

# User note: Blofeld on Scarlett inputs 7/8 (0-based channels 6/7)
BLO_CH = (6, 7)
IRR_CH = (4, 5)

NOTE = 60
DUR = 1.5
# Cutoff raw values to sweep (avoid extremes where filter is fully open/closed)
CUTOFF_RAWS = [16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112]

# Blofeld MIDI CC for Filter 2 Cutoff
BLO_F2_CUTOFF_CC = 80


def spectral_centroid(x: np.ndarray, sr: int) -> float:
    """Energy-weighted mean frequency of the signal."""
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    if len(x) < 128:
        return 0.0
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    total = np.sum(X)
    return float(np.sum(f * X) / total) if total > 1e-10 else 0.0


def band_energy_db(x: np.ndarray, flo: float, fhi: float, sr: int) -> float:
    """Energy in a frequency band, in dB."""
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    mask = (f >= flo) & (f < fhi)
    e = float(np.sqrt(np.sum(X[mask] ** 2)))
    return 20 * np.log10(e + 1e-12)


def log_record(rec: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def blofeld_cutoff_norm(raw: int) -> float:
    """Blofeld cutoff raw 0..127 -> normalized 0..1 (same curve as qpat_map)."""
    from bloridium import qpat_map
    return qpat_map.blofeld_cutoff_norm(raw)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify connections only")
    ap.add_argument("--run", action="store_true", help="run the measurement")
    ap.add_argument("--report", action="store_true", help="show logged results")
    args = ap.parse_args(argv)

    if args.report:
        if not LOG.exists():
            print("no log file yet")
            return 1
        print(f"=== HP cutoff calibration results ({LOG}) ===")
        for line in LOG.read_text().splitlines():
            r = json.loads(line)
            print(f"  raw {r['cutoff_raw']:3d}: BLO centroid {r['blo_centroid']:7.1f} Hz  "
                  f"IRR centroid {r['irr_centroid']:7.1f} Hz  "
                  f"delta {r['irr_centroid'] - r['blo_centroid']:+7.1f} Hz")
        return 0

    blo = midi.connect("blofeld")

    try:
        # Hygiene
        for ch in range(16):
            blo.control_change(123, 0, channel=ch)
        for ch in range(16):
            blo.control_change(7, 127, channel=ch)
        time.sleep(0.4)

        if args.check:
            print("Connections OK")
            blo.note_on(note=NOTE, velocity=100, channel=blo.channel)
            time.sleep(0.2)
            d = audio.record(duration=0.5, channels=None)
            blo.note_off(note=NOTE, channel=blo.channel)
            rms = max(np.sqrt(np.mean(d[c]**2)) for c in range(min(10, d.shape[0])))
            print(f"Blofeld level: {rms:.4f} ({20*np.log10(rms+1e-12):.1f} dB)")
            return 0

        if not args.run:
            ap.print_help()
            return 0

        print("=== HP cutoff calibration ===")
        print(f"Sweeping {len(CUTOFF_RAWS)} cutoff values, {DUR}s per measurement")
        print()
        print("SETUP REQUIRED (manual, one-time):")
        print("  Blofeld: INIT patch, Osc1=Saw, F1=Bypass, F2=HP 12dB, reso=0")
        print("  Iridium: INIT patch, Osc1=Saw, F1=Bypass, F2=24dB HP, reso=0")
        print("  Both: no env/mod on F2 cutoff, keytrack=0")
        print()
        print("The script will automatically sweep F2 cutoff on both devices.")
        print()
        input("Press Enter when both devices are ready...")

        # Connect to Iridium via QUIR for automated cutoff control
        print("Connecting to Iridium QUIR...", flush=True)
        irr_q = Iridium()
        irr_q.drain(quiet=0.2, max_s=2.0)

        # Resolve Filter2CutOff pid
        r = irr_q.cmd("find-pid Filter2CutOff", wait=0.4, timeout=2.0)
        m = re.search(r"pid (\d+)", r)
        if not m:
            print(f"ERROR: cannot resolve Filter2CutOff pid: {r!r}")
            irr_q.close()
            return 1
        f2_cutoff_pid = int(m.group(1))
        print(f"Filter2CutOff pid: {f2_cutoff_pid}")

        results = []
        for raw in CUTOFF_RAWS:
            print(f"\n--- cutoff raw {raw} ---", flush=True)

            # Set cutoff on Blofeld via CC 80
            blo.control_change(BLO_F2_CUTOFF_CC, raw, channel=blo.channel)
            time.sleep(0.1)

            # Set cutoff on Iridium via QUIR
            norm_val = blofeld_cutoff_norm(raw)
            irr_q.line(f"set-param {f2_cutoff_pid} {norm_val:.6f}", wait=0.05)
            time.sleep(0.15)

            # Record Blofeld
            blo.note_on(note=NOTE, velocity=100, channel=blo.channel)
            time.sleep(0.15)
            d = audio.record(duration=DUR, channels=None)
            blo.note_off(note=NOTE, channel=blo.channel)
            blo_x = np.asarray(d[list(BLO_CH), :], dtype=np.float64).mean(axis=0)
            time.sleep(0.3)

            # Record Iridium (Part 1 = ch 5)
            irr_q.note_on(note=NOTE, velocity=100, channel=5)
            time.sleep(0.15)
            d = audio.record(duration=DUR, channels=None)
            irr_q.note_off(note=NOTE, channel=5)
            irr_x = np.asarray(d[list(IRR_CH), :], dtype=np.float64).mean(axis=0)
            time.sleep(0.3)

            blo_cent = spectral_centroid(blo_x, SR)
            irr_cent = spectral_centroid(irr_x, SR)
            blo_low = band_energy_db(blo_x, 20, 200, SR)
            irr_low = band_energy_db(irr_x, 20, 200, SR)

            rec = {
                "cutoff_raw": raw,
                "blo_centroid": round(blo_cent, 1),
                "irr_centroid": round(irr_cent, 1),
                "blo_low_db": round(blo_low, 1),
                "irr_low_db": round(irr_low, 1),
                "blo_rms": round(float(np.sqrt(np.mean(blo_x**2))), 5),
                "irr_rms": round(float(np.sqrt(np.mean(irr_x**2))), 5),
            }
            results.append(rec)
            log_record(rec)
            print(f"  BLO: centroid={blo_cent:7.1f} Hz  low={blo_low:6.1f} dB  "
                  f"rms={rec['blo_rms']:.4f}")
            print(f"  IRR: centroid={irr_cent:7.1f} Hz  low={irr_low:6.1f} dB  "
                  f"rms={rec['irr_rms']:.4f}")
            print(f"  delta centroid: {irr_cent - blo_cent:+7.1f} Hz")

        irr_q.close()

        # Summary
        print("\n=== Summary ===")
        print(f"{'raw':>4} {'BLO cent':>10} {'IRR cent':>10} {'delta':>8} {'BLO low':>9} {'IRR low':>9}")
        for r in results:
            d = r["irr_centroid"] - r["blo_centroid"]
            print(f"{r['cutoff_raw']:4d} {r['blo_centroid']:10.1f} "
                  f"{r['irr_centroid']:10.1f} {d:+8.1f} "
                  f"{r['blo_low_db']:9.1f} {r['irr_low_db']:9.1f}")

        print(f"\nLogged to {LOG}")
        return 0

    finally:
        blo.close()


if __name__ == "__main__":
    sys.exit(main())
