#!/usr/bin/env python3
"""verify_slot.py - Full parameter verification: Iridium slot vs qpat.

Fast bulk comparison: resolves all pids in large chunks, reads all values
in large chunks, compares against qpat targets. Reports all mismatches.

Usage:
  python3 scripts/verify_slot.py transfer/don_solaris_v9/E098_Enter_the_Matrix.qpat --slot 297
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from bloridium import qpat  # noqa: E402
from _device_tool import Iridium  # noqa: E402

CHUNK = 30  # larger chunks for speed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("qpat", type=Path)
    ap.add_argument("--slot", type=int, required=True)
    ap.add_argument("--threshold", type=float, default=0.002)
    args = ap.parse_args()

    qp = qpat.load(args.qpat)
    params = qp["params"]
    name = qp.get("name", args.qpat.stem)

    # Build target dict
    targets: dict[str, float] = {}
    for k, v in params.items():
        if isinstance(v, dict):
            targets[k] = float(v.get("value", 0.0))
        elif isinstance(v, tuple):
            targets[k] = float(v[0])
        else:
            targets[k] = float(v)

    print(f"qpat: {args.qpat.name} ({name!r}, {len(targets)} params)")
    print(f"slot: {args.slot}")
    print()

    with Iridium() as irr:
        irr.drain(quiet=0.2, max_s=2.0)
        print(f"Loading slot {args.slot}...", flush=True)
        irr.cmd(f"load-patch {args.slot}", wait=0.6, timeout=3.0)
        time.sleep(0.5)
        irr.drain(quiet=0.1, max_s=1.0)

        names = list(targets.keys())

        # Phase 1: Resolve all pids in bulk
        print(f"Resolving {len(names)} pids...", flush=True)
        pids: dict[str, int] = {}
        unresolved = []
        for i in range(0, len(names), CHUNK):
            chunk = names[i:i + CHUNK]
            irr.drain(quiet=0.1, max_s=1.0)
            for n in chunk:
                irr.line(f"find-pid {n}", wait=0.03)
            # Collect responses
            buf = ""
            for _ in range(15):
                irr._send(0x55)
                buf += irr._read(0.5).decode("ascii", "replace")
                done = sum(1 for n in chunk if f"Param {n} has pid" in buf)
                if done >= len(chunk):
                    break
            for n in chunk:
                m = re.search(rf"Param {re.escape(n)} has pid (-?\d+)", buf)
                if m and int(m.group(1)) >= 0:
                    pids[n] = int(m.group(1))
                else:
                    unresolved.append(n)
            print(f"  {min(i+CHUNK, len(names))}/{len(names)}...", flush=True)

        print(f"  Resolved: {len(pids)}, unresolved: {len(unresolved)}")

        # Phase 2: Read all values in bulk
        print(f"\nReading {len(pids)} values...", flush=True)
        current: dict[str, float] = {}
        items = list(pids.items())
        for i in range(0, len(items), CHUNK):
            chunk = items[i:i + CHUNK]
            irr.drain(quiet=0.1, max_s=1.0)
            for _n, pid in chunk:
                irr.line(f"get-param {pid}", wait=0.03)
            buf = ""
            for _ in range(15):
                irr._send(0x55)
                buf += irr._read(0.5).decode("ascii", "replace")
                done = sum(1 for _n, pid in chunk if f"Param {pid} = " in buf)
                if done >= len(chunk):
                    break
            for n, pid in chunk:
                m = re.search(rf"Param {pid} = (-?[\d.]+)", buf)
                if m:
                    current[n] = float(m.group(1))
            print(f"  {min(i+CHUNK, len(items))}/{len(items)}...", flush=True)

        print(f"  Read: {len(current)}")

        # Phase 3: Compare
        print("\n=== Comparison ===")
        mismatches = []
        no_readback = []
        for n, target in targets.items():
            if n not in pids:
                continue  # already counted as unresolved
            if n not in current:
                no_readback.append(n)
                continue
            delta = abs(current[n] - target)
            if delta > args.threshold:
                mismatches.append((n, current[n], target, delta))

        ok_count = len(current) - len(mismatches) - len(no_readback)
        print(f"  OK: {ok_count}")
        print(f"  MISMATCH: {len(mismatches)}")
        print(f"  No readback: {len(no_readback)}")
        print(f"  Unresolved pid: {len(unresolved)}")

        if mismatches:
            print("\n--- MISMATCHES ---")
            for n, actual, target, delta in sorted(mismatches, key=lambda x: -x[3]):
                print(f"  {n:35s} actual={actual:10.4f}  target={target:10.4f}  delta={delta:.4f}")

        if no_readback:
            print(f"\n--- NO READBACK ({len(no_readback)}) ---")
            for n in no_readback[:20]:
                print(f"  {n}")
            if len(no_readback) > 20:
                print(f"  ... +{len(no_readback)-20} more")

        if unresolved:
            print(f"\n--- UNRESOLVED PID ({len(unresolved)}) ---")
            for n in unresolved[:20]:
                print(f"  {n}")
            if len(unresolved) > 20:
                print(f"  ... +{len(unresolved)-20} more")

        if not mismatches:
            print("\n=== ALL PARAMETERS MATCH! ===")
            return 0
        return 1


if __name__ == "__main__":
    sys.exit(main())
