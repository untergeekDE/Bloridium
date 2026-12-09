#!/usr/bin/env python3
"""confirm_073_074.py - empirical confirmation of the 0.7.3/0.7.4 converter
changes on the INIT sound (CALIBRATE.md section 1 method), plus the design
probes for the Blofeld Modifier -> Iridium matrix product (E048).

Parts (select with --parts a,b,c,...):
  a  0.7.3a WHEEL_SRC_AMOUNT_SCALE: Mod Wheel -> Pitch rows. Sweeps the Blofeld
     raw amount AND the wheel position, compares the Iridium (shipped converter
     output = quartered) against the Blofeld, and additionally measures the
     UNQUARTERED (0.7.2) amount on the device -> shows which variant matches.
  b  0.7.3b MATRIX_CTRL_AMOUNT: LFO1*MW -> Pitch row (E002 case, raw 82). Wheel
     sweep; Iridium variants CA=0.375 (0.7.3) vs CA=0.25 (0.7.1/0.7.2).
  c  0.7.4a LfoNSync <- Clocked: clocked LFO (SDATA 164) rate match
     (T8 re-measurement, CALIBRATE 2.3).
  d  0.7.4b LfoNGlobal <- Sync: free-running LFO rate match with Sync on/off
     (E005 case: Sync=1 must NOT tempo-sync the Iridium; the 0.7.3 behavior is
     measured as the tempo-synced variant at the template SyncRatio).
  e  E048 design probe I: matrix Ctrl semantics with a STATIC controller
     (Velocity): depth(vel) for CA x Amount grid decides the ControlAmount
     units ("total = Amount + CA x ctrl" vs multiplicative gating).
  f  E048 design probe II: Ctrl=LFO 2 product structure (Src=LFO1) vs the
     Blofeld Modifier LFO1xLFO2 -> sidebands at f1 +/- f2, depth match.
  g  Real-upload check: slots 200 (E001) / 201 (E002) loaded by slot number,
     param-readback against the don_solaris_v3 qpats (is the uploaded slot the
     0.7.4 build?), then wheel 0/127 audio vs the Blofeld dumps.

Log: recordings/confirm073074/log.jsonl (one record per take, resumable);
raw audio per take in recordings/confirm073074/raw/. Usage:

  python3 scripts/confirm_073_074.py --parts a,b
  python3 scripts/confirm_073_074.py --parts f --ca 0.512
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

from bloridium import blofeld_dump as bd, qpat, qpat_map  # noqa: E402
from bloridium import audio, midi  # noqa: E402
import _measure as M  # noqa: E402
import measure_rf100 as R  # noqa: E402
import profile_init_sweep as P  # noqa: E402
from profile_todo_measure import (  # noqa: E402
    base_values, overrides_for, with_overrides,
)
from _device_tool import Iridium  # noqa: E402
from ab_a001_lfo import pitch_track  # noqa: E402

SR = audio.SAMPLERATE
NOTE = 60
NOTE_HZ = 261.63
LOG_DIR = REPO / "recordings/confirm073074"
RAW_DIR = LOG_DIR / "raw"
LOG = LOG_DIR / "log.jsonl"

BLO_CH = 4      # Blofeld global channel (0-based)
IRR_CH = 5      # Iridium Part 1 (0-based, MIDI ch 6)


# ---------------------------------------------------------------- common
def isolation(extra: dict) -> bytes:
    """Init A066 single-sine isolation (param_survey._f_isolation pattern)."""
    b = {8: 4, 24: 0, 40: 0, 61: 127, 62: 0, 63: 0, 64: 0, 65: 0,
         77: 1, 78: 127, 80: 0, 87: 64, 89: 0, 97: 0,
         128: 0, 129: 0, 144: 0, 145: 0,
         6: 0, 10: 0, 50: 0, 51: 64, 109: 0, 123: 0,
         160: 0, 161: 40, 163: 0, 164: 0, 165: 0, 166: 0, 167: 64,
         172: 0, 173: 40, 175: 0, 176: 0, 177: 0, 178: 0, 179: 64}
    for m in range(16):
        b[261 + 3 * m] = 0
        b[262 + 3 * m] = 0
        b[263 + 3 * m] = 64
    b.update(extra)
    return with_overrides(P.load_init()["sdata"], b)


def hygiene(bl, irr) -> None:
    for s in (bl, irr):
        for ch in range(16):
            s.control_change(123, 0, channel=ch)     # all notes off
    for ch in range(16):
        bl.control_change(7, 127, channel=ch)        # Blofeld volume only
    # Iridium CC7 != volume here (probe 2026-11-28: cc7_writes_mainvolume False)
    bl.control_change(1, 0, channel=BLO_CH)
    irr.control_change(1, 0, channel=IRR_CH)


def wheel(bl, irr, val: int) -> None:
    bl.control_change(1, val, channel=BLO_CH)
    irr.control_change(1, val, channel=IRR_CH)


def mono(d, which: str) -> np.ndarray:
    return np.asarray(d[list(audio.CHANNELS[which]), :], dtype=np.float64).mean(axis=0)


def log_record(rec: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def logged_keys(part: str) -> set:
    done = set()
    if LOG.exists():
        for line in LOG.open():
            line = line.strip()
            if line:
                r = json.loads(line)
                if r.get("part") == part:
                    done.add(tuple(sorted(r.get("cond", {}).items(),
                                          key=lambda kv: kv[0])))
    return done


def cond_key(c: dict) -> tuple:
    return tuple(sorted(c.items(), key=lambda kv: kv[0]))


def save_raw(tag: str, d: np.ndarray) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(RAW_DIR / f"{tag}.npz",
             bf=np.asarray(mono(d, "blofeld"), dtype=np.float32),
             irr=np.asarray(mono(d, "iridium"), dtype=np.float32))


def base_apply(irr, base_ov) -> None:
    """init-patch + verified base apply (CALIBRATE 1.2/1.6)."""
    irr.cmd("init-patch", wait=0.8)
    time.sleep(1.2)
    crit = [(k, v[0]) for k, v in sorted(base_ov.items())
            if k.startswith(("Matrix", "Lfo", "Osc", "Filter"))]
    bad = None
    for attempt in range(4):
        irr.set_many(crit)
        time.sleep(0.25)
        bad = bulk_verify(irr, crit)
        if not bad:
            return
        print(f"  base apply retry {attempt + 1}: bad={bad[:4]}", flush=True)
        time.sleep(0.8)
        if attempt == 2:
            irr.cmd("init-patch", wait=0.8)
            time.sleep(1.2)
    raise SystemExit(f"base application failed, power-cycle: {bad[:6]}")


# ---- fast bulk shell helpers (single flush instead of ~2 s per param) ------
_PID_CACHE: dict[str, int] = {}


def bulk_pids(irr, names) -> dict[str, int]:
    """Resolve many param names to pids (chunked - the QUIR output buffer
    drops answers when too many lines are queued at once)."""
    missing = [n for n in dict.fromkeys(names) if n not in _PID_CACHE]
    for i in range(0, len(missing), 12):
        chunk = missing[i:i + 12]
        irr.drain(quiet=0.15, max_s=1.5)
        for n in chunk:
            irr.line(f"find-pid {n}", wait=0.06)
        buf = ""
        import re as _re
        for _ in range(10):
            irr._send(0x55)
            buf += irr._read(0.8).decode("ascii", "replace")
            done = sum(1 for n in chunk
                       if _re.search(rf"Param {_re.escape(n)} has pid", buf))
            if done >= len(chunk):
                break
        for n in chunk:
            m = _re.search(rf"Param {_re.escape(n)} has pid (-?\d+)", buf)
            if m and int(m.group(1)) >= 0:
                _PID_CACHE[n] = int(m.group(1))
    return {n: _PID_CACHE[n] for n in names if n in _PID_CACHE}


def bulk_get(irr, names) -> dict[str, float]:
    """Read many params in chunked shell round-trips (12 per flush - the
    QUIR output buffer drops answers when too many lines are queued)."""
    pids = bulk_pids(irr, names)
    got: dict[str, float] = {}
    items = [(n, p) for n, p in pids.items()]
    for i in range(0, len(items), 12):
        chunk = items[i:i + 12]
        irr.drain(quiet=0.15, max_s=1.5)
        for n, pid in chunk:
            irr.line(f"get-param {pid}", wait=0.06)
        buf = ""
        import re as _re
        for _ in range(10):
            irr._send(0x55)
            buf += irr._read(0.8).decode("ascii", "replace")
            done = sum(1 for _n, pid in chunk if f"Param {pid} = " in buf)
            if done >= len(chunk):
                break
        for n, pid in chunk:
            m = _re.search(rf"Param {pid} = (-?[\d.]+)", buf)
            if m:
                got[n] = float(m.group(1))
    return got


def bulk_verify(irr, pairs, tol: float = 5e-3) -> list:
    """Readback verification for many (name, value) pairs; mismatch list."""
    names = [k for k, _ in pairs]
    want = dict(pairs)
    got = bulk_get(irr, names)
    bad = []
    for k, v in want.items():
        if k not in got:
            bad.append((k, "no readback"))
        elif abs(got[k] - v) > tol:
            bad.append((k, got[k]))
    return bad


def crit_state(ov) -> dict:
    """The full Iridium state for one converter output (no diffing)."""
    return {k: v[0] for k, v in sorted(ov.items())
            if k.startswith(("Matrix", "Lfo", "Osc", "Filter"))}


# ---------------------------------------------------------------- estimators
def fft_peak_hz(x: np.ndarray, sr: int = SR) -> float:
    """Dominant spectral peak (static pitch)."""
    seg = x[int(0.3 * sr):]
    w = np.hanning(len(seg))
    X = np.abs(np.fft.rfft(seg * w, 4 * len(seg)))
    f = np.fft.rfftfreq(4 * len(seg), 1 / sr)
    m = f > 40.0
    return float(f[m][int(np.argmax(X[m]))])


def cents(hz: float, ref: float = NOTE_HZ) -> float:
    return 1200.0 * float(np.log2(max(hz, 20.0) / ref))


def traj(x: np.ndarray) -> np.ndarray:
    return pitch_track(np.asarray(x, dtype=np.float64), f0=NOTE_HZ)


def vibrato(x: np.ndarray) -> dict:
    """Vibrato depth (semi p2p/2) and rate (Hz) from the pitch trajectory.

    Rate from median crossings normalized by the ACTUAL trajectory duration
    (traj_stats normalizes by its own DUR constant - not usable here)."""
    semi = traj(x)
    if len(semi) < 64:
        return {"depth": 0.0, "rate": 0.0}
    lo, hi = float(np.percentile(semi, 2)), float(np.percentile(semi, 98))
    depth = (hi - lo) / 2.0
    d = semi - np.median(semi)
    sign = np.sign(d)
    cross = float(np.sum((sign[1:] * sign[:-1]) < 0))
    dur_eff = (len(semi) - 1) * 256.0 / SR
    rate = cross / 2.0 / max(dur_eff, 1e-6)
    return {"depth": round(depth, 4), "rate": round(rate, 3)}


def traj_fft(x: np.ndarray, lo=0.05, hi=20.0) -> dict:
    """Modulation spectrum of the pitch trajectory: peak list (rate, amp)."""
    semi = traj(x)
    if len(semi) < 128:
        return {"peaks": []}
    y = semi - semi.mean()
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    f = np.fft.rfftfreq(len(y), 256 / SR)
    m = (f >= lo) & (f <= hi)
    fm, Ym = f[m], Y[m]
    peaks = []
    order = np.argsort(Ym)[::-1]
    for k in order[:6]:
        if Ym[k] < 0.05 * max(Ym.max(), 1e-12):
            break
        peaks.append((round(float(fm[k]), 3), round(float(Ym[k]), 4)))
    return {"peaks": peaks}


def centroid(x: np.ndarray, sr: int = SR) -> float:
    seg = x[int(0.3 * sr):]
    win = min(2400, len(seg))
    w = np.hanning(win)
    X = np.abs(np.fft.rfft(seg[:win] * w))
    f = np.fft.rfftfreq(win, 1 / sr)
    return float((f * X).sum() / max(X.sum(), 1e-12))


# ---------------------------------------------------------------- session
class Session:
    def __init__(self):
        self.bl = midi.connect("blofeld")
        self.irr = Iridium()
        self.irr_midi = midi.connect("iridium")

    def close(self):
        self.bl.close()
        self.irr_midi.close()
        self.irr.close()

    def take(self, part, cond, sd, irr_sets=None, dur=2.0, vel=100,
             wheel_val=None, pre=0.35, estimator=None, tag=None,
             verify_keys=None):
        """One condition: Blofeld SDATA + the FULL Iridium state dict (no
        diffing - the part-d lesson: a Sync=1 variant take froze every
        following take because a diff never re-sent Lfo1Sync), one capture of
        both devices, estimator on both channels."""
        actual = M.load_sndd_actual(self.bl, sd)
        if actual is None:
            raise SystemExit("Blofeld readback failed")
        if irr_sets:
            self.irr.set_many(sorted(irr_sets.items()))
            if verify_keys:
                pairs = [(k, irr_sets[k]) for k in verify_keys if k in irr_sets]
                bad = bulk_verify(self.irr, pairs)
                if bad:
                    print(f"  WARN irr set: {bad[:4]}", flush=True)
        hygiene(self.bl, self.irr_midi)
        if wheel_val is not None:
            wheel(self.bl, self.irr_midi, wheel_val)
            time.sleep(0.1)
        self.bl.note_on(note=NOTE, velocity=vel, channel=BLO_CH)
        self.irr_midi.note_on(note=NOTE, velocity=vel, channel=IRR_CH)
        time.sleep(pre)
        d = audio.record(duration=dur, channels=None)
        self.bl.note_off(note=NOTE, channel=BLO_CH)
        self.irr_midi.note_off(note=NOTE, channel=IRR_CH)
        time.sleep(0.15)
        save_raw(tag or f"{part}_{'_'.join(str(v) for v in cond.values())}", d)
        bf, ir = mono(d, "blofeld"), mono(d, "iridium")
        rec = {"part": part, "cond": cond, "ts": time.strftime("%Y%m%d_%H%M%S")}
        rec["bf"] = estimator(bf) if estimator else {}
        rec["irr"] = estimator(ir) if estimator else {}
        rec["bf_f0"] = fft_peak_hz(bf)
        rec["irr_f0"] = fft_peak_hz(ir)
        log_record(rec)
        print(f"  {part} {cond} -> bf {rec['bf']} irr {rec['irr']}", flush=True)
        return rec


# ---- part a: Mod Wheel -> Pitch rows --------------------------------------
def part_a(s: Session, amounts, wheels) -> None:
    print("== part a: Wheel->Pitch (0.7.3 quartering)", flush=True)
    base_sd = isolation({261: 16, 262: 0, 263: 64})   # row 1: Wheel -> Pitch
    base_ov = overrides_for(base_sd)
    base_apply(s.irr, base_ov)
    done = logged_keys("a")
    for amt in amounts:
        sd = isolation({261: 16, 262: 0, 263: amt})
        ov = overrides_for(sd)          # shipped converter output (quartered)
        amt_shipped = ov["MatrixAmount1"][0]
        variants = [("quarter", amt_shipped)]
        if amt != 64:
            variants.append(("full", qpat_map.amt_bipolar(amt)))   # 0.7.2
        for w in wheels:
            for variant, matrix_amt in variants:
                ck = cond_key({"amt": amt, "wheel": w, "variant": variant})
                if ck in done:
                    continue
                sets = crit_state(ov)
                sets["MatrixAmount1"] = float(matrix_amt)
                s.take("a", {"amt": amt, "wheel": w, "variant": variant},
                       sd, irr_sets=sets, dur=1.6, wheel_val=w,
                       verify_keys=("MatrixAmount1", "MatrixSrc1", "MatrixDst1",
                                    "MatrixOnOff1"),
                       estimator=lambda x: {"cents": round(cents(fft_peak_hz(x)), 1)})


# ---- part b: LFO1*MW ctrl row ---------------------------------------------
def part_b(s: Session, wheels, cas=(0.375, 0.25)) -> None:
    print("== part b: LFO1*MW -> Pitch ctrl amount (0.7.3b)", flush=True)
    base_sd = isolation({261: 2, 262: 0, 263: 82})   # E002 Mod1: LFO1*MW->Pitch 82
    base_ov = overrides_for(base_sd)
    base_apply(s.irr, base_ov)
    done = logged_keys("b")
    for w in wheels:
        for ca in cas:
            ck = cond_key({"wheel": w, "ca": ca})
            if ck in done:
                continue
            sets = crit_state(base_ov)
            sets["MatrixControlAmount1"] = float(ca)
            s.take("b", {"wheel": w, "ca": ca}, base_sd, irr_sets=sets,
                   dur=4.0, wheel_val=w,
                   verify_keys=("MatrixControlAmount1", "MatrixControl1",
                                "MatrixAmount1", "Lfo1Speed", "Lfo1Sync",
                                "Lfo1Global"),
                   estimator=vibrato)


# ---- part c: clocked LFO (0.7.4a) -----------------------------------------
def part_c(s: Session, raws=(96, 108)) -> None:
    print("== part c: Clocked LFO rate (0.7.4a / T8)", flush=True)
    base_sd = isolation({164: 1, 161: 96, 261: 1, 262: 0, 263: 77})
    base_ov = overrides_for(base_sd)
    base_apply(s.irr, base_ov)
    done = logged_keys("c")
    for raw in raws:
        sd = isolation({164: 1, 161: raw, 261: 1, 262: 0, 263: 77})
        ov = overrides_for(sd)
        ck = cond_key({"clock_raw": raw})
        if ck in done:
            continue
        sets = crit_state(ov)
        s.take("c", {"clock_raw": raw}, sd, irr_sets=sets, dur=10.0,
               verify_keys=("Lfo1Sync", "Lfo1SyncRatio", "Lfo1Speed",
                            "MatrixAmount1"),
               estimator=vibrato)


# ---- part d: free LFO + Sync byte (0.7.4b) ---------------------------------
def part_d(s: Session, raws=(20, 36, 40), syncs=(0, 1)) -> None:
    print("== part d: free LFO speed + Sync/Global (0.7.4b)", flush=True)
    base_sd = isolation({161: 40, 163: 0, 261: 1, 262: 0, 263: 77})
    base_ov = overrides_for(base_sd)
    base_apply(s.irr, base_ov)
    done = logged_keys("d")
    tpl = base_values()
    for raw in raws:
        for sync in syncs:
            sd = isolation({161: raw, 163: sync, 261: 1, 262: 0, 263: 77})
            ov = overrides_for(sd)
            dur = 12.0 if raw <= 24 else 6.0
            ck = cond_key({"speed_raw": raw, "sync": sync, "variant": "074"})
            if ck not in done:
                sets = crit_state(ov)
                s.take("d", {"speed_raw": raw, "sync": sync, "variant": "074"},
                       sd, irr_sets=sets, dur=dur,
                       verify_keys=("Lfo1Speed", "Lfo1Sync", "Lfo1Global",
                                    "Lfo1Decay", "MatrixAmount1"),
                       estimator=vibrato)
            # 0.7.3 behavior: LfoNSync <- Sync byte; SyncRatio from the clock
            # index (the raw is a Hz speed here, so the ratio lands at huge
            # beat counts -> the LFO is practically frozen); Global never written
            ck = cond_key({"speed_raw": raw, "sync": sync, "variant": "073"})
            if ck not in done and sync:
                sets = crit_state(ov)
                beats = qpat_map.blofeld_lfo_clock_beats(raw)
                sets["Lfo1Sync"] = 1.0
                sets["Lfo1SyncRatio"] = float(
                    qpat_map.iridium_sync_ratio_index(beats))
                sets["Lfo1Global"] = float(tpl.get("Lfo1Global", 0.0))
                s.take("d", {"speed_raw": raw, "sync": sync, "variant": "073"},
                       sd, irr_sets=sets, dur=dur,
                       verify_keys=("Lfo1Sync", "Lfo1SyncRatio", "Lfo1Global"),
                       estimator=vibrato)


# ---- part e: Ctrl=Velocity semantics (E048 design probe I) -----------------
def part_e(s: Session, ctrl_enum=33.0,
           cas=(0.625, 0.75, 1.0), vels=(30, 127),
           amounts=(0.5, 0.55)) -> None:
    print("== part e: matrix Ctrl semantics, static ctrl (Velocity)", flush=True)
    # Blofeld: Modifier 1 = LFO1 * Velocity (A=1, B=11, op '*'), row -> Pitch 77
    base_sd = isolation({245: 1, 246: 11, 247: 2, 248: 64,
                        261: 25, 262: 0, 263: 77})
    base_ov = overrides_for(base_sd)
    base_apply(s.irr, base_ov)
    done = logged_keys("e")
    for ce in (ctrl_enum,):
        for amt in amounts:
            for ca in cas:
                for vel in vels:
                    ck = cond_key({"ctrl_enum": ce, "ca": ca, "vel": vel,
                                    "amt": amt})
                    if ck in done:
                        continue
                    # Iridium design candidate: Src=LFO1, Ctrl=<enum>,
                    # Dst=Pitch; Amount and ControlAmount under test
                    sets = {"MatrixSrc1": 7.0, "MatrixControl1": float(ce),
                            "MatrixControlAmount1": float(ca),
                            "MatrixDst1": 1.0, "MatrixAmount1": float(amt),
                            "MatrixOnOff1": 1.0}
                    s.take("e", {"ctrl_enum": ce, "ca": ca, "vel": vel,
                                 "amt": amt}, base_sd,
                           irr_sets=sets, dur=4.0, vel=vel, estimator=vibrato)


# ---- part f: Ctrl=LFO2 product (E048 design probe II) ---------------------
def part_f(s: Session, cas=(0.512, 0.625, 0.75), amt=0.5) -> None:
    print("== part f: Src=LFO1 x Ctrl=LFO2 product vs Blofeld Modifier",
          flush=True)
    # Blofeld: Modifier 1 = LFO1 * LFO2, row -> Pitch 77; LFO1 raw 30, LFO2 raw 40
    base_sd = isolation({245: 1, 246: 3, 247: 2, 248: 64,
                        161: 30, 173: 40, 261: 25, 262: 0, 263: 77})
    base_ov = overrides_for(base_sd)
    base_apply(s.irr, base_ov)
    done = logged_keys("f")
    for ca in cas:
        ck = cond_key({"ca": ca, "amt": amt})
        if ck in done:
            continue
        sets = {"MatrixSrc1": 7.0, "MatrixControl1": 8.0,
                "MatrixControlAmount1": float(ca),
                "MatrixDst1": 1.0, "MatrixAmount1": float(amt),
                "MatrixOnOff1": 1.0}
        s.take("f", {"ca": ca, "amt": amt}, base_sd, irr_sets=sets, dur=10.0,
               estimator=lambda x: traj_fft(x))


# ---- part g: real uploaded slots (E001/200, E002/201) ----------------------
PART_G_CHECKS = {
    # sound: (slot, dump, qpat, readback params that identify the build)
    "E001": (200, "dumps/banks/E/E001.bin",
             "transfer/don_solaris_v3/E001_Prophet_Brass.qpat",
             ("Osc1FinePitch", "Filter1CutOff", "MatrixAmount1",
              "MatrixSrc1", "MatrixDst1")),
    "E002": (201, "dumps/banks/E/E002.bin",
             "transfer/don_solaris_v3/E002_JP_Wannabe.qpat",
             ("Osc1FinePitch", "Filter1CutOff", "MatrixControlAmount1",
              "MatrixSrc1", "MatrixControl1", "MatrixAmount1")),
}


def part_g(s: Session, wheel_vals=(0, 127)) -> None:
    print("== part g: uploaded slots 200/201 vs Blofeld dumps", flush=True)
    done = logged_keys("g")
    results = {}
    for tag, (slot, dump, qpat_path, names) in PART_G_CHECKS.items():
        expected = qpat.load(REPO / qpat_path)["params"]
        R.load_patch(s.irr, slot)
        time.sleep(0.5)
        got = {k: v for k, v in bulk_get(s.irr, list(names)).items()}
        want = {n: expected[n]["value"] for n in names}
        match = all(isinstance(got[n], float) and abs(got[n] - want[n]) <= 0.002
                    for n in names)
        results[tag] = {"slot": slot, "got": got, "want": want, "match": match}
        print(f"  {tag} slot {slot} readback match={match}", flush=True)
        for n in names:
            print(f"    {n}: device={got[n]} qpat={want[n]}", flush=True)
        log_record({"part": "g-verify", "cond": {"sound": tag, "slot": slot},
                    "got": {k: str(v) for k, v in got.items()},
                    "want": {k: str(v) for k, v in want.items()},
                    "match": match})
        # audio: wheel 0/127 vs the Blofeld dump
        sd = bd.parse_sndd((REPO / dump).read_bytes())["sdata"]
        est = (lambda x: {"centroid_hz": round(centroid(x), 1)} if tag == "E001"
               else vibrato(x))
        for w in wheel_vals:
            ck = cond_key({"sound": tag, "wheel": w})
            if ck in done:
                continue
            hygiene(s.bl, s.irr_midi)
            wheel(s.bl, s.irr_midi, w)
            M.load_sndd_actual(s.bl, sd)
            time.sleep(0.2)
            s.bl.note_on(note=NOTE, velocity=100, channel=BLO_CH)
            s.irr_midi.note_on(note=NOTE, velocity=100, channel=IRR_CH)
            time.sleep(0.35)
            d = audio.record(duration=4.0, channels=None)
            s.bl.note_off(note=NOTE, channel=BLO_CH)
            s.irr_midi.note_off(note=NOTE, channel=IRR_CH)
            time.sleep(0.15)
            save_raw(f"g_{tag}_{w}", d)
            bf, ir = mono(d, "blofeld"), mono(d, "iridium")
            rec = {"part": "g", "cond": {"sound": tag, "wheel": w},
                   "ts": time.strftime("%Y%m%d_%H%M%S"),
                   "bf": est(bf), "irr": est(ir)}
            log_record(rec)
            print(f"  g {tag} w={w} -> bf {rec['bf']} irr {rec['irr']}",
                  flush=True)
        wheel(s.bl, s.irr_midi, 0)
    (LOG_DIR / "part_g_verify.json").write_text(json.dumps(results, indent=1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parts", default="a,b,c,d",
                    help="comma list: a,b,c,d,e,f,g")
    ap.add_argument("--amounts", default="18,64,90,111,127")
    ap.add_argument("--wheels", default="0,64,127")
    ap.add_argument("--ca", default=None,
                    help="part f CA list (e.g. 0.512,0.625)")
    args = ap.parse_args(argv)

    parts = args.parts.split(",")
    s = Session()
    try:
        if "a" in parts:
            part_a(s, [int(v) for v in args.amounts.split(",")],
                    [int(v) for v in args.wheels.split(",")])
        if "b" in parts:
            part_b(s, [int(v) for v in args.wheels.split(",")])
        if "c" in parts:
            part_c(s)
        if "d" in parts:
            part_d(s)
        if "e" in parts:
            part_e(s)
        if "f" in parts:
            cas = ([float(v) for v in args.ca.split(",")] if args.ca
                   else (0.512, 0.625, 0.75))
            part_f(s, cas)
        if "g" in parts:
            part_g(s)
    finally:
        s.close()
    print("done.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
