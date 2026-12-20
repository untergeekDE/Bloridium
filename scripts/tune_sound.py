#!/usr/bin/env python3
"""tune_sound.py - Set a converted qpat on the Iridium edit buffer via QUIR.

Reads the current device state first (bulk get-param), compares against the
qpat target values, and only sends set-param for parameters that deviate
beyond a threshold. This minimizes QUIR shell traffic compared to blindly
setting all ~400 params.

Usage:
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --dry-run
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --init-first
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --threshold 0.01
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --keys Osc1Vol,Filter1CutOff
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --verify

The qpat param names are resolved to pids via `find-pid`, current values read
via `get-param <pid>`, and only deviating params are written via
`set-param <name> <value>`.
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

# Chunk size for bulk shell round-trips (the QUIR output buffer drops answers
# when too many lines are queued at once - firmware finding 2026-11).
CHUNK = 12


def bulk_pids(irr: Iridium, names: list[str]) -> dict[str, int]:
    """Resolve many param names to pids (chunked)."""
    cache: dict[str, int] = {}
    missing = [n for n in dict.fromkeys(names) if n not in cache]
    for i in range(0, len(missing), CHUNK):
        chunk = missing[i:i + CHUNK]
        irr.drain(quiet=0.15, max_s=1.5)
        for n in chunk:
            irr.line(f"find-pid {n}", wait=0.06)
        buf = ""
        for _ in range(10):
            irr._send(0x55)
            buf += irr._read(0.8).decode("ascii", "replace")
            done = sum(1 for n in chunk
                       if re.search(rf"Param {re.escape(n)} has pid", buf))
            if done >= len(chunk):
                break
        for n in chunk:
            m = re.search(rf"Param {re.escape(n)} has pid (-?\d+)", buf)
            if m and int(m.group(1)) >= 0:
                cache[n] = int(m.group(1))
    return {n: cache[n] for n in names if n in cache}


def bulk_get(irr: Iridium, names: list[str]) -> dict[str, float]:
    """Read many params in chunked shell round-trips."""
    pids = bulk_pids(irr, names)
    got: dict[str, float] = {}
    items = [(n, p) for n, p in pids.items()]
    for i in range(0, len(items), CHUNK):
        chunk = items[i:i + CHUNK]
        irr.drain(quiet=0.15, max_s=1.5)
        for _n, pid in chunk:
            irr.line(f"get-param {pid}", wait=0.06)
        buf = ""
        for _ in range(10):
            irr._send(0x55)
            buf += irr._read(0.8).decode("ascii", "replace")
            done = sum(1 for _n, pid in chunk if f"Param {pid} = " in buf)
            if done >= len(chunk):
                break
        for n, pid in chunk:
            m = re.search(rf"Param {pid} = (-?[\d.]+)", buf)
            if m:
                got[n] = float(m.group(1))
    return got


def bulk_set(irr: Iridium, names_values: list[tuple[str, float]],
             per_cmd: float = 0.04, drain_every: int = 25) -> None:
    """Set many params via set-param (chunked with periodic drain)."""
    for i, (name, value) in enumerate(names_values, 1):
        irr.line(f"set-param {name} {value:.6f}", wait=per_cmd)
        if i % drain_every == 0:
            irr.drain(quiet=0.07)
    time.sleep(0.30)
    irr.drain(quiet=0.10)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("qpat", type=Path, help="converted .qpat file")
    ap.add_argument("--dry-run", action="store_true",
                    help="show what would change without setting anything")
    ap.add_argument("--init-first", action="store_true",
                    help="send init-patch before applying (clean baseline)")
    ap.add_argument("--threshold", type=float, default=0.002,
                    help="minimum |delta| to trigger a set-param (default: 0.002)")
    ap.add_argument("--keys", default=None,
                    help="comma-separated param names to tune (default: all)")
    ap.add_argument("--verify", action="store_true",
                    help="read back after setting and report mismatches")
    ap.add_argument("--port", default=None, help="MIDI port name override")
    args = ap.parse_args(argv)

    # Load qpat
    qp = qpat.load(args.qpat)
    params = qp["params"]
    name = qp.get("name", args.qpat.stem)
    print(f"qpat: {args.qpat.name} ({name!r}, v{qp.get('version', '?')}, "
          f"{len(params)} params)")

    # Filter to requested keys
    if args.keys:
        wanted = {k.strip() for k in args.keys.split(",") if k.strip()}
        params = {k: v for k, v in params.items() if k in wanted}
        print(f"filtered to {len(params)} keys: {sorted(wanted)}")

    # Build target dict: name -> float value
    targets: dict[str, float] = {}
    for k, v in params.items():
        if isinstance(v, dict):
            targets[k] = float(v.get("value", 0.0))
        else:
            targets[k] = float(v)

    kwargs = {"port": args.port} if args.port else {}

    with Iridium(**kwargs) as irr:
        if args.init_first:
            print("init-patch ...")
            irr.cmd("init-patch", wait=0.8)
            time.sleep(1.2)

        # Resolve pids and read current values
        names = list(targets.keys())
        print(f"resolving {len(names)} param pids ...", flush=True)
        pids = bulk_pids(irr, names)
        unresolved = [n for n in names if n not in pids]
        if unresolved:
            print(f"  {len(unresolved)} unresolved: {unresolved[:10]}"
                  f"{'...' if len(unresolved) > 10 else ''}")

        resolvable = [n for n in names if n in pids]
        print(f"reading {len(resolvable)} current values ...", flush=True)
        current = bulk_get(irr, resolvable)

        # Compare and filter to deviating params
        deviations: list[tuple[str, float, float]] = []
        for n in resolvable:
            if n not in current:
                continue
            delta = abs(current[n] - targets[n])
            if delta > args.threshold:
                deviations.append((n, current[n], targets[n]))

        no_readback = [n for n in resolvable if n not in current]
        if no_readback:
            print(f"  {len(no_readback)} params had no readback (skipped)")

        print(f"\n{len(deviations)} of {len(resolvable)} params deviate "
              f"(threshold {args.threshold}):")
        for n, cur, tgt in sorted(deviations, key=lambda x: -abs(x[2] - x[1])):
            print(f"  {n:32s} current={cur:.4f}  target={tgt:.4f}  "
                  f"delta={tgt - cur:+.4f}")

        if args.dry_run:
            print("\n[dry-run] no changes applied")
            return 0

        if not deviations:
            print("\nno changes needed - device already matches qpat")
            return 0

        # Apply only the deviating params
        print(f"\napplying {len(deviations)} set-param commands ...", flush=True)
        bulk_set(irr, [(n, tgt) for n, _cur, tgt in deviations])
        print("done.")

        # Optional verify
        if args.verify:
            print("verifying ...", flush=True)
            after = bulk_get(irr, [n for n, _c, _t in deviations])
            bad = []
            for n, _cur, tgt in deviations:
                got = after.get(n)
                if got is None or abs(got - tgt) > args.threshold:
                    bad.append((n, got, tgt))
            if bad:
                print(f"  {len(bad)} mismatches after set:")
                for n, got, tgt in bad:
                    print(f"    {n}: got {got}, want {tgt}")
                return 1
            print("  all verified OK")

    return 0


if __name__ == "__main__":
    sys.exit(main())
