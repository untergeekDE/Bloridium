#!/usr/bin/env python3
"""ab_e001_e003.py - Modwheel scaling A/B for E001/E002/E003 (2026-12-06).

Project: compare the 0.7.5-converted E001-E003 at Modwheel 0/50/100 % against
the Blofeld, and where the impression says "too strong" find the matching
scaling via QUIR-applied variants (CALIBRATE 2.6b / user request):

- E001 Prophet Brass: Wheel -> F1/F2 Cutoff rows (Blofeld raw 18, quartered
  0.3886). Impression "filter closes too fast". Variants:
    current  0.3886 (shipped 0.7.5)
    quarter  0.4722 (1/4 of the CURRENT effect, user estimate)
    stale    0.0555 (unquartered - what the uploaded slots actually held)
  Estimator: spectral centroid + RMS (filter closing) at C4.
- E002 JP Wannabe: LFO1*MW -> Pitch ctrl rows (Mod1 raw 82 + the neutral
  OscPitch row, both CA 0.375). Impression "vibrato too distinct".
  Variants:
    current      A .5512 / CA .375 on row 1, neutral row 4 kept at CA .375
    struct       A .5 / CA .464 on row 1, row 4 CA .5 = off
                 (clean wheel-gated form, depth = Blofeld per parts b/e/f)
    user_quarter A .5 / CA .368 on row 1, row 4 off
                 (~1/4 of the ~5.6 semi the stale slot produced -> ~1.4 semi)
  Estimator: vibrato depth/rate (pitch trajectory).
- E003 3P DeepBlue: Wheel -> F1 Cutoff 0.6137 as the OK control + variant
  no_spurious (neutral OscPitch row CA .375 -> .5) to confirm the suspected
  phantom vibrato on neutral OscPitch rows. Estimator: centroid + vibrato.

Per take the Blofeld dump goes into the edit buffer (verified readback), the
Iridium gets init-patch + the FULL merged state (part-d lesson: no diffing),
hygiene + wheel CC1 on both, then one capture of both devices.

Log: recordings/ab_e001_e003/log.jsonl (resumable via (sound,variant,wheel)),
raw npz in recordings/ab_e001_e003/raw/.

Usage:
  .venv/bin/python scripts/ab_e001_e003.py [--sounds E001,E002,E003]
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
from _device_tool import Iridium  # noqa: E402
from confirm_073_074 import (  # noqa: E402
    BLO_CH, IRR_CH, NOTE, bulk_pids, bulk_verify, centroid, fft_peak_hz,
    hygiene, mono, vibrato, wheel,
)
from profile_todo_measure import overrides_for, rms_db  # noqa: E402

LOG_DIR = REPO / "recordings/ab_e001_e003"
RAW_DIR = LOG_DIR / "raw"
LOG = LOG_DIR / "log.jsonl"
WHEELS = (0, 64, 127)      # 0 % / 50 % / 100 %

# variant param overrides on top of the full 0.7.5 conversion state
E001 = {
    "variants": {
        "current": {},
        "quarter": {"MatrixAmount1": 0.4722, "MatrixAmount2": 0.4722},
        "stale":   {"MatrixAmount1": 0.0555, "MatrixAmount2": 0.0555},
        # 2026-12-06 ear follow-up: 1/16 (0.4722) audibly too weak (rms only
        # -0.2 dB vs bf -2.4, spectral travel -84 vs -151 Hz from a darker
        # base) -> candidates between 1/16 and the 1/4 of 0.7.3
        "eighth":  {"MatrixAmount1": 0.4444, "MatrixAmount2": 0.4444},
        "three16": {"MatrixAmount1": 0.4167, "MatrixAmount2": 0.4167},
    },
    "estimator": "centroid",
}
E002 = {
    "variants": {
        # row 1 = Mod1 (LFO1*MW -> Pitch, raw 82); row 4 = neutral OscPitch row
        "current":      {},
        "struct":       {"MatrixAmount1": 0.5, "MatrixControlAmount1": 0.464,
                         "MatrixControlAmount4": 0.5},
        "user_quarter": {"MatrixAmount1": 0.5, "MatrixControlAmount1": 0.368,
                         "MatrixControlAmount4": 0.5},
        # CA sweep (2026-12-06): struct measured ~half the Blofeld depth
        # (0.16 vs 0.34 semi at w127), user_quarter ~3x - pin the match CA.
        "ca440":        {"MatrixAmount1": 0.5, "MatrixControlAmount1": 0.440,
                         "MatrixControlAmount4": 0.5},
        "ca455":        {"MatrixAmount1": 0.5, "MatrixControlAmount1": 0.455,
                         "MatrixControlAmount4": 0.5},
        "ca464":        {"MatrixAmount1": 0.5, "MatrixControlAmount1": 0.464,
                         "MatrixControlAmount4": 0.5},
    },
    "estimator": "vibrato",
}
E003 = {
    "variants": {
        "current":     {},
        "no_spurious": {"MatrixControlAmount4": 0.5},
    },
    "estimator": "both",
}
SOUNDS = {"E001": E001, "E002": E002, "E003": E003}


def est_centroid(x: np.ndarray) -> dict:
    return {"centroid_hz": round(centroid(x), 1), "rms_db": round(rms_db(x), 1)}


def est_both(x: np.ndarray) -> dict:
    out = est_centroid(x)
    out.update(vibrato(x))
    return out


def estimator(kind: str):
    return {"centroid": est_centroid, "vibrato": vibrato,
            "both": est_both}[kind]


def log_record(rec: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def save_raw(tag: str, d: np.ndarray) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(RAW_DIR / f"{tag}.npz",
             bf=np.asarray(mono(d, "blofeld"), dtype=np.float32),
             irr=np.asarray(mono(d, "iridium"), dtype=np.float32))


def logged() -> set:
    done = set()
    if LOG.exists():
        for line in LOG.open():
            line = line.strip()
            if line:
                r = json.loads(line)
                done.add((r["sound"], r["variant"], r["wheel"]))
    return done


def take(s, sound, variant, w, sd, est):
    """One condition: Blofeld dump in the edit buffer + Iridium state from
    the current variant apply + wheel position; capture both, estimate.

    Order matters: the Blofeld patch load RESETS the mod wheel (probed
    2026-12-06: with load-after-wheel all three sounds measured dead flat on
    the Blofeld side, including E003's Filter-1-Mod raw 111). Load first,
    then hygiene, then wheel - the Session.take order from parts a-f."""
    if M.load_sndd_actual(s.bl, sd) is None:
        raise SystemExit("Blofeld readback failed")
    hygiene(s.bl, s.irr_midi)
    wheel(s.bl, s.irr_midi, w)
    time.sleep(0.2)
    s.bl.note_on(note=NOTE, velocity=100, channel=BLO_CH)
    s.irr_midi.note_on(note=NOTE, velocity=100, channel=IRR_CH)
    time.sleep(0.35)
    d = audio.record(duration=4.0, channels=None)
    s.bl.note_off(note=NOTE, channel=BLO_CH)
    s.irr_midi.note_off(note=NOTE, channel=IRR_CH)
    time.sleep(0.15)
    save_raw(f"{sound}_{variant}_{w}", d)
    bf, ir = mono(d, "blofeld"), mono(d, "iridium")
    rec = {"sound": sound, "variant": variant, "wheel": w,
           "ts": time.strftime("%Y%m%d_%H%M%S"),
           "bf": est(bf), "irr": est(ir),
           "bf_f0": round(fft_peak_hz(bf), 2),
           "irr_f0": round(fft_peak_hz(ir), 2)}
    log_record(rec)
    print(f"  {sound} {variant} w={w:>3} -> bf {rec['bf']} irr {rec['irr']}",
          flush=True)
    return rec


CRIT_PREFIXES = ("Matrix", "Lfo", "Osc", "Filter")


def crit_pairs(ov: dict) -> list[tuple[str, float]]:
    """Full Iridium state for one converter output (part-d lesson: no
    diffing - the complete state is sent every time)."""
    return [(k, v[0]) for k, v in sorted(ov.items())
            if k.startswith(CRIT_PREFIXES)]


def apply_full(irr, pairs) -> None:
    """init-patch + verified full-state apply.

    Real-sound states are ~120 crit keys (the INIT probes in parts a-f were
    ~20): the QUIR shell needs seconds to chew through a 120-line set-param
    queue, and a verify that starts too early drops the FIRST find-pid chunk
    ('no readback' on the alphabetically-first names). So: settle wait +
    output drain before verifying, and on retries re-send/verify only the
    pairs that failed.
    """
    irr.cmd("init-patch", wait=0.8)
    time.sleep(1.2)
    todo = list(pairs)
    for attempt in range(5):
        if todo:
            irr.set_many(todo)
            time.sleep(3.0 if attempt == 0 else 1.5)
            irr.drain(quiet=0.4, max_s=8.0)
        bad = bulk_verify(irr, todo)
        if not bad:
            return
        bad_names = {k for k, _ in bad}
        print(f"  apply retry {attempt + 1}: {len(bad)} bad, "
              f"first={bad[:4]}", flush=True)
        todo = [(k, v) for k, v in todo if k in bad_names]
    raise SystemExit(f"state application failed, power-cycle: {todo[:6]}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sounds", default="E001,E002,E003")
    args = ap.parse_args(argv)

    s = type("S", (), {})()          # tiny session container
    s.bl = midi.connect("blofeld")
    s.irr = Iridium()
    s.irr_midi = midi.connect("iridium")
    done = logged()
    try:
        # pre-warm the pid cache while the shell is idle (one find-pid pass
        # for every crit name of every sound - later verifies are pure
        # get-param round-trips)
        wanted = args.sounds.split(",")
        all_crit = []
        for loc in wanted:
            sd = bd.parse_sndd(
                (REPO / f"dumps/banks/E/{loc}.bin").read_bytes())["sdata"]
            all_crit += [k for k, _ in crit_pairs(overrides_for(sd))]
        bulk_pids(s.irr, sorted(set(all_crit)))
        print(f"pid cache warmed: {len(set(all_crit))} names", flush=True)
        for loc in wanted:
            spec = SOUNDS[loc]
            parsed = bd.parse_sndd(
                (REPO / f"dumps/banks/E/{loc}.bin").read_bytes())
            sd = parsed["sdata"]
            est = estimator(spec["estimator"])
            print(f"== {loc} {parsed['name']!r} (chk_ok={parsed['chk_ok']})",
                  flush=True)
            for variant, changes in spec["variants"].items():
                ov = overrides_for(sd)          # full 0.7.5 state (tuples)
                merged = dict(ov)
                for k, v in changes.items():
                    merged[k] = (float(v),)
                apply_full(s.irr, crit_pairs(merged))
                for w in WHEELS:
                    if (loc, variant, w) in done:
                        continue
                    take(s, loc, variant, w, sd, est)
    finally:
        s.bl.close()
        s.irr_midi.close()
        s.irr.close()
    print("done.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
