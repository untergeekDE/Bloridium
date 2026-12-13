#!/usr/bin/env python3
"""ab_slots_e001_e003.py - end-to-end A/B from the IMPORTED slots (2026-12-06).

Chain validation: converter (0.7.6) -> qpat -> SD -> Iridium import -> slots
200/201/202 -> audio at wheel 0/64/127 vs the Blofeld dumps in the edit
buffer. The QUIR-variant measurements (ab_e001_e003.py) already pinned the
target values; this script checks the imported slots deliver the same
behavior (the previous session's part g found exactly this chain broken at
the import step with pre-0.7.3 builds in the slots).

Order per take (methodology findings 2026-12-06): Blofeld SNDD load first
(the patch load RESETS the controllers), then hygiene, then the wheel.

Log: recordings/ab_slots_e001_e003/log.jsonl, raw npz alongside.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from bloridium import audio, blofeld_dump as bd, midi  # noqa: E402
import _measure as M  # noqa: E402
import measure_rf100 as R  # noqa: E402
from _device_tool import Iridium  # noqa: E402
from confirm_073_074 import (  # noqa: E402
    BLO_CH, IRR_CH, NOTE, bulk_get, hygiene, mono, wheel,
)
from ab_e001_e003_report import metrics  # noqa: E402

LOG_DIR = REPO / "recordings/ab_slots_e001_e003"
RAW_DIR = LOG_DIR / "raw"
LOG = LOG_DIR / "log.jsonl"
WHEELS = (0, 64, 127)

# sound -> (slot, discriminators to verify after load-patch)
SLOTS = {
    "E001": (200, {"MatrixAmount1": 0.472, "MatrixAmount2": 0.472}),
    "E002": (201, {"MatrixAmount1": 0.5, "MatrixControlAmount1": 0.449,
                   "MatrixControlAmount4": 0.5}),
    "E003": (202, {"MatrixControlAmount4": 0.5, "MatrixAmount21": 0.614}),
}


def save_raw(tag: str, d) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    import numpy as np_mod
    np_mod.savez(RAW_DIR / f"{tag}.npz",
                 bf=np_mod.asarray(mono(d, "blofeld"), dtype=np_mod.float32),
                 irr=np_mod.asarray(mono(d, "iridium"), dtype=np_mod.float32))


def logged() -> set:
    done = set()
    if LOG.exists():
        for line in LOG.open():
            line = line.strip()
            if line:
                r = json.loads(line)
                done.add((r["sound"], r["wheel"]))
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sounds", default="E001,E002,E003")
    args = ap.parse_args(argv)

    bl = midi.connect("blofeld")
    irr = Iridium()
    irr_midi = midi.connect("iridium")
    done = logged()
    try:
        for loc in args.sounds.split(","):
            slot, disc = SLOTS[loc]
            sd = bd.parse_sndd(
                (REPO / f"dumps/banks/E/{loc}.bin").read_bytes())["sdata"]
            print(f"== {loc} slot {slot}", flush=True)
            R.load_patch(irr, slot)
            time.sleep(0.5)
            irr.drain(quiet=0.3, max_s=3.0)
            got = bulk_get(irr, sorted(disc))
            for k, want in sorted(disc.items()):
                ok = k in got and abs(got[k] - want) <= 0.002
                print(f"   {k}: device={got.get(k)} want={want} "
                      f"{'OK' if ok else 'MISMATCH'}", flush=True)
                if not ok:
                    raise SystemExit(f"{loc}: slot {slot} holds the wrong build")
            for w in WHEELS:
                if (loc, w) in done:
                    continue
                if M.load_sndd_actual(bl, sd) is None:
                    raise SystemExit("Blofeld readback failed")
                hygiene(bl, irr_midi)
                wheel(bl, irr_midi, w)
                time.sleep(0.2)
                bl.note_on(note=NOTE, velocity=100, channel=BLO_CH)
                irr_midi.note_on(note=NOTE, velocity=100, channel=IRR_CH)
                time.sleep(0.35)
                d = audio.record(duration=4.0, channels=None)
                bl.note_off(note=NOTE, channel=BLO_CH)
                irr_midi.note_off(note=NOTE, channel=IRR_CH)
                time.sleep(0.15)
                save_raw(f"{loc}_{w}", d)
                bf, ir = mono(d, "blofeld"), mono(d, "iridium")
                rec = {"sound": loc, "slot": slot, "wheel": w,
                       "ts": time.strftime("%Y%m%d_%H%M%S"),
                       "bf": metrics(bf), "irr": metrics(ir)}
                LOG_DIR.mkdir(parents=True, exist_ok=True)
                with LOG.open("a") as f:
                    f.write(json.dumps(rec) + "\n")
                print(f"  {loc} w={w:>3} -> bf {rec['bf']}", flush=True)
                print(f"           {'':7}  irr {rec['irr']}", flush=True)
    finally:
        bl.close()
        irr_midi.close()
        irr.close()
    print("done.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
