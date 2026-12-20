#!/usr/bin/env python3
"""tune_sound.py - Set a converted qpat on the Iridium edit buffer via QUIR.

Reads the current device state first (bulk get-param), compares against the
qpat target values, and only sends set-param for parameters that deviate
beyond a threshold. This minimizes QUIR shell traffic compared to blindly
setting all ~400 params.

Usage:
  # Single sound: tune edit buffer
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --dry-run
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --init-first

  # Single sound: load slot, tune deviations, save back
  python3 scripts/tune_sound.py transfer/A043_SH_Power.qpat --load-slot 200 --slot 200

  # Batch: process all qpats in a directory, one per slot
  python3 scripts/tune_sound.py --batch-dir transfer/don_solaris_v8 --slot-start 200
  python3 scripts/tune_sound.py --batch-dir transfer/don_solaris_v8 --slot-start 200 --dry-run

The qpat param names are resolved to pids via `find-pid`, current values read
via `get-param <pid>`, and only deviating params are written via
`set-param <name> <value>`. With `--slot N`, the result is stored via
`save-patch N`. With `--load-slot N`, the slot content is loaded first so
deviations are computed against the stored sound (not the edit buffer).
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
from _device_tool import Iridium  # noqa: E402

# Chunk size for bulk shell round-trips (the QUIR output buffer drops answers
# when too many lines are queued at once - firmware finding 2026-11).
CHUNK = 6

# PID cache: pids are device-constant, so we resolve them once and reuse.
PID_CACHE_PATH = REPO / "scripts" / ".pid_cache.json"


def load_pid_cache() -> dict[str, int]:
    """Load cached pids from disk."""
    if PID_CACHE_PATH.exists():
        try:
            return json.loads(PID_CACHE_PATH.read_text())
        except Exception:
            pass
    return {}


def save_pid_cache(cache: dict[str, int]) -> None:
    """Persist pid cache to disk."""
    PID_CACHE_PATH.write_text(json.dumps(cache, indent=1, sort_keys=True))


def bulk_pids(irr: Iridium, names: list[str]) -> dict[str, int]:
    """Resolve many param names to pids (chunked, with disk cache).

    The Iridium buffers shell output and flushes it on subsequent pings, so we
    ping repeatedly with generous read windows until all answers arrive.
    Resolved pids are cached on disk — they are device-constant.
    """
    cache = load_pid_cache()
    missing = [n for n in dict.fromkeys(names) if n not in cache]
    if missing:
        for i in range(0, len(missing), CHUNK):
            chunk = missing[i:i + CHUNK]
            irr.drain(quiet=0.15, max_s=1.5)
            for n in chunk:
                irr.line(f"find-pid {n}", wait=0.10)
            buf = ""
            for _attempt in range(25):
                irr._send(0x55)
                buf += irr._read(1.5).decode("ascii", "replace")
                done = sum(1 for n in chunk
                           if re.search(rf"Param {re.escape(n)} has pid", buf))
                if done >= len(chunk):
                    break
            for n in chunk:
                m = re.search(rf"Param {re.escape(n)} has pid (-?\d+)", buf)
                if m and int(m.group(1)) >= 0:
                    cache[n] = int(m.group(1))
        save_pid_cache(cache)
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
            irr.line(f"get-param {pid}", wait=0.10)
        buf = ""
        for _attempt in range(25):
            irr._send(0x55)
            buf += irr._read(1.5).decode("ascii", "replace")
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


def load_slot(irr: Iridium, slot: int) -> None:
    """Load stored patch from slot into edit buffer."""
    irr.cmd(f"load-patch {slot}", wait=0.6)
    time.sleep(0.4)


def save_slot(irr: Iridium, slot: int) -> None:
    """Save edit buffer to slot."""
    irr.cmd(f"save-patch {slot}", wait=0.6)
    time.sleep(0.4)


def tune_one(irr: Iridium, qpat_path: Path, args, *,
             load_slot_n: int | None = None,
             save_slot_n: int | None = None) -> dict:
    """Tune one qpat against the current device state. Returns stats dict."""
    qp = qpat.load(qpat_path)
    params = qp["params"]
    name = qp.get("name", qpat_path.stem)

    # Filter to requested keys
    if args.keys:
        wanted = {k.strip() for k in args.keys.split(",") if k.strip()}
        params = {k: v for k, v in params.items() if k in wanted}

    # Build target dict: name -> float value
    targets: dict[str, float] = {}
    for k, v in params.items():
        if isinstance(v, dict):
            targets[k] = float(v.get("value", 0.0))
        else:
            targets[k] = float(v)

    if load_slot_n is not None:
        load_slot(irr, load_slot_n)
    elif args.init_first:
        irr.cmd("init-patch", wait=0.8)
        time.sleep(1.2)

    # Resolve pids and read current values
    names = list(targets.keys())
    pids = bulk_pids(irr, names)
    unresolved = [n for n in names if n not in pids]

    resolvable = [n for n in names if n in pids]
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

    result = {
        "qpat": qpat_path.name,
        "name": name,
        "total": len(resolvable),
        "unresolved": len(unresolved),
        "no_readback": len(no_readback),
        "deviations": len(deviations),
        "dev_list": deviations,
    }

    if args.dry_run or not deviations:
        return result

    # Apply only the deviating params
    bulk_set(irr, [(n, tgt) for n, _cur, tgt in deviations])

    # Save to slot if requested
    if save_slot_n is not None:
        save_slot(irr, save_slot_n)
        result["saved_slot"] = save_slot_n

    # Optional verify
    if args.verify:
        after = bulk_get(irr, [n for n, _c, _t in deviations])
        bad = []
        for n, _cur, tgt in deviations:
            got = after.get(n)
            if got is None or abs(got - tgt) > args.threshold:
                bad.append((n, got, tgt))
        result["verify_bad"] = bad

    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("qpat", type=Path, nargs="?", default=None,
                    help="converted .qpat file (single mode)")
    ap.add_argument("--batch-dir", type=Path, default=None,
                    help="directory of .qpat files (batch mode)")
    ap.add_argument("--slot-start", type=int, default=200,
                    help="first slot number for batch mode (default: 200)")
    ap.add_argument("--slots", default=None,
                    help="comma-separated slot numbers to process (batch mode filter, "
                    "e.g. '209,218,221,253,272,292,297')")
    ap.add_argument("--load-slot", type=int, default=None,
                    help="load this slot before tuning (single mode)")
    ap.add_argument("--slot", type=int, default=None,
                    help="save to this slot after tuning (single mode)")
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

    # Validate mode
    if args.batch_dir and args.qpat:
        ap.error("use either qpat (single) or --batch-dir (batch), not both")
    if not args.batch_dir and not args.qpat:
        ap.error("either qpat or --batch-dir is required")

    kwargs = {"port": args.port} if args.port else {}

    if args.batch_dir:
        # Batch mode: process all .qpat files in directory
        qpat_files = sorted(args.batch_dir.glob("*.qpat"))
        if not qpat_files:
            print(f"no .qpat files in {args.batch_dir}")
            return 1

        # Build slot assignment: file index -> slot number
        file_slots = [(i, args.slot_start + i, qp) for i, qp in enumerate(qpat_files)]

        # Apply --slots filter if given
        if args.slots:
            wanted_slots = {int(s.strip()) for s in args.slots.split(",") if s.strip()}
            file_slots = [(i, s, qp) for i, s, qp in file_slots if s in wanted_slots]
            if not file_slots:
                print(f"no matching slots in {args.slots}")
                return 1

        print(f"batch: {len(file_slots)} qpats from {args.batch_dir}")
        print(f"slots: {', '.join(str(s) for _, s, _ in file_slots)}")

        with Iridium(**kwargs) as irr:
            results = []
            for idx, (i, slot, qp_path) in enumerate(file_slots):
                print(f"\n[{idx + 1}/{len(file_slots)}] slot {slot}: {qp_path.name}",
                      flush=True)
                r = tune_one(irr, qp_path, args,
                             load_slot_n=slot, save_slot_n=slot)
                results.append(r)
                print(f"  {r['deviations']}/{r['total']} deviate"
                      f"  (unresolved={r['unresolved']}, no_readback={r['no_readback']})")
                if r["deviations"] > 0 and not args.dry_run:
                    top = sorted(r["dev_list"], key=lambda x: -abs(x[2] - x[1]))[:5]
                    for n, cur, tgt in top:
                        print(f"    {n:32s} {cur:.4f} -> {tgt:.4f}")
                    if r["deviations"] > 5:
                        print(f"    ... +{r['deviations'] - 5} more")
                if r.get("saved_slot"):
                    print(f"  saved to slot {r['saved_slot']}")
                if r.get("verify_bad"):
                    print(f"  VERIFY FAILED: {len(r['verify_bad'])} mismatches")

            # Summary
            total_dev = sum(r["deviations"] for r in results)
            total_params = sum(r["total"] for r in results)
            print(f"\n=== batch summary ===")
            print(f"  {len(results)} sounds processed")
            print(f"  {total_dev}/{total_params} params changed "
                  f"({100 * total_dev / max(total_params, 1):.1f}%)")
            if args.dry_run:
                print(f"  [dry-run] no changes applied")

        return 0

    # Single mode
    qp = qpat.load(args.qpat)
    name = qp.get("name", args.qpat.stem)
    print(f"qpat: {args.qpat.name} ({name!r}, v{qp.get('version', '?')}, "
          f"{len(qp['params'])} params)")

    with Iridium(**kwargs) as irr:
        r = tune_one(irr, args.qpat, args,
                     load_slot_n=args.load_slot, save_slot_n=args.slot)

        print(f"\n{r['deviations']} of {r['total']} params deviate "
              f"(threshold {args.threshold}):")
        for n, cur, tgt in sorted(r["dev_list"], key=lambda x: -abs(x[2] - x[1])):
            print(f"  {n:32s} current={cur:.4f}  target={tgt:.4f}  "
                  f"delta={tgt - cur:+.4f}")

        if r["unresolved"]:
            print(f"  ({r['unresolved']} unresolved pids skipped)")
        if r["no_readback"]:
            print(f"  ({r['no_readback']} params had no readback)")

        if args.dry_run:
            print("\n[dry-run] no changes applied")
            return 0

        if not r["deviations"]:
            print("\nno changes needed - device already matches qpat")
            return 0

        print(f"\napplied {r['deviations']} set-param commands.")
        if r.get("saved_slot"):
            print(f"saved to slot {r['saved_slot']}.")
        if r.get("verify_bad"):
            print(f"VERIFY FAILED: {len(r['verify_bad'])} mismatches")
            return 1
        if args.verify:
            print("verified OK")

    return 0


if __name__ == "__main__":
    sys.exit(main())
