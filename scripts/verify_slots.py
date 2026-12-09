#!/usr/bin/env python3
"""verify_slots.py - Iridium slot content vs a converted upload package.

The QUIR shell loads a STORED patch by slot number into the edit buffer
(`load-patch <slot>`; the `2:<dir>/<file>.qpat` form silently does nothing -
firmware finding 2026-11-22) and answers `get-param <pid>`. This script loads
each slot, reads a parameter key set back, and compares it against the qpat in
the package directory - the definitive check whether an import actually
updated the slots (CONFIRM-073-074 part g: slots 200/201 still held the
pre-0.7.3 build although code, HEAD conversion and SD package were correct).

Usage:
  python3 scripts/verify_slots.py --package transfer/don_solaris_v4 --slots 200,201,247
  python3 scripts/verify_slots.py --package transfer/rf100_v8 --sample 10
  python3 scripts/verify_slots.py --package transfer/rf100_v8 --slots 300,301 --keys Lfo1Speed,MatrixControlAmount4

Exit code: 0 = all checked slots match, 1 = at least one mismatch, 2 = error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from bloridium import qpat  # noqa: E402
import measure_rf100 as R  # noqa: E402
from _device_tool import Iridium  # noqa: E402
from confirm_073_074 import bulk_get  # noqa: E402

# Curated default key set: structural identity (osc/filter), the version-
# discriminating scalings (LFO T6 Hz bridge, matrix ctrl amount, wheel-row
# quartering, product rows) - a full 400-param readback costs ~40 s per sound
# over the QUIR shell; this set catches build differences cheaply.
DEFAULT_KEYS = (
    "Osc1FinePitch", "Filter1CutOff", "Filter1EnvAmount",
    "Lfo1Speed", "Lfo1Sync", "Lfo1Global",
    "MatrixSrc1", "MatrixDst1", "MatrixAmount1", "MatrixControl1",
    "MatrixControlAmount1",
    "MatrixSrc2", "MatrixDst2", "MatrixAmount2", "MatrixControl2",
    "MatrixControlAmount2",
    "MatrixAmount3", "MatrixControlAmount3",
    "MatrixAmount4", "MatrixControlAmount4",
    "MainVolume",
)


def package_entries(package: Path) -> list[dict]:
    man = json.loads((package / "MANIFEST.json").read_text())
    return man["entries"]


def check_slot(irr: Iridium, slot: int, expected: dict, keys: list[str],
               tol: float = 0.002) -> dict:
    R.load_patch(irr, slot)
    time.sleep(0.4)
    got = bulk_get(irr, keys)
    bad = []
    for k in keys:
        want = expected.get(k)
        if want is None:
            continue
        if k not in got or abs(got[k] - want) > tol:
            bad.append((k, got.get(k), want))
    return {"slot": slot, "match": not bad, "bad": bad}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--package", type=Path, required=True,
                    help="package dir with qpats + MANIFEST.json")
    ap.add_argument("--slots", default=None,
                    help="comma list of slot numbers (default: from MANIFEST)")
    ap.add_argument("--sample", type=int, default=None,
                    help="check every Nth sound of the package instead of --slots")
    ap.add_argument("--keys", default=None,
                    help="comma list of qpat param names (default: curated set)")
    ap.add_argument("--json-out", type=Path, default=None,
                    help="write the result dict as JSON")
    args = ap.parse_args(argv)

    entries = package_entries(args.package)
    slot_of = {e["slot"]: e for e in entries}
    by_loc = {e["loc"]: e for e in entries}
    keys = (args.keys.split(",") if args.keys else list(DEFAULT_KEYS))

    if args.sample:
        wanted = [e for e in entries[::args.sample]]
    elif args.slots:
        wanted = []
        for tok in args.slots.split(","):
            if tok in by_loc:                      # allow "A001"/"E048" too
                wanted.append(by_loc[tok])
            else:
                s = int(tok)
                wanted.append(slot_of.get(s) or {"slot": s, "loc": f"?{s}",
                                                 "qpat": None})
    else:
        wanted = entries

    irr = Iridium()
    results = []
    try:
        for e in wanted:
            slot = e["slot"]
            if not e.get("qpat"):
                print(f"slot {slot}: no qpat in package for this slot", flush=True)
                results.append({"slot": slot, "match": False,
                                 "bad": [("package", None, None)]})
                continue
            q = args.package / e["qpat"]
            expected = {k: v["value"] for k, v in
                        qpat.parse_qpat(q.read_bytes())["params"].items()}
            r = check_slot(irr, slot, expected, keys)
            r["loc"] = e.get("loc")
            r["name"] = e.get("label", q.stem)
            results.append(r)
            if r["match"]:
                print(f"slot {slot} ({r['loc']} {r['name']}): MATCH", flush=True)
            else:
                print(f"slot {slot} ({r['loc']} {r['name']}): MISMATCH", flush=True)
                for k, got, want in r["bad"][:6]:
                    print(f"    {k}: device={got} package={want}", flush=True)
    finally:
        irr.close()

    n_ok = sum(1 for r in results if r["match"])
    print(f"\n{n_ok}/{len(results)} slots match the package "
          f"({args.package.name}).", flush=True)
    if args.json_out:
        args.json_out.write_text(json.dumps(
            {"package": str(args.package), "keys": keys, "results": results},
            indent=1))
    return 0 if n_ok == len(results) and results else 1


if __name__ == "__main__":
    raise SystemExit(main())
