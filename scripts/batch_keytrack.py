#!/usr/bin/env python3
"""batch_keytrack.py - Update Filter1Keytrack/Filter2Keytrack on Iridium slots.

After the 2026-12 keytrack mapping fix (filter_keytrack_norm), all sounds
with Blofeld keytrack != 64 need their Iridium slots updated. This script
processes a list of (loc, slot) pairs in a single QUIR session.

Usage:
  python3 scripts/batch_keytrack.py --bank E --start 1 --end 100 --slot-start 200
  python3 scripts/batch_keytrack.py --bank E --start 1 --end 100 --slot-start 200 --dry-run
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

from bloridium import blofeld_dump as bd, workflow, qpat, qpat_map  # noqa: E402
from _device_tool import Iridium  # noqa: E402


def find_affected(dumps_dir: Path, bank: str, start: int, end: int) -> list[tuple[str, int, int, int]]:
    """Find sounds with keytrack != 64. Returns [(loc, slot, kt1, kt2), ...]."""
    result = []
    for n in range(start, end + 1):
        loc = f"{bank}{n:03d}"
        path = dumps_dir / "banks" / bank / f"{loc}.bin"
        if not path.exists():
            continue
        try:
            parsed = bd.parse_sndd(workflow.load_sndd_file(path))
            p = parsed["params"]
            kt1 = p.get("Filter 1 Keytrack", 64)
            kt2 = p.get("Filter 2 Keytrack", 64)
            if kt1 != 64 or kt2 != 64:
                result.append((loc, n, kt1, kt2))
        except Exception:
            pass
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bank", default="E")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=100)
    ap.add_argument("--slot-start", type=int, default=200,
                    help="slot number for start (default: 200 = bank E start)")
    ap.add_argument("--dumps", type=Path, default=REPO / "dumps")
    ap.add_argument("--qpats", type=Path, default=REPO / "transfer" / "don_solaris_v8")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    affected = find_affected(args.dumps, args.bank, args.start, args.end)
    if not affected:
        print("no affected sounds found")
        return 0

    print(f"{len(affected)} sounds with keytrack != 64 in {args.bank}{args.start:03d}..{args.bank}{args.end:03d}")

    # Build update list: (slot, loc, kt1_norm, kt2_norm)
    updates = []
    for loc, n, kt1, kt2 in affected:
        slot = args.slot_start + (n - args.start)
        norm1 = qpat_map.filter_keytrack_norm(kt1)
        norm2 = qpat_map.filter_keytrack_norm(kt2)
        updates.append((slot, loc, norm1, norm2, kt1, kt2))

    if args.dry_run:
        print("\n[dry-run] Would update:")
        for slot, loc, n1, n2, kt1, kt2 in updates:
            print(f"  slot {slot} ({loc}): F1 {kt1}->{n1:.4f}  F2 {kt2}->{n2:.4f}")
        return 0

    # Process in single QUIR session
    with Iridium() as irr:
        # Resolve pids once
        irr.drain(quiet=0.2, max_s=2.0)
        pids = {}
        for name in ("Filter1Keytrack", "Filter2Keytrack"):
            r = irr.cmd(f"find-pid {name}", wait=0.4, timeout=2.0)
            m = re.search(r"pid (\d+)", r)
            if m:
                pids[name] = int(m.group(1))
            else:
                print(f"ERROR: cannot resolve pid for {name}: {r!r}")
                return 1
        print(f"pids: {pids}")

        ok, fail = 0, 0
        for i, (slot, loc, n1, n2, kt1, kt2) in enumerate(updates, 1):
            try:
                # Fast path: minimal waits, fire-and-forget for set-param
                irr.line(f"load-patch {slot}", wait=0.15)
                time.sleep(0.1)
                irr.line(f"set-param {pids['Filter1Keytrack']} {n1:.6f}", wait=0.03)
                irr.line(f"set-param {pids['Filter2Keytrack']} {n2:.6f}", wait=0.03)
                time.sleep(0.08)
                irr.line(f"save-patch {slot}", wait=0.15)
                time.sleep(0.1)
                irr.drain(quiet=0.05, max_s=0.5)
                ok += 1
                print(f"  [{i}/{len(updates)}] slot {slot} ({loc}): "
                      f"F1={kt1}->{n1:.4f} F2={kt2}->{n2:.4f}  OK", flush=True)
            except Exception as e:
                fail += 1
                print(f"  [{i}/{len(updates)}] slot {slot} ({loc}): FAIL {e}", flush=True)

        print(f"\nDone: {ok} OK, {fail} failed")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
