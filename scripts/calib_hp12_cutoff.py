#!/usr/bin/env python3
"""calib_hp12_cutoff.py - Measure cutoff offset: Blofeld HP12 vs Iridium 12dB HP.

User finding (2026-12, E098 @ slot 297): Iridium HP12 cutoff must be ~1 octave
higher than Blofeld HP12 to sound the same. Also Iridium HP12 is ~12dB quieter.

Approach (user decision 2026-12): Calibrate FILTER 1 only, Iridium in SINGLE
filter mode. Both filters are identical, F1 is the main filter on both devices.
This avoids all routing/parallel/boost complications.

Setup (fully automated except Iridium Filter Mode = Single, manual):
  Blofeld: A066 Init (Saw), F1=HP12 (CC68=6), F1 Cutoff sweep (CC69), Reso=0 (CC70)
  Iridium: init-patch, Osc1=Waveform/Saw, Filter12Type=12dB HP, F1 Cutoff sweep

Usage:
  python3 scripts/calib_hp12_cutoff.py --run       # run full measurement
  python3 scripts/calib_hp12_cutoff.py --report    # show results

Writes recordings/hp12_cutoff_calib.jsonl.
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

from bloridium import audio, midi, qpat_map  # noqa: E402
from _device_tool import Iridium  # noqa: E402

SR = audio.SAMPLERATE
LOG = REPO / "recordings" / "hp12_cutoff_calib.jsonl"

# Audio input channels (0-based)
BLO_CH = (6, 7)   # Scarlett inputs 7/8
IRR_CH = (4, 5)   # Scarlett inputs 5/6

NOTE = 60
DUR = 1.5
CUTOFF_RAWS = [8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112, 120]

# Blofeld MIDI CCs (Filter 1)
BLO_CC_F1_TYPE = 68    # 6=HP12
BLO_CC_F1_CUTOFF = 69
BLO_CC_F1_RESO = 70
BLO_F_TYPE_HP12 = 6

# Iridium FILTER12_TYPE value for 12dB HP
IRR_F_TYPE_12DB_HP = 6.0


def spectral_centroid(x: np.ndarray, sr: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    if len(x) < 128:
        return 0.0
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    total = np.sum(X)
    return float(np.sum(f * X) / total) if total > 1e-10 else 0.0


def band_energy_db(x: np.ndarray, flo: float, fhi: float, sr: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    mask = (f >= flo) & (f < fhi)
    e = float(np.sqrt(np.sum(X[mask] ** 2)))
    return 20 * np.log10(e + 1e-12)


def rms_db(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=np.float64)
    rms = float(np.sqrt(np.mean(x ** 2)))
    return 20 * np.log10(rms + 1e-12)


def log_record(rec: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def setup_blofeld(blo) -> None:
    """Load A066 Init (Saw), set F1=HP12, reso=0."""
    print("  Blofeld: loading A066 Init...", flush=True)
    blo.control_change(0, 0, channel=blo.channel)
    blo.program_change(65, channel=blo.channel)
    time.sleep(0.5)

    # F1 = HP 12dB (CC 68 = 6)
    blo.control_change(BLO_CC_F1_TYPE, BLO_F_TYPE_HP12, channel=blo.channel)
    # F1 Reso = 0 (CC 70 = 0)
    blo.control_change(BLO_CC_F1_RESO, 0, channel=blo.channel)
    # F2 = Bypass (CC 79 = 0) - not used in this measurement
    blo.control_change(79, 0, channel=blo.channel)
    time.sleep(0.3)
    print("  Blofeld: F1=HP12, reso=0, F2=Bypass", flush=True)


def setup_iridium(irr: Iridium) -> None:
    """Init patch, Osc1=Waveform/Saw, F1=12dB HP, reso=0.

    NOTE: Discrete enum params MUST be set by NAME, not pid.
    Filter Mode must be set to 'Single' manually on the device!
    """
    print("  Iridium: init-patch...", flush=True)
    irr.cmd("init-patch", wait=0.8, timeout=3.0)
    time.sleep(0.5)

    # Osc1 = Waveform (1), Sawtooth (0)
    irr.line("set-param Osc1Type 1.0", wait=0.05)
    irr.line("set-param Osc1WaveformShape 0.0", wait=0.05)

    # F1 = 12dB HP (Filter12Type = 6.0), Active
    irr.line(f"set-param Filter12Type {IRR_F_TYPE_12DB_HP:.1f}", wait=0.05)
    irr.line("set-param FilterState 0.0", wait=0.05)  # Active

    # F1 Reso = 0
    irr.line("set-param Filter1Reso 0.0", wait=0.05)

    # F2 = Off/Bypass (not used)
    irr.line("set-param Filter2State 2.0", wait=0.05)  # Off

    time.sleep(0.3)
    irr.drain(quiet=0.1, max_s=1.0)
    print("  Iridium: Osc=Saw, F1=12dB HP, reso=0, F2=Off", flush=True)
    print("  >>> MANUAL: Set Filter Mode to 'Single' on Iridium! <<<", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", action="store_true", help="run the measurement")
    ap.add_argument("--report", action="store_true", help="show logged results")
    args = ap.parse_args(argv)

    if args.report:
        if not LOG.exists():
            print("no log file yet")
            return 1
        print(f"=== HP12 cutoff calibration - F1 only ({LOG}) ===")
        print(f"{'raw':>4} {'BLOcent':>8} {'IRRcent':>8} {'dCent':>7} {'BLOlow':>7} {'IRRlow':>7} {'dLow':>6} {'BLOrth':>7} {'IRRrms':>7} {'dRMS':>6}")
        for line in LOG.read_text().splitlines():
            r = json.loads(line)
            dc = r['irr_centroid'] - r['blo_centroid']
            dl = r['irr_low_db'] - r['blo_low_db']
            dr = r['irr_rms_db'] - r['blo_rms_db']
            print(f"{r['cutoff_raw']:4d} {r['blo_centroid']:8.1f} {r['irr_centroid']:8.1f} "
                  f"{dc:+7.1f} {r['blo_low_db']:7.1f} {r['irr_low_db']:7.1f} {dl:+6.1f} "
                  f"{r['blo_rms_db']:7.1f} {r['irr_rms_db']:7.1f} {dr:+6.1f}")
        return 0

    if not args.run:
        ap.print_help()
        return 0

    print("=== HP12 cutoff calibration (F1 only, Single mode) ===")
    print(f"Sweeping {len(CUTOFF_RAWS)} cutoff values\n")

    blo = midi.connect("blofeld")
    irr_q = Iridium()

    try:
        # Hygiene
        for ch in range(16):
            blo.control_change(123, 0, channel=ch)
        irr_q.drain(quiet=0.2, max_s=2.0)

        # Setup both devices
        print("Setting up devices...")
        setup_blofeld(blo)
        setup_iridium(irr_q)

        print()
        print(">>> MANUAL: Set Iridium Filter Mode to 'Single' NOW! <<<")
        print("    Waiting 15 seconds...")
        for i in range(15, 0, -1):
            print(f"    {i}...", flush=True)
            time.sleep(1.0)
        print("    Go!", flush=True)

        time.sleep(0.5)

        results = []
        for raw in CUTOFF_RAWS:
            print(f"\n--- cutoff raw {raw} ---", flush=True)

            # Set cutoff on Blofeld F1 via CC 69
            blo.control_change(BLO_CC_F1_CUTOFF, raw, channel=blo.channel)
            time.sleep(0.08)

            # Set cutoff on Iridium F1 via QUIR (by name)
            norm_val = qpat_map.blofeld_cutoff_norm(raw)
            irr_q.line(f"set-param Filter1CutOff {norm_val:.6f}", wait=0.04)
            time.sleep(0.12)

            # Record Blofeld
            blo.note_on(note=NOTE, velocity=100, channel=blo.channel)
            time.sleep(0.15)
            d = audio.record(duration=DUR, channels=None)
            blo.note_off(note=NOTE, channel=blo.channel)
            blo_x = np.asarray(d[list(BLO_CH), :], dtype=np.float64).mean(axis=0)
            time.sleep(0.25)

            # Record Iridium
            irr_q.note_on(note=NOTE, velocity=100, channel=5)
            time.sleep(0.15)
            d = audio.record(duration=DUR, channels=None)
            irr_q.note_off(note=NOTE, channel=5)
            irr_x = np.asarray(d[list(IRR_CH), :], dtype=np.float64).mean(axis=0)
            time.sleep(0.25)

            blo_cent = spectral_centroid(blo_x, SR)
            irr_cent = spectral_centroid(irr_x, SR)
            blo_low = band_energy_db(blo_x, 20, 200, SR)
            irr_low = band_energy_db(irr_x, 20, 200, SR)
            blo_rms = rms_db(blo_x)
            irr_rms = rms_db(irr_x)

            rec = {
                "cutoff_raw": raw,
                "blo_centroid": round(blo_cent, 1),
                "irr_centroid": round(irr_cent, 1),
                "blo_low_db": round(blo_low, 1),
                "irr_low_db": round(irr_low, 1),
                "blo_rms_db": round(blo_rms, 1),
                "irr_rms_db": round(irr_rms, 1),
            }
            results.append(rec)
            log_record(rec)
            dc = irr_cent - blo_cent
            dr = irr_rms - blo_rms
            print(f"  BLO: cent={blo_cent:7.1f}  low={blo_low:6.1f}  rms={blo_rms:6.1f}")
            print(f"  IRR: cent={irr_cent:7.1f}  low={irr_low:6.1f}  rms={irr_rms:6.1f}")
            print(f"  delta: cent={dc:+7.1f} Hz  rms={dr:+6.1f} dB")

        # Summary
        print("\n=== Summary ===")
        print(f"{'raw':>4} {'BLOcent':>8} {'IRRcent':>8} {'dCent':>7} {'dLow':>6} {'dRMS':>6}")
        for r in results:
            dc = r["irr_centroid"] - r["blo_centroid"]
            dl = r["irr_low_db"] - r["blo_low_db"]
            dr = r["irr_rms_db"] - r["blo_rms_db"]
            print(f"{r['cutoff_raw']:4d} {r['blo_centroid']:8.1f} {r['irr_centroid']:8.1f} "
                  f"{dc:+7.1f} {dl:+6.1f} {dr:+6.1f}")

        print(f"\nLogged to {LOG}")
        return 0

    finally:
        blo.close()
        irr_q.close()


if __name__ == "__main__":
    sys.exit(main())
