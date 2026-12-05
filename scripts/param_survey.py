#!/usr/bin/env python3
"""Param survey 2026-11-28: systematic Blofeld <-> Iridium parameter comparison.

Campaign runner for the reuse-first survey specified in
docs/research/superpowers/specs/2026-11-28-param-survey-design.md
(plan: docs/research/superpowers/plans/2026-11-28-param-survey.md).

33 core rows + 2 stretch rows in 4 hardware sessions. Every row is measured
under the CALIBRATE.md section 1 method (INIT isolation, readback-verified
sets, one capture per condition on both devices, physical quantities only).
Existing measurements that pass the spec's admission criteria are imported by
seeding this survey log with curated values (provenance tags); the resume
logic then measures only uncovered conditions. Tainted rows (T1/T2/T7/F7) and
the spot rows (F2/F3/T5/M1) are always measured fresh.

This module (Task 1): row registry + JSONL log with resume + seeding.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
LOG_DIR = REPO / "recordings/param_survey"

QUANTITIES = ("pitch", "time", "level", "mod_pitch", "mod_cutoff", "rate")


@dataclass(frozen=True)
class Row:
    """One survey row: a single comparable parameter comparison."""

    id: str
    title: str
    session: int
    quantity: str                      # drives the verdict bands (Task 3)
    bf_sweep: tuple[int, ...]          # Blofeld raw axis (neutral included)
    neutral_bf: int                     # base-program value = zero check
    irr_sweep: tuple[float, ...] | None = None  # Iridium device-scale axis; None = identity row (3-point spot-check)
    reuse: tuple[str, ...] = ()         # provenance tags of imported data
    spot: bool = False                  # fresh 3-point spot-check required
    cc7_exception: bool = False         # skip Iridium CC7 hygiene (row L2)
    quiet: bool = False                 # may need quiet runs (USB unplugged)
    stretch: bool = False               # only measured with --include-stretch
    takes: int = 2
    notes: str = ""


ROWS: dict[str, Row] = {
    # --- Session 1 - pitch & filters ------------------------------------
    "F1": Row("F1", "Osc Octave/Semitone -> OscNCoarsePitch", 1, "pitch",
              (52, 57, 63, 64, 65, 71, 76), 64,
              irr_sweep=(12.0, 17.0, 23.0, 24.0, 25.0, 31.0, 36.0),
              reuse=("doc:semitone_slots-2026-11-22",),
              notes="raw encodes semitones -12/-7/-1/0/+1/+7/+12 (raw 64 = +0); "
                    "irr axis is the CoarsePitch ENUM 0..48 = -24..+24 semi (24 = +0), not 0..1"),
    "F2": Row("F2", "Osc Detune -> OscNFinePitch", 1, "pitch",
              (32, 48, 56, 64, 72, 80, 96), 64,
              reuse=("doc:PROFILING-INIT-2026-11-21",), spot=True,
              notes="heterodyne cents; +/-101 cent per norm on the Blofeld"),
    "F3": Row("F3", "F1/F2 Cutoff parallel -> FilterN CutOff", 1, "pitch",
              (32, 48, 64, 80, 96, 112), 64,
              irr_sweep=(0.10, 0.25, 0.50, 0.75, 1.00),
              reuse=("doc:CALIBRATE-2026-11-14-calib-200-205",), spot=True,
              notes="Hz bridge; Blofeld semitone steps around raw 64; IR device-scale axis = the Hz curve for the fix session"),
    "F4": Row("F4", "F2 Cutoff serial -> DigiFormerAmount (per Former model)", 1,
              "pitch", (32, 48, 64, 80, 96, 112), 64,
              irr_sweep=(0.25, 0.50, 0.75, 1.00),
              notes="serial context: Filter2State=Off, DigiFormerType Nave LP24 (the SHIPPED serial model - other models are follow-up); A12: no global scalar"),
    "F5": Row("F5", "Filter Resonance -> FilterNReso / DigiFormerColor", 1, "level",
              (0, 32, 64, 80, 96, 104, 112, 120, 127), 0,
              irr_sweep=(0.25, 0.50, 0.75, 0.90),
              reuse=("doc:CALIBRATE-self-osc-threshold-raw-113",),
              notes="dB peak at f0 vs flat; threshold raw 113 -> 1.0 stands; IR device curve needed for the fix session"),
    "F6": Row("F6", "Filter Keytrack -> FilterNKeytrack", 1, "pitch",
              (0, 32, 64, 96, 127), 0,
              notes="centroid at notes 48/60/72; delta Hz per octave"),
    "F7": Row("F7", "Unisono Detune -> UnisonoDetune (+OscNWaveformSpread)", 1, "mod_pitch",
              (0, 16, 32, 64, 96, 127), 0,
              irr_sweep=(0.10, 0.25, 0.50, 0.75, 1.00),
              notes="TAINTED: 0.6.8 spread fix writes OscNWaveformSpread too - full fresh sweep, verify reads it; >=3 s takes; width compared RELATIVE (mod_pitch band)"),
    "F8": Row("F8", "Unisono Count -> UnisonoCount", 1, "mod_pitch",
              (0, 16, 48, 112), 0,
              irr_sweep=(0.0, 1.0, 3.0, 7.0),
              reuse=("doc:TODO-MEASURE-2026-11-21",),
              notes="raw = enum<<4 (0/1/3/7 = 1/2/4/8 voices, qpat_map.unison_count); irr axis = the UnisonoCount enum; width compared RELATIVE (mod_pitch band)"),
    # --- Session 2 - times ----------------------------------------------
    "T1": Row("T1", "AmpEnv Attack -> AmpEnvAttack", 2, "time",
              (0, 32, 64, 96, 127), 0,
              notes="TAINTED: 0.6.2 anchors measured under Lin, shipped curve is RC - fresh under shipped curves"),
    "T2": Row("T2", "AmpEnv Decay -> AmpEnvDecay", 2, "time",
              (0, 32, 64, 96, 127), 64,
              notes="TAINTED: as T1, shipped curve is Exp"),
    "T3": Row("T3", "AmpEnv Release -> AmpEnvRelease", 2, "time",
              (0, 32, 64, 96, 127), 64,
              notes="-60 dB after the KNOWN note-off instant (no detection); still linear in the converter"),
    "T4": Row("T4", "FilterEnv Attack/Decay/Release -> Filter1/2 Env*", 2, "time",
              (0, 32, 64, 96, 127), 64,
              notes="subparams attack/decay/release (sdata 199/201/205); cutoff trajectory, same thresholds as T1-T3"),
    "T5": Row("T5", "Glide Rate -> GlideRate", 2, "time",
              (40, 50, 64, 70, 85, 100), 64,
              reuse=("doc:GLIDE-2026-11-21",), spot=True,
              notes="10-90% glide C3->C5; anchors exist both sides"),
    "T6": Row("T6", "LFO Speed -> LfoNSpeed", 2, "rate",
              (20, 30, 40, 50, 60, 70, 80), 40,
              reuse=("doc:LFO-2026-11-21-A7",),
              notes="raw axis + converted IR axis covered by A7; NEW: Iridium device-scale axis (norm 0-1)"),
    "T7": Row("T7", "LFO Fade -> LfoNAttack/LfoNDecay", 2, "time",
              (16, 40, 64, 80, 96, 112), 64,
              notes="TAINTED: 2026-11-21 data predates 0.6.6 (LfoNDecay=0 killed the LFO) - focused fresh sweep, verify LfoNDecay=1.0"),
    "T8": Row("T8", "Clocked LFO -> LfoNSync/SyncRatio", 2, "rate",
              (96, 102, 106, 110, 114, 118, 122, 126), 96,
              irr_sweep=(16.0, 18.0, 20.0, 22.0, 24.0),
              notes="clock indices (raw//2 -> BLO_LFO_BARS); slow indices (raw < 90: "
                    "periods > minutes) are unmeasurable in a take - fast region only; "
                    "SyncRatio irr axis = enum index (16=4 beats .. 24=1/16); "
                    "measured against documented 120 BPM"),
    "T9": Row("T9", "FX Delay time (Effect 2 p4/p11)", 2, "time",
              (32, 64, 96, 112, 127), 64, quiet=True,
              notes="echo spacing via tail autocorrelation; converter writes NO delay "
                    "time - the gap is the finding; fx state carried by irr_apply "
                    "(FX2Type Delay=5.0), fx policy 'none'"),
    # --- Session 3 - levels & velocity ----------------------------------
    "L1": Row("L1", "Mixer Osc Level 1-3 -> OscNVol", 3, "level",
              (0, 32, 64, 96, 127), 64,
              notes="dB RMS vs reference osc; representative slots Osc 1 + Osc 2"),
    "L2": Row("L2", "Amplifier Volume -> MainVolume", 3, "level",
              (0, 32, 64, 96, 127), 127, cc7_exception=True,
              notes="CC7 collision probe at session 0 decides the hygiene exception"),
    "L3": Row("L3", "RingMod Level/Balance -> RingmodOsc12", 3, "level",
              (0, 32, 64, 96, 127), 0, quiet=True,
              notes="sideband level at f2-f1/f2+f1; only O1->O2"),
    "L4": Row("L4", "Filter Drive -> FX Drive", 3, "level",
              (0, 32, 64, 96, 127), 0, quiet=True,
              notes="THD + dB gain at f0; context 12dB LP + drive or F2 (24dB sat. LP skips FX1 Drive by design, qpat_map.py:1089)"),
    "L5": Row("L5", "AmpVelo -> matrix Vel->Volume", 3, "level",
              (0, 32, 64, 96, 127), 0,
              notes="dB vs velocity 20/40/60/80/100/127 at x3 gains; AmpVeloAmount=0 (matrix row carries it)"),
    "L6": Row("L6", "Filter Env Velocity -> FilterNVeloAmount", 3, "mod_pitch",
              (0, 32, 64, 96, 127), 0,
              notes="cutoff shift vs velocity sweep; unipolar trap unverified"),
    # --- Session 4 - mod depths & FX ------------------------------------
    "M1": Row("M1", "Matrix->Pitch amount -> Constant->Osc1Pitch", 4, "mod_pitch",
              (64, 77, 90, 103, 116, 127), 64,
              irr_sweep=(0.80, 0.90, 1.00),
              reuse=("doc:MATRIX_PITCH_CAL-2026-11-21",), spot=True,
              notes="static semitones via FFT peak (shifts reach +24 semi - "
                    "heterodyne would lose lock); spot + IR high-amount region "
                    "> 0.748 (beyond the convertible range)"),
    "M2": Row("M2", "LFO->Pitch depth (direct + matrix)", 4, "mod_pitch",
              (64, 72, 80, 88, 96, 104, 112, 120, 127), 64,
              irr_sweep=(0.80, 0.90, 1.00),
              reuse=("doc:LFO-PITCH-CALIB-2026-11-26",),
              notes="A8 covers 64-127 both paths (direct==matrix, readback-verified); "
                    "NEW: Iridium device-scale axis > 0.748; raw 127 stays fresh "
                    "(doc: both trackers saturate there)"),
    "M3": Row("M3", "LFO->F1/F2 Cutoff depth", 4, "mod_cutoff",
              (64, 72, 80, 88, 96, 104, 112, 120, 127), 64,
              irr_sweep=(0.80, 0.90, 1.00),
              reuse=("doc:LFO-CUTOFF-CALIB-2026-11-26",),
              notes="confirmed <= raw 103 / <= 0.75; NEW: IR axis > 0.75 (A9b "
                    "unblock - A9's inert rows were readback-verified, this "
                    "sweep decides whether dst 109 works at deep amounts)"),
    "M4": Row("M4", "Filter Env Amount -> FilterNEnvAmount", 4, "mod_pitch",
              (64, 77, 90, 103, 116, 127), 64,
              reuse=("doc:FILTER-ENV-2026-11-27",),
              notes="A10 prior context only - NOT imported (IR applies were "
                    "unverified/may have been swallowed, the doc's own "
                    "correction); the fresh verified sweep un-confounds A10. "
                    "Sustained centroid + transient peak; sustain-0.5 "
                    "sub-condition deferred (runner has no sub-conditions)"),
    "M5": Row("M5", "PWM Amount -> WF Warp", 4, "mod_cutoff",
              (0, 32, 64, 96, 127), 64,
              reuse=("doc:TODO-MEASURE-pulse_amt-2026-11-21",),
              notes="A1 prior context only - NOT imported (IR modulation flat "
                    "~0.2 at EVERY amount incl. neutral = the swallowed-apply "
                    "signature). Converter bug: amt!=0 should be amt!=64 "
                    "(bipolar, 64=neutral) - document, do not fix here"),
    "M6": Row("M6", "Pulsewidth static -> OscNWaveformPW / WT Position", 4, "level",
              (0, 32, 64, 96, 127), 64,
              notes="harmonic ratios vs PW, pulse osc; wavetable-mode position spot-check on Osc 1"),
    "M7": Row("M7", "Amp Mod amount -> matrix->Volume", 4, "level",
              (64, 80, 96, 112, 127), 64,
              notes="tremolo depth dB"),
    "M8": Row("M8", "Filter Pan amount -> matrix->F1 Pan", 4, "level",
              (0, 64, 127), 64,
              reuse=("doc:Test-E-2026-11-21",),
              notes="Test E is a cos similarity (0.997/0.998 at the extremes), "
                    "not a pan-position quantity - not importable; measured "
                    "fresh instead (stereo L/R balance, only 3 values). "
                    "Shipped mapping: bipolar_amount_full (divisor 127)"),
    "L7": Row("L7", "FX Chorus Rate/Depth/Mix -> Chorus*", 4, "rate",
              (0, 32, 64, 96, 127), 64,
              notes="sweep axis = Effect 1 Parameter 1 (speed; the rate-class "
                    "primary); mix/depth fixed mid - the AM depth at the "
                    "measured rate rides along as an extra measure; the mix "
                    "mapping (ChorusDryWet=norm) is the A3-verified pattern"),
    "L8": Row("L8", "Reverb Mix/Decay -> ReverbGain/ReverbTime", 4, "level",
              (0, 32, 64, 96, 127), 64, quiet=True,
              reuse=("doc:todo_measure_reverb-2026-11-21",),
              notes="sweep axis = Effect 2 Mix (A3-comparable tail level, "
                    "seeded 0/32/64/127); the DECAY slope (dB/s over the "
                    "tail, ReverbTime fixed mid) is the NEW measure riding "
                    "along in the same captures"),
    "L9": Row("L9", "Flanger/Phaser Rate/Depth/Mix (stretch)", 4, "rate",
              (0, 32, 64, 96, 127), 64, stretch=True,
              notes="same estimators as L7; session 4 only if time permits"),
    "L10": Row("L10", "FX Delay Feedback (stretch)", 4, "level",
               (0, 32, 64, 96, 127), 64, stretch=True,
               notes="dB decay per echo repeat"),
}

SESSIONS: dict[int, list[str]] = {
    1: ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"],
    2: ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9"],
    3: ["L1", "L2", "L3", "L4", "L5", "L6"],
    4: ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "L7", "L8", "L9", "L10"],
}

# Curated legacy values per row (provenance-tagged); filled by the session
# tasks (Tasks 6-9) from the research docs named in each row's `reuse`.
SEEDS: dict[str, list[dict]] = {}


# ---- JSONL log with resume ---------------------------------------------

def append_record(path: Path, rec: dict) -> None:
    """Append one JSON line to the survey log (flushed)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()


def load_log(path: Path) -> set[tuple[str, str, float, int]]:
    """Resume keys: (row, axis, value, take) of every logged record."""
    path = Path(path)
    done: set[tuple[str, str, float, int]] = set()
    if not path.exists():
        return done
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            done.add((rec["row"], rec["axis"], float(rec["value"]), int(rec["take"])))
    return done


def seed_log(log: Path, rows: list[str]) -> int:
    """Append SEEDS records for `rows` that are not logged yet; return count."""
    done = load_log(log)
    n = 0
    for rid in rows:
        for rec in SEEDS.get(rid, []):
            key = (rec["row"], rec["axis"], float(rec["value"]), int(rec["take"]))
            if key in done:
                continue
            append_record(log, rec)
            done.add(key)
            n += 1
    return n


# ---- verdict bands (Task 3) ----------------------------------------------

QUANTITY_BANDS: dict[str, dict] = {
    "pitch": {"cents": 10.0},           # 1200*log2(irr/bf); strict
    "time": {"ratio_lo": 0.75, "ratio_hi": 4 / 3},
    "level": {"db": 1.5},
    "mod_pitch": {"rel": 0.10},
    "mod_cutoff": {"db": 2.0},
    "rate": {"rel": 0.10},
}

# log-x interpolation for these quantities (device scales are log there)
_LOGX_QUANTITIES = ("pitch", "time", "rate")


def _rel_spread(pts) -> float:
    ys = [float(m) for _, m in pts]
    lo, hi = min(ys), max(ys)
    scale = max(abs(lo), abs(hi), 1e-9)
    return (hi - lo) / scale


def _interp(pts, x: float, logx: bool) -> float:
    """Interpolate a (value, measured) curve at x; flat outside the range."""
    pts = sorted(pts)
    xs = [float(v) for v, _ in pts]
    ys = [float(m) for _, m in pts]
    if logx and min(xs) <= 0:
        logx = False
    if logx:
        xs, x = np.log2(xs), np.log2(max(x, 1e-9))
    import bisect
    i = bisect.bisect_left(xs, x)
    if i <= 0:
        return ys[0]
    if i >= len(xs):
        return ys[-1]
    x0, x1, y0, y1 = xs[i - 1], xs[i], ys[i - 1], ys[i]
    if x1 == x0:
        return y0
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def evaluate_row(quantity: str, bf_pts, irr_pts,
                 convert=None) -> tuple[str, dict]:
    """Verdict for one row: compare the Blofeld curve against the Iridium
    curve, either pairwise (aligned lists, convert=None) or at the converted
    Blofeld points (interpolating the Iridium device-scale curve).

    Returns ("confirmed" | "curve" | "broken" | "na", details). Bands per the
    spec: pitch +-10 cents (strict; the spec's "or +-5 % Hz, whichever looser"
    clause was a drafting slip - it would confirm 84-cent errors, and the
    plan's pitch tests pin 15 cents -> curve), times ratio 0.75..1.33,
    levels +-1.5 dB, mod->pitch +-10 % relative, mod->cutoff +-2 dB,
    rate +-10 %. Bands are post-hoc re-appliable to the recorded curves.
    """
    import math

    band = QUANTITY_BANDS[quantity]
    logx = quantity in _LOGX_QUANTITIES
    bf_pts = sorted(bf_pts)
    irr_pts = sorted(irr_pts)

    bf_inert = _rel_spread(bf_pts) <= 0.02
    irr_inert = _rel_spread(irr_pts) <= 0.02
    if bf_inert and irr_inert:
        return "na", {"reason": "both inert"}
    if bf_inert or irr_inert:
        return "broken", {"reason": "one-sided inert"}

    if convert is not None:
        pairs = []
        for v, m in bf_pts:
            mi = _interp(irr_pts, float(convert(v)), logx)
            pairs.append((v, float(m), float(mi)))
    else:
        if len(bf_pts) != len(irr_pts):
            return "broken", {"reason": "curve length mismatch"}
        pairs = [(bv, float(bm), float(im))
                 for (bv, bm), (_, im) in zip(bf_pts, irr_pts)]

    # drop nan pairs (fast stages measured sub-frame, etc.) - they must not
    # poison the monotonicity or band verdicts (session-2 evidence)
    pairs = [(v, m, mi) for v, m, mi in pairs
             if m == m and mi == mi]
    if len(pairs) < 2:
        return "na", {"reason": "all-nan pairs"}

    # level quantities: normalize per device by its own median. Absolute dB
    # across devices is meaningless - the rig has a ~9 dB input-gain offset
    # between Blofeld (Scarlett 3/4) and Iridium (5/6) channels (L1 session-3
    # evidence: identical program measured -24.6 vs -33.6 dBFS). The verdict
    # must judge the CURVE shape, not the gain structure. Depth measures
    # (mod_cutoff etc.) are ratios already - gain-independent - and must NOT
    # be normalized.
    if quantity == "level":
        bf_med = float(np.median([m for _, m, _ in pairs]))
        irr_med = float(np.median([mi for _, _, mi in pairs]))
        pairs = [(v, m - bf_med, mi - irr_med) for v, m, mi in pairs]

    # monotonicity: opposite directions between neighbours -> broken.
    # A deadband of 2 % of each device's span absorbs noise dips (F5 evidence:
    # 36.63 -> 36.61 dB was noise, not a real sign flip).
    bf_vals = [m for _, m, _ in pairs]
    irr_vals = [mi for _, _, mi in pairs]
    bf_eps = 0.02 * max(max(bf_vals) - min(bf_vals), 1e-9)
    irr_eps = 0.02 * max(max(irr_vals) - min(irr_vals), 1e-9)
    for (v1, m1, mi1), (v2, m2, mi2) in zip(pairs, pairs[1:]):
        db, di = m2 - m1, mi2 - mi1
        if abs(db) <= bf_eps or abs(di) <= irr_eps:
            continue                     # either side flat within noise
        if (db > 0) != (di > 0):
            return "broken", {"reason": "non-monotone", "region": v2}

    worst_ratio = None
    worst_cents = None
    worst_db = None
    region = None
    for v, m, mi in pairs:
        ok = True
        if quantity == "pitch":
            if m <= 0 or mi <= 0:
                ok = False
            else:
                cents = abs(1200 * math.log2(mi / m))
                worst_cents = cents if worst_cents is None else max(worst_cents, cents)
                ok = cents <= band["cents"]
        elif quantity == "time":
            if m <= 0 or mi <= 0:
                ok = False
            else:
                r = mi / m
                worst_ratio = r if worst_ratio is None else min(worst_ratio, r)
                ok = band["ratio_lo"] <= r <= band["ratio_hi"]
        elif quantity == "level":
            d = abs(mi - m)
            worst_db = d if worst_db is None else max(worst_db, d)
            ok = d <= band["db"]
        elif quantity == "mod_pitch":
            if m == 0:
                ok = abs(mi) <= 1e-9
            else:
                rel = abs(mi - m) / max(abs(m), 1e-9)
                worst_ratio = (min(worst_ratio, mi / m) if worst_ratio is not None
                               and m != 0 and mi != 0 else
                               (mi / m if m != 0 and mi != 0 else worst_ratio))
                ok = rel <= band["rel"]
        elif quantity == "mod_cutoff":
            d = abs(mi - m)
            worst_db = d if worst_db is None else max(worst_db, d)
            ok = d <= band["db"]
        elif quantity == "rate":
            if m <= 0 or mi <= 0:
                ok = False
            else:
                rel = abs(1 - mi / m)
                worst_ratio = (mi / m if worst_ratio is None
                               else min(worst_ratio, mi / m))
                ok = rel <= band["rel"]
        if not ok and region is None:
            region = v
    verdict = "confirmed" if region is None else "curve"
    details = {"region": region, "n_points": len(pairs)}
    if worst_ratio is not None:
        details["worst_ratio"] = worst_ratio
    if worst_cents is not None:
        details["worst_cents"] = worst_cents
    if worst_db is not None:
        details["worst_db"] = worst_db
    return verdict, details


# ---- hygiene / gates (Task 3) ---------------------------------------------

# channels are 0-based: Blofeld MIDI ch 5 -> 4, Iridium Part 1 MIDI ch 6 -> 5
BLOFELD_CH, IRIDIUM_CH = 4, 5


def hygiene_ccs(skip_ir_cc7: bool = False) -> list[tuple[int, int, int]]:
    """CC hygiene before every take: (channel, CC, value) for both devices.

    CC123=0 (all notes off) + CC7=127 (volume; CC7=0 is silent!) on the
    Blofeld channel and the Iridium channel. skip_ir_cc7 is the sanctioned
    exception for rows whose condition IS the volume (L2, and only if the
    session-0 probe shows CC7 writes the same parameter as MainVolume).
    """
    ccs = [(BLOFELD_CH, 123, 0), (BLOFELD_CH, 7, 127),
           (IRIDIUM_CH, 123, 0)]
    if not skip_ir_cc7:
        ccs.append((IRIDIUM_CH, 7, 127))
    return ccs


def needs_quiet(level_db: float, floor_db: float, margin_db: float = 6.0) -> bool:
    """A measured IR level this close to (or below) the USB ground-loop floor
    needs a quiet run (USB unplugged) or an honest 'below floor, n/a' mark -
    never a false 'Iridium inert' verdict."""
    return level_db < floor_db + margin_db


def sanity_ok(f0_measured: float, f0_expected: float, tol: float = 0.03) -> bool:
    """Fundamental sanity check per take: a wrong patch in a buffer shows up
    here immediately (CALIBRATE.md section 1.4)."""
    if f0_expected <= 0:
        return False
    return abs(f0_measured / f0_expected - 1.0) <= tol


# ---- Session 1 setups: F rows (pitch & filters) ---------------------------
#
# Isolation per CALIBRATE.md section 1.1 (pattern: calib_lfo_pitch.base_sdata):
# init A066, single sine, FX bypassed, all of the init sound's own modulation
# paths off, neutral LFO fade. Only the parameter under test varies.

def _sr() -> int:
    from bloridium import audio
    return audio.SAMPLERATE


def _f_isolation(extra: dict) -> bytes:
    from profile_init_sweep import load_init
    from profile_todo_measure import with_overrides
    b = {8: 4, 24: 0, 40: 0, 61: 127, 62: 0, 63: 0, 64: 0, 65: 0,
         77: 1, 78: 127, 80: 0, 87: 64, 89: 0, 97: 0,
         128: 0, 129: 0, 144: 0, 145: 0,
         6: 0, 10: 0, 50: 0, 51: 64, 109: 0, 123: 0,
         160: 0, 161: 40, 163: 0, 164: 0, 165: 0, 166: 0, 167: 64}
    for m in range(16):
        b[261 + 3 * m] = 0            # matrix source off
        b[262 + 3 * m] = 0            # destination inert (Pitch)
        b[263 + 3 * m] = 64            # amount neutral
    b.update(extra)
    return with_overrides(load_init()["sdata"], b)


def _est_hz(bf_x, irr_x) -> dict:
    """Dominant spectral peak in Hz (cutoff rows F3/F4 - self-osc / peak;
    also F1: absolute pitch so the pitch band's cent ratio is meaningful)."""
    sr = _sr()
    return {"bf": _fft_peak_hz(bf_x, sr), "irr": _fft_peak_hz(irr_x, sr)}


def _est_pitch_hz(bf_x, irr_x) -> dict:
    """Heterodyne mean pitch in Hz (F2 detune: absolute pitch, not the cent
    offset - the pitch band compares pitch RATIOS and offsets break that)."""
    from calib_lfo_pitch import inst_pitch_semi

    def hz(x):
        s = inst_pitch_semi(np.asarray(x, dtype=np.float64), f0=NOTE_HZ, win_ms=60.0)
        return NOTE_HZ * 2 ** (float(np.nanmean(s)) / 12.0)

    return {"bf": hz(bf_x), "irr": hz(irr_x)}


def _est_reso_db(bf_x, irr_x) -> dict:
    """Resonant emphasis: level of the cutoff band vs a band above it (F5).
    Saw at C4 (f0 261.63): cutoff 440 Hz lifts the 2nd partial (523 Hz) over
    the 4th (1047 Hz) - bands sit ON the harmonics, never between them."""
    import _measure as M
    sr = _sr()
    def peak_ref(x):
        return M.band_level_db(x, 480.0, 560.0, sr) - M.band_level_db(x, 1000.0, 1200.0, sr)
    return {"bf": peak_ref(np.asarray(bf_x, dtype=np.float64)),
            "irr": peak_ref(np.asarray(irr_x, dtype=np.float64))}


def _est_centroid(bf_x, irr_x) -> dict:
    """Spectral centroid in Hz (F6 keytrack, one capture per note)."""
    def ct(x):
        x = np.asarray(x, dtype=np.float64)
        X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        f = np.fft.rfftfreq(len(x), 1 / _sr())
        return float((f * X).sum() / max(X.sum(), 1e-12))
    return {"bf": ct(bf_x), "irr": ct(irr_x)}


def _est_width(bf_x, irr_x) -> dict:
    """Spectral width around f0 (F7/F8 unison; >=3 s takes)."""
    from profile_todo_measure import spectral_width
    return {"bf": float(spectral_width(bf_x)),
            "irr": float(spectral_width(irr_x))}


# ---- Session 2 setups: T rows (times) --------------------------------------
#
# Estimator method note: the fresh T1/T2 sweeps must stay comparable with the
# shipped ENVELOPE_TIME_ANCHORS, so they reuse the calib_envelope3 threshold
# method (attack = pk-20 dB -> peak, decay = peak -> pk-20 dB; 10 ms frames) -
# NOT 10-90 %. Release is measured from the KNOWN note-off instant.

REL_NOTEON_S = 0.35       # note-on offset inside a release capture
REL_HOLD_S = 0.8           # hold before note-off
REL_NOTEOFF_S = REL_NOTEON_S + REL_HOLD_S
GLIDE_T1_S = 0.95          # C5 onset inside a glide capture (C3 starts at 0.35 s)


def _stage_time(x, stage: str, drop: float = 20.0):
    """calib_envelope3.stage_time pattern (10 ms RMS frames)."""
    sr = _sr()
    n = max(1, int(0.01 * sr))
    m = len(x) // n
    if m < 4:
        return float("nan")
    env = 20 * np.log10(np.sqrt(np.mean(
        np.asarray(x, dtype=np.float64)[:m * n].reshape(m, n) ** 2, axis=1)) + 1e-12)
    pk_i = int(np.argmax(env))
    pk = float(env[pk_i])
    if pk < -70:
        return float("nan")
    if stage == "attack":
        hit = np.where(env[:pk_i + 1] > pk - drop)[0]
        return 0.0 if not len(hit) else (pk_i - int(hit[0])) * 0.01
    if stage == "decay":
        after = np.where(env[pk_i:] < pk - drop)[0]
        return float(after[0] * 0.01) if len(after) else float("nan")
    a = min(pk_i + 40, len(env) - 1)
    sus = float(np.median(env[a:min(a + 60, len(env))]))
    d = np.where(env[a:] < sus - 2)[0]
    if not len(d):
        return float("nan")
    r0 = a + int(d[0])
    below = np.where(env[r0:] < sus - drop)[0]
    return float(below[0] * 0.01) if len(below) else float("nan")


def _capture_release(bl, port, cfg):
    """Capture with the note-off INSIDE the window (threaded scheduler,
    profile_todo_measure.record_release pattern). The note-off instant is a
    known constant (REL_NOTEOFF_S) - no detection."""
    import threading
    import time
    from bloridium import audio
    note = int(cfg.get("note", 60))
    vel = int(cfg.get("vel", 100))
    dur = float(cfg.get("dur", 4.0))

    def sched():
        time.sleep(REL_NOTEON_S - 0.05)
        bl.note_on(note=note, velocity=vel)
        port.note_on(note=note, velocity=vel)
        time.sleep(REL_HOLD_S)
        bl.note_off(note=note)
        port.note_off(note=note)

    th = threading.Thread(target=sched, daemon=True)
    th.start()
    try:
        d = audio.record(duration=dur, channels=None)
    finally:
        th.join()
    return {note: d}


def _capture_glide(bl, port, cfg):
    """Two-note glide capture: C3 at 0.35 s, C5 at GLIDE_T1_S (legato/mono)."""
    import threading
    import time
    from bloridium import audio
    vel = int(cfg.get("vel", 100))
    dur = float(cfg.get("dur", 3.0))

    def sched():
        time.sleep(REL_NOTEON_S - 0.05)
        bl.note_on(note=48, velocity=vel)
        port.note_on(note=48, velocity=vel)
        time.sleep(GLIDE_T1_S - REL_NOTEON_S)
        bl.note_on(note=72, velocity=vel)
        port.note_on(note=72, velocity=vel)
        time.sleep(max(0.1, dur - GLIDE_T1_S - 0.15))
        bl.note_off(note=48)
        bl.note_off(note=72)
        port.note_off(note=48)
        port.note_off(note=72)

    th = threading.Thread(target=sched, daemon=True)
    th.start()
    try:
        d = audio.record(duration=dur, channels=None)
    finally:
        th.join()
    return {48: d}


def _est_glide(bf_x, irr_x) -> dict:
    """10-90 % glide time of the C3->C5 pitch transition (yin tracking)."""
    from profile_glide_sweep import FRAME, HOP, SR as GSR, yin_track

    def glide_time(x):
        f0, clar = yin_track(np.asarray(x, dtype=np.float64))
        t = (np.arange(len(f0)) * HOP + FRAME / 2) / GSR
        cents = 1200 * np.log2(np.maximum(f0, 1e-9) / 130.81)
        m = (t >= GLIDE_T1_S) & (clar > 0.5) & np.isfinite(cents)
        if int(m.sum()) < 4:
            return float("nan")
        c, tt = cents[m], t[m]
        c0 = float(np.median(c[:3]))
        c1 = float(np.median(c[-3:]))
        span = c1 - c0
        if abs(span) < 100:                    # no audible glide
            return 0.0
        lo, hi = c0 + 0.1 * span, c0 + 0.9 * span
        t_lo = tt[int(np.argmax(c >= lo))]
        t_hi = tt[int(np.argmax(c >= hi))]
        return float(t_hi - t_lo)

    return {"bf": glide_time(bf_x), "irr": glide_time(irr_x)}


def _est_fade(bf_x, irr_x) -> dict:
    """Fade half-time via modulation depth over time: per-window RMS envelope
    modulation (max-min of the 10 ms RMS envelope inside a 0.6 s window)."""
    def halftime(x):
        x = np.asarray(x, dtype=np.float64)
        sr = _sr()
        fr = int(0.01 * sr)
        n = len(x) // fr
        env = np.sqrt(np.mean(x[:n * fr].reshape(n, fr) ** 2, axis=1))
        win_f = 60                                        # 0.6 s in frames
        hop_f = 10
        depths, times = [], []
        for i in range(0, n - win_f, hop_f):
            seg = env[i:i + win_f]
            depths.append(float(np.max(seg) - np.min(seg)))
            times.append((i + win_f / 2) * 0.01)
        depths = np.asarray(depths)
        if len(depths) < 5:
            return float("nan")
        final = float(np.median(depths[-10:]))
        if final <= 0:
            return float("nan")
        crossed = np.where(depths >= 0.5 * final)[0]
        return float(times[int(crossed[0])]) if len(crossed) else float("nan")

    return {"bf": halftime(bf_x), "irr": halftime(irr_x)}


def _centroid_traj(x) -> np.ndarray:
    """Spectral centroid per 10 ms frame (Hz) - filter-env trajectory."""
    x = np.asarray(x, dtype=np.float64)
    sr = _sr()
    fr = int(0.01 * sr)
    n = len(x) // fr
    traj = np.empty(n)
    w = np.hanning(fr)
    f = np.fft.rfftfreq(fr, 1 / sr)
    for i in range(n):
        X = np.abs(np.fft.rfft(x[i * fr:(i + 1) * fr] * w))
        traj[i] = (f * X).sum() / max(X.sum(), 1e-12)
    return traj


def _est_filter_env(bf_x, irr_x) -> dict:
    """Filter-env stage times from the centroid trajectory (one capture):
    attack 10-90 %, decay = peak -> sustain plateau (90 %), release = note-off
    -> final plateau (90 %). Primary measure = attack (bf/irr), extras
    bf_dec/bf_rel/... for the journal."""
    def stages(x):
        traj = 20 * np.log10(_centroid_traj(x) + 1e-3)      # log-Hz trajectory
        i_off = _plateau_noteoff_idx(traj, REL_NOTEOFF_S)
        t_off = i_off
        if len(traj) <= t_off + 30:
            return float("nan"), float("nan"), float("nan")

        def cross(i0, i1, target):
            if i1 <= i0:
                return float("nan")                 # peak after note-off: no stage
            seg = traj[i0:i1]
            idx = np.where((seg - target) * (seg[0] - target) <= 0)[0]
            return (int(idx[0]) + i0) * 0.01 if len(idx) else float("nan")

        start = float(np.median(traj[:30]))
        pk = int(np.argmax(traj))
        pkv = float(traj[pk])
        sus = float(np.median(traj[max(0, t_off - 30):t_off]))
        final = float(np.median(traj[-30:]))
        atk = cross(0, pk, start + 0.1 * (pkv - start))      # 10 % rise
        atk_end = cross(0, pk, start + 0.9 * (pkv - start))
        atk = max(0.0, (atk_end - atk)) if np.isfinite(atk_end) and np.isfinite(atk) else float("nan")
        dec = cross(pk, t_off, sus + 0.1 * (pkv - sus))     # 90 % of the way down
        dec = (dec - pk * 0.01) if np.isfinite(dec) else float("nan")
        rel = cross(t_off, len(traj), sus + 0.1 * (final - sus)) if final < sus else float("nan")
        return atk, max(0.0, dec) if np.isfinite(dec) else float("nan"), rel

    ab, db, rb = stages(bf_x)
    ai, di, ri = stages(irr_x)
    return {"bf": ab, "irr": ai, "bf_dec": db, "irr_dec": di,
            "bf_rel": rb, "irr_rel": ri}


def _register_session2() -> None:
    from bloridium import qpat_map as qm

    SETUPS["T1"] = RowSetup(
        # sustain raw 10 (~-22 dB plateau): the -20 dB decay crossing is
        # measurable AND the note stays audible through the capture window
        # (sustain 0 died before recording started - session-2 evidence)
        bf_sdata=lambda v: _f_isolation({211: int(v), 213: 32, 214: 10, 217: 32}),
        irr_apply=lambda v: {"AmpEnvAttack": float(v)},
        verify=lambda v: [("AmpEnvAttack", float(v))],
        convert=qm.norm,
        estimator=lambda b, i: {"bf": _stage_time(b, "attack"),
                                "irr": _stage_time(i, "attack")},
        capture_cfg={"dur": 3.5, "pre": 0.05},
        keep_raw=True)

    SETUPS["T2"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({211: 0, 213: int(v), 214: 10, 217: 32}),
        irr_apply=lambda v: {"AmpEnvDecay": float(v)},
        verify=lambda v: [("AmpEnvDecay", float(v))],
        convert=qm.norm,
        estimator=lambda b, i: {"bf": _stage_time(b, "decay"),
                                "irr": _stage_time(i, "decay")},
        capture_cfg={"dur": 4.0, "pre": 0.05},
        keep_raw=True)

    SETUPS["T3"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({211: 0, 213: 48, 214: 127, 217: int(v)}),
        irr_apply=lambda v: {"AmpEnvRelease": float(v)},
        verify=lambda v: [("AmpEnvRelease", float(v))],
        convert=qm.norm,
        estimator=lambda b, i: {"bf": _release_s(b), "irr": _release_s(i)},
        capture_cfg={"dur": 4.5},
        capture_fn=_capture_release)

    SETUPS["T4"] = RowSetup(
        # amp env holds (sustain 127, slow release) so the FILTER env trajectory
        # stays audible; F1 env amount +36 gives a strong cutoff swing
        bf_sdata=lambda v: _f_isolation({199: int(v), 201: int(v), 205: int(v),
                                         202: 32, 78: 96, 87: 100,
                                         211: 0, 213: 64, 214: 127, 217: 127}),
        # the filter env is a sub-quantity: verify attack only (primary)
        irr_apply=lambda v: {"Filter1EnvAttack": float(v), "Filter1EnvDecay": float(v),
                             "Filter1EnvRelease": float(v)},
        verify=lambda v: [("Filter1EnvAttack", float(v)), ("Filter1EnvDecay", float(v)),
                          ("Filter1EnvRelease", float(v))],
        convert=qm.norm,
        estimator=_est_filter_env,
        capture_cfg={"dur": 5.0},
        capture_fn=_capture_release,
        keep_raw=True)

    SETUPS["T5"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({8: 2, 58: 1, 53: 1, 56: 0, 57: int(v)}),
        irr_apply=lambda v: {"GlideRate": float(v)},
        verify=lambda v: [("GlideRate", float(v))],
        convert=qm.glide_rate_norm,
        estimator=_est_glide,
        capture_cfg={"dur": 3.0, "f0_expected": 0},
        capture_fn=_capture_glide)

    SETUPS["T6"] = RowSetup(
        # LFO1 -> Pitch visible (amount 80, neutral fade - the 0.6.6 lesson)
        bf_sdata=lambda v: _f_isolation({161: int(v), 50: 1, 51: 80, 167: 64}),
        irr_apply=lambda v: {"Lfo1Speed": float(v), "Lfo1Decay": 1.0},
        verify=lambda v: [("Lfo1Speed", float(v)), ("Lfo1Decay", 1.0)],
        convert=qm.norm,
        estimator=lambda b, i: {"bf": _lfo_rate(b), "irr": _lfo_rate(i)},
        capture_cfg={"dur": 5.0})

    SETUPS["T7"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({161: 40, 167: int(v), 50: 1, 51: 80}),
        # shipped 0.6.6+: LfoNDecay=1.0 always; fade-in -> Attack=(raw-64)/63,
        # fade-out unmapped (convert -> 0) - the finding is measured honestly
        irr_apply=lambda v: {"Lfo1Attack": float(v), "Lfo1Decay": 1.0},
        verify=lambda v: [("Lfo1Attack", float(v)), ("Lfo1Decay", 1.0)],
        convert=lambda raw: max(0.0, (int(raw) - 64) / 63.0),
        estimator=_est_fade,
        capture_cfg={"dur": 6.0},
        keep_raw=True)

    SETUPS["T8"] = RowSetup(
        # SDATA 164 = "LFO 1 Clocked" (TEMPO sync). The 2026-11-30 run wrote 163
        # ("LFO 1 Sync" = shared-LFO switch) - the Blofeld never ran clocked and
        # the T8 data is invalid (fix 2026-12-02, qpat_map 0.7.4 byte split).
        bf_sdata=lambda v: _f_isolation({161: int(v), 164: 1, 50: 1, 51: 80, 167: 64}),
        irr_apply=lambda v: {"Lfo1Sync": 1.0, "Lfo1SyncRatio": float(v), "Lfo1Decay": 1.0},
        verify=lambda v: [("Lfo1Sync", 1.0), ("Lfo1SyncRatio", float(v)),
                         ("Lfo1Decay", 1.0)],
        convert=lambda raw: float(qm.iridium_sync_ratio_index(
            qm.blofeld_lfo_clock_beats(int(raw)))),
        estimator=lambda b, i: {"bf": _lfo_rate(b), "irr": _lfo_rate(i)},
        capture_cfg={"dur": 7.0},
        keep_raw=True)

    SETUPS["T9"] = RowSetup(
        # BF: Effect 2 = Delay (Blofeld enum 6), mix ~100, free time p4 (sdata 149)
        bf_sdata=lambda v: _f_isolation({144: 6, 145: 100, 149: int(v)}),
        # IR: the converter writes NO delay time (the gap) - only type/mix/feed
        irr_apply=lambda v: {"FX1Type": 0.0, "FX2Type": 5.0, "DelayDryWet": 0.8},
        verify=lambda v: [("FX2Type", 5.0), ("DelayDryWet", 0.8)],
        convert=None,                       # no shipped mapping - the finding
        estimator=_est_echo,
        capture_cfg={"dur": 3.5, "f0_expected": 0},
        fx="none", keep_raw=True)

    # --- seeds (curated research-doc values, spec reuse map) ---
    SEEDS.setdefault("T5", [])
    glide_seed = [(50.0, 0.155), (64.0, 0.592), (70.0, 1.013), (85.0, 2.117)]
    for raw, t in glide_seed:
        SEEDS["T5"].append({"row": "T5", "axis": "bf", "value": raw, "take": 1,
                           "measures": {"bf": t, "irr": t},
                           "provenance": "doc:GLIDE-2026-11-21 (equal-time anchors)"})
    SEEDS.setdefault("T6", [])
    a7 = [(20, 0.45, 0.11), (30, 1.11, 0.35), (40, 2.63, 1.09), (50, 5.48, 2.56),
          (60, 10.43, 5.66), (70, 17.06, 10.32), (80, 30.65, 16.32)]
    for raw, bf_hz, irr_hz in a7:
        SEEDS["T6"].append({"row": "T6", "axis": "bf", "value": float(raw), "take": 1,
                            "measures": {"bf": bf_hz, "irr": irr_hz},
                            "provenance": "doc:LFO-2026-11-21-A7"})
    # T1-T4, T7 (tainted), T8, T9: fresh, no seeds


def _plateau_noteoff_idx(env: np.ndarray, t_off_expected_s: float,
                         search_s: float = 0.4) -> int:
    """Note-off frame: the last frame near the EXPECTED instant that still
    sits at the plateau level. Audio-record has 0.1-0.3 s start latency, so
    the thread-scheduled instant is only an anchor (session-2 evidence:
    every T3 release measured nan with the fixed 1.15 s assumption)."""
    fr = 0.01
    i0 = max(0, int((t_off_expected_s - search_s) / fr))
    i1 = min(len(env), int((t_off_expected_s + search_s) / fr) + 1)
    if i1 - i0 < 3:
        return int(t_off_expected_s / fr)
    seg = env[i0:i1]
    plateau = float(np.max(seg))
    at_level = np.where(seg >= plateau - 3.0)[0]
    return i0 + int(at_level[-1]) if len(at_level) else int(t_off_expected_s / fr)


def _release_s(x) -> float:
    import _measure as M
    x = np.asarray(x, dtype=np.float64)
    sr = M.SR
    fr = int(0.01 * sr)
    n = len(x) // fr
    env = 20 * np.log10(np.sqrt(np.mean(
        x[:n * fr].reshape(n, fr) ** 2, axis=1)) + 1e-12)
    i_off = _plateau_noteoff_idx(env, REL_NOTEOFF_S)
    ref = float(env[i_off])
    t_off = (i_off + 0.5) * 0.01
    from_db, to_db = -20.0, -60.0

    def cross(thr):
        target = ref + thr
        for i in range(i_off, n - 1):
            if env[i + 1] < env[i] and (env[i] - target) * (env[i + 1] - target) <= 0:
                if env[i] == env[i + 1]:
                    return (i + 1) * 0.01
                frac = (env[i] - target) / (env[i] - env[i + 1])
                return i * 0.01 + frac * 0.01
        return None

    t_from, t_to = cross(from_db), cross(to_db)
    if t_from is None or t_to is None:
        return float("nan")
    return float(t_to - t_from)


def _lfo_rate(x) -> float:
    import _measure as M
    return M.am_rate_hz(np.asarray(x, dtype=np.float64), sr=M.SR)


def _est_echo(bf_x, irr_x) -> dict:
    import _measure as M

    def sp(x):
        s = M.echo_spacing_s(np.asarray(x, dtype=np.float64), sr=M.SR)
        return s if s is not None else float("nan")

    return {"bf": sp(bf_x), "irr": sp(irr_x)}

# ---- Session 3 setups: L rows (levels & velocity) ---------------------------

VELO_SWEEP = (20, 40, 60, 80, 100, 127)


def _capture_vel_sweep(bl, port, cfg):
    """One short capture per velocity; keys are the VELOCITIES (not notes).
    Rows using this set f0_expected=0 (the suffix would be misread as a note
    by the sanity gate) and rely on the RMS fallback."""
    import time
    from bloridium import audio
    note = int(cfg.get("note", 60))
    captures = {}
    for vel in VELO_SWEEP:
        _apply_hygiene(bl, port, skip_ir_cc7=False)
        bl.note_on(note=note, velocity=int(vel))
        port.note_on(note=note, velocity=int(vel))
        time.sleep(0.15)
        d = audio.record(duration=float(cfg.get("dur", 0.9)), channels=None)
        bl.note_off(note=note)
        port.note_off(note=note)
        time.sleep(0.15)
        captures[int(vel)] = d
    return captures


def _est_rms_db(bf_x, irr_x) -> dict:
    return {"bf": _rms_db(bf_x), "irr": _rms_db(irr_x)}


def _est_thd(bf_x, irr_x) -> dict:
    import _measure as M

    def thd(x):
        v = M.thd_db(np.asarray(x, dtype=np.float64), NOTE_HZ, sr=M.SR)
        return float(v) if v == v else float("nan")     # nan passes through

    return {"bf": thd(bf_x), "irr": thd(irr_x)}


def _est_ringmod_db(bf_x, irr_x) -> dict:
    """Ringmod sum tone at f2+f1 (osc2 one octave up: 3*f0) - no other
    content sits there, so its level IS the ringmod amount."""
    import _measure as M
    sr = _sr()
    f = 3.0 * NOTE_HZ
    return {"bf": M.band_level_db(bf_x, f - 40.0, f + 40.0, sr),
            "irr": M.band_level_db(irr_x, f - 40.0, f + 40.0, sr)}


def _est_centroid1(bf_x, irr_x) -> dict:
    return {"bf": _est_centroid(bf_x, irr_x)["bf"],
            "irr": _est_centroid(bf_x, irr_x)["irr"]}


def _register_session3() -> None:
    from bloridium import qpat_map as qm

    # L1: osc 2 level swept against a fixed osc 1 reference (both sines).
    # SDATA layout is level/balance INTERLEAVED: 61 O1-Level, 62 O1-Balance,
    # 63 O2-Level, 64 O2-Balance (session-3 evidence: byte 62 = O1 balance
    # left the BF level constant).
    SETUPS["L1"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({24: 4, 61: 96, 63: int(v)}),
        irr_apply=lambda v: {"Osc2Vol": float(v)},
        verify=lambda v: [("Osc2Vol", float(v))],
        convert=qm.norm,
        estimator=_est_rms_db,
        capture_cfg={"dur": 2.0})

    SETUPS["L2"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({121: int(v)}),
        irr_apply=lambda v: {"MainVolume": float(v)},
        verify=lambda v: [("MainVolume", float(v))],
        convert=qm.norm,
        estimator=_est_rms_db,
        capture_cfg={"dur": 2.0})

    # L3: osc2 one octave up -> the ringmod sum tone at 3*f0 is unambiguous.
    # qpat key: RingModOsc1ToOsc2 (template-verified; 'RingmodOsc12' was a
    # MAPPING-MASTER shorthand, not a real pid name - find-pid failed on it)
    SETUPS["L3"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({17: 76, 24: 4, 71: int(v), 72: 64}),
        irr_apply=lambda v: {"RingModOsc1ToOsc2": float(v)},
        verify=lambda v: [("RingModOsc1ToOsc2", float(v))],
        convert=qm.norm,
        estimator=_est_ringmod_db,
        capture_cfg={"dur": 2.0})

    # L4: 12 dB LP + drive (the 24dB sat. LP route skips FX1 Drive by design)
    SETUPS["L4"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({77: 1, 81: int(v)}),
        irr_apply=lambda v: ({"FX1Type": 8.0, "DriveAmount": float(v),
                              "DriveDryWet": 1.0} if v > 0 else {"FX1Type": 0.0}),
        verify=lambda v: ([("FX1Type", 8.0), ("DriveAmount", float(v)),
                          ("DriveDryWet", 1.0)] if v > 0 else [("FX1Type", 0.0)]),
        convert=qm.norm,
        estimator=_est_thd,
        capture_cfg={"dur": 2.0})

    # L5/L6: velocity sweep per condition (suffixed measures; RMS sanity).
    # L5 mirrors the SHIPPED converter exactly: AmpVeloAmount = norm(raw) AND
    # a matrix slot Velocity->Volume with 0.5+0.5*norm (qpat_map lines 749-755,
    # 992-1001) - the survey measures the converter as shipped.
    def _l5_irr(v):
        # v IS the converted norm already (runner contract) - never re-norm
        d = {"AmpVeloAmount": float(v)}
        if v > 0:
            d.update({"MatrixSrc1": qm.MATRIX_SRC["Velocity"],
                      "MatrixDst1": qm.MATRIX_DST["Volume"],
                      "MatrixAmount1": 0.5 + 0.5 * float(v),
                      "MatrixOnOff1": 1.0})
        else:
            d.update({"MatrixOnOff1": 0.0})
        return d

    def _l5_verify(v):
        targets = [("AmpVeloAmount", float(v))]
        if v > 0:
            targets += [("MatrixAmount1", 0.5 + 0.5 * float(v)),
                        ("MatrixOnOff1", 1.0)]
        else:
            targets += [("MatrixOnOff1", 0.0)]
        return targets

    SETUPS["L5"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({122: int(v)}),
        irr_apply=_l5_irr,
        verify=_l5_verify,
        convert=qm.norm,
        estimator=_est_rms_db,
        capture_cfg={"dur": 0.9, "f0_expected": 0},
        capture_fn=_capture_vel_sweep)

    SETUPS["L6"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({8: 2, 78: 64, 88: int(v)}),
        irr_apply=lambda v: {"Filter1VeloAmount": float(v)},
        verify=lambda v: [("Filter1VeloAmount", float(v))],
        convert=qm.norm,
        estimator=_est_centroid1,
        capture_cfg={"dur": 0.9, "f0_expected": 0},
        capture_fn=_capture_vel_sweep)


def _register_session1() -> None:
    from bloridium import qpat_map as qm

    SETUPS["F1"] = RowSetup(
        bf_sdata=lambda raw: _f_isolation({2: int(raw)}),
        irr_apply=lambda cp: {"Osc1CoarsePitch": float(cp)},
        verify=lambda cp: [("Osc1CoarsePitch", float(cp))],
        convert=lambda raw: 24.0 + (int(raw) - 64),      # shipped: cp = 24 + semi
        estimator=_est_hz,
        # the sweep MOVES the oscillator: expected f0 shifts with the value
        capture_cfg={"f0_of": lambda v, note: 440.0 * 2 ** ((note - 69) / 12.0)
                     * 2 ** ((v - 64) / 12.0)})

    SETUPS["F2"] = RowSetup(
        bf_sdata=lambda raw: _f_isolation({3: int(raw)}),
        irr_apply=lambda v: {"Osc1FinePitch": float(v)},
        verify=lambda v: [("Osc1FinePitch", float(v))],
        convert=qm.fine_pitch_norm,
        estimator=_est_pitch_hz,
        # detune shifts f0 by the calibrated 1.6 cent per raw step
        capture_cfg={"f0_of": lambda v, note: 440.0 * 2 ** ((note - 69) / 12.0)
                     * 2 ** (1.6 * (v - 64) / 1200.0)})

    SETUPS["F3"] = RowSetup(
        # resonance at self-osc level: the filter rings at cutoff (calib 200-205)
        bf_sdata=lambda raw: _f_isolation({78: int(raw), 80: 120}),
        irr_apply=lambda v: {"Filter1Reso": 1.0, "Filter1CutOff": float(v)},
        verify=lambda v: [("Filter1CutOff", float(v)), ("Filter1Reso", 1.0)],
        convert=qm.blofeld_cutoff_norm,
        estimator=_est_hz,
        capture_cfg={"f0_expected": 0})      # peak = cutoff, not the note

    SETUPS["F4"] = RowSetup(
        # serial: BF F2 rings (self-osc); IR side = the SHIPPED serial mapping.
        # byte 97 = F2 TYPE (0 = off -> the serial chain is silent; 1 = LP active)
        bf_sdata=lambda raw: _f_isolation({117: 1, 97: 1, 98: int(raw), 100: 120,
                                           78: 127}),
        irr_apply=lambda v: {"Filter2State": 2.0, "FilterFormerRouting": 1.0,
                            "DigiFormerType": 7.0, "DigiFormerAmount": float(v),
                            "DigiFormerColor": 1.0},
        verify=lambda v: [("DigiFormerAmount", float(v))],
        convert=qm.blofeld_cutoff_norm,       # shipped serial cutoff mapping
        estimator=_est_hz,
        capture_cfg={"f0_expected": 0})

    SETUPS["F5"] = RowSetup(
        # saw (Blofeld SHAPES: 0 = OFF!, 2 = Saw) + cutoff 440: resonance lifts
        # the 2nd partial (523 Hz) vs the 4th (1047 Hz)
        bf_sdata=lambda raw: _f_isolation({8: 2, 78: 64, 80: int(raw)}),
        irr_apply=lambda v: {"Filter1Reso": float(v)},
        verify=lambda v: [("Filter1Reso", float(v))],
        convert=lambda raw: min(1.0, max(0, int(raw)) / qm.BLOFELD_RESO_SELF_OSC_RAW),
        estimator=_est_reso_db)

    SETUPS["F6"] = RowSetup(
        bf_sdata=lambda raw: _f_isolation({8: 2, 78: 64, 86: int(raw)}),
        irr_apply=lambda v: {"Filter1Keytrack": float(v)},
        verify=lambda v: [("Filter1Keytrack", float(v))],
        convert=qm.norm,
        estimator=_est_centroid,
        capture_cfg={"notes": [48, 60, 72], "f0_expected": 0})

    SETUPS["F7"] = RowSetup(
        bf_sdata=lambda raw: _f_isolation({58: 0x40, 59: int(raw)}),   # 5 voices
        # shipped 0.6.8 writes UnisonoDetune AND OscNWaveformSpread jointly
        irr_apply=lambda v: {"UnisonoDetune": float(v), "Osc1WaveformSpread": float(v)},
        verify=lambda v: [("UnisonoDetune", float(v)),
                         ("Osc1WaveformSpread", float(v))],
        convert=qm.norm,
        estimator=_est_width,
        capture_cfg={"dur": 3.5})

    SETUPS["F8"] = RowSetup(
        bf_sdata=lambda raw: _f_isolation({58: int(raw), 59: 127}),
        irr_apply=lambda v: {"UnisonoCount": float(v)},
        verify=lambda v: [("UnisonoCount", float(v))],
        convert=qm.unison_count,
        estimator=_est_width,
        capture_cfg={"dur": 3.5})

    # seeds (curated research-doc values, provenance-tagged; spec reuse map)
    # F2: PROFILING-INIT gives CENT OFFSETS; the row measures absolute pitch
    # (pitch band = cent RATIO), so the seed measures are expressed in Hz.
    SEEDS.setdefault("F2", [])
    _f2_hz = lambda cents: round(261.63 * 2 ** (cents / 1200.0), 2)
    SEEDS["F2"] += [
        {"row": "F2", "axis": "bf", "value": 0.0, "take": 1,
         "measures": {"bf": _f2_hz(-101), "irr": _f2_hz(-101)},
         "provenance": "doc:PROFILING-INIT-2026-11-21"},
        {"row": "F2", "axis": "bf", "value": 32.0, "take": 1,
         "measures": {"bf": _f2_hz(-50), "irr": _f2_hz(-51)},
         "provenance": "doc:PROFILING-INIT-2026-11-21"},
        {"row": "F2", "axis": "bf", "value": 64.0, "take": 1,
         "measures": {"bf": 261.63, "irr": 261.63},
         "provenance": "doc:PROFILING-INIT-2026-11-21"},
        {"row": "F2", "axis": "bf", "value": 127.0, "take": 1,
         "measures": {"bf": _f2_hz(100), "irr": _f2_hz(101)},
         "provenance": "doc:PROFILING-INIT-2026-11-21"},
    ]
    SEEDS.setdefault("F3", [])
    SEEDS["F3"].append(
        {"row": "F3", "axis": "bf", "value": 64.0, "take": 1,
         "measures": {"bf": 440.0, "irr": 440.0},
         "provenance": "doc:CALIBRATE-2026-11-14-calib-200-205"})
    # F5/F1/F8: no numeric seeds exist (threshold/readback/case claims only -
    # documented in the registry reuse tags; the fresh sweep is the data)


# ---- Session 4 setups: M rows (mod depths) & FX rows -----------------------
#
# Admission rulings (2026-11-28, spec reuse rules):
# - M2/M3 seeds import (A8/A9 2026-11-26): those campaigns used readback
#   verification + retry -> admitted. M2 raw 127 stays fresh (doc: trackers
#   saturate); M3 imports only <= 103 (the confirmed region).
# - M4 (A10), M5 (A1) do NOT import: both predate the 2026-11-26 QUIR-garbage
#   fix, no per-condition readback - the docs' own corrections flag the IR
#   data as confounded (A10 "may have been swallowed"; A1's IR modulation is
#   flat ~0.2 at EVERY amount incl. neutral = the swallowed-apply signature).
# - M8 (Test E) does not import: cos similarity is not a pan-position
#   quantity; measured fresh instead (3 values).
# - L8 imports the A3 mix table (the IR tail tracks the mix - not the
#   swallowed signature; FX types were apply_fx-verified).

def _est_static_semi(bf_x, irr_x) -> dict:
    """Static pitch shift in semitones via FFT peak (M1: Constant -> Osc1
    Pitch). Shifts reach +24 semi - far beyond the heterodyne band - so the
    FFT peak is the tracker (the MATRIX_PITCH_CAL methodology)."""
    def semi(x):
        hz = _fft_peak_hz(np.asarray(x, dtype=np.float64), _sr())
        return 12.0 * float(np.log2(max(hz, 10.0) / NOTE_HZ))
    return {"bf": semi(bf_x), "irr": semi(irr_x)}


def _est_vib_depth(bf_x, irr_x) -> dict:
    """LFO->Pitch vibrato depth in semitones (M2, calib_lfo_pitch pattern:
    heterodyne instant pitch, depth = robust p2p/2)."""
    from calib_lfo_pitch import depth_and_rate, inst_pitch_semi

    def d(x):
        depth, _ = depth_and_rate(inst_pitch_semi(np.asarray(x, dtype=np.float64)))
        return float(depth)
    return {"bf": d(bf_x), "irr": d(irr_x)}


def _est_cutoff_lock_db(bf_x, irr_x) -> dict:
    """LFO->cutoff lock-in depth in dB (M3, calib_lfo_cutoff pattern). The
    tiny reference vibrato (Mod 2, +6 raw steps) carries the exact LFO rate
    per side; the centroid lock-in at that rate is drift-orthogonal (the A9
    first round measured drift, not depth)."""
    from calib_lfo_cutoff import centroid_track, cent_lockin, lfo_rate_from_pitch

    def d(x):
        x = np.asarray(x, dtype=np.float64)
        rate = lfo_rate_from_pitch(x)
        return float(cent_lockin(centroid_track(x), rate))
    return {"bf": d(bf_x), "irr": d(irr_x)}


def _est_env_sustain(bf_x, irr_x) -> dict:
    """Sustained centroid + transient peak in Hz (M4). Sustained = mean
    centroid >= 1.5 s after onset (the A10 protocol); the peak shows the
    transient the Iridium DOES carry (A10 panel check)."""
    def both(x):
        traj = _centroid_traj(x)
        if len(traj) < 200:
            return float("nan"), float("nan")
        sust = float(np.mean(traj[150:]))              # >= 1.5 s
        peak = float(np.max(traj[:150]))               # the transient region
        return sust, peak
    (sb, pb), (si, pi) = both(bf_x), both(irr_x)
    return {"bf": sb, "irr": si, "bf_peak": pb, "irr_peak": pi}


def _est_timbre_mod(bf_x, irr_x) -> dict:
    """Timbre movement = frame-wise log-spectrum std (M5, the A1 metric:
    how much the PWM-driven spectrum moves per frame)."""
    from profile_todo_measure import modulation_depth
    return {"bf": float(modulation_depth(np.asarray(bf_x, dtype=np.float64))),
            "irr": float(modulation_depth(np.asarray(irr_x, dtype=np.float64)))}


def _est_pulse_ratio(bf_x, irr_x) -> dict:
    """2nd/3rd harmonic ratio in dB (M6 static PW): the duty cycle moves it -
    at 50 % duty (PW 127) the 2nd harmonic dips to nothing, at narrow pulses
    it approaches the 3rd. Gain-independent band ratio."""
    import _measure as M
    sr = _sr()

    def h(x):
        x = np.asarray(x, dtype=np.float64)
        h2 = M.band_level_db(x, 2 * NOTE_HZ - 15, 2 * NOTE_HZ + 15, sr)
        h3 = M.band_level_db(x, 3 * NOTE_HZ - 15, 3 * NOTE_HZ + 15, sr)
        return h2 - h3
    return {"bf": h(bf_x), "irr": h(irr_x)}


def _env_db_frames(x) -> np.ndarray:
    """10 ms RMS envelope frames in dB (M7/L7/L8/L9/L10)."""
    sr = _sr()
    fr = max(1, int(0.01 * sr))
    x = np.asarray(x, dtype=np.float64)
    n = len(x) // fr
    if n < 4:
        return np.array([])
    return 20 * np.log10(np.sqrt(np.mean(
        x[:n * fr].reshape(n, fr) ** 2, axis=1)) + 1e-12)


def _lockin_db(env_db: np.ndarray, rate: float) -> float:
    """Envelope modulation depth in dB p2p at `rate` (lock-in: drift and
    noise at other rates are orthogonal)."""
    if len(env_db) < 8 or rate <= 0:
        return float("nan")
    t = np.arange(len(env_db)) * 0.01
    y = env_db - env_db.mean()
    c = np.cos(2 * np.pi * rate * t)
    s = np.sin(2 * np.pi * rate * t)
    amp = 2 * abs(np.sum(y * (c - 1j * s))) / len(y)
    return float(2 * amp)


def _est_am_depth_db(bf_x, irr_x) -> dict:
    """Tremolo depth in dB (M7): the rate is found PER DEVICE (the T6 finding
    says the IR LFO runs 2-4x slower - each side locks to its own rate)."""
    import _measure as M

    def d(x):
        x = np.asarray(x, dtype=np.float64)
        rate = M.am_rate_hz(x, sr=M.SR)
        return _lockin_db(_env_db_frames(x), rate)
    return {"bf": d(bf_x), "irr": d(irr_x)}


def _est_pan_db(bfL, bfR, irrL, irrR) -> dict:
    """Static L/R balance in dB (M8, stereo estimator - a pan is invisible
    in the mono channel mean)."""
    def pan(L, R):
        rl = float(np.sqrt(np.mean(np.asarray(L, dtype=np.float64) ** 2)))
        rr = float(np.sqrt(np.mean(np.asarray(R, dtype=np.float64) ** 2)))
        return float(20 * np.log10(max(rl, 1e-9) / max(rr, 1e-9)))
    return {"bf": pan(bfL, bfR), "irr": pan(irrL, irrR)}


def _est_fx_rate(bf_x, irr_x) -> dict:
    """Chorus/flanger rate (Hz) via the AM envelope spectrum (L7/L9), with
    the AM depth at that rate riding along as an extra measure."""
    import _measure as M

    def m(x):
        x = np.asarray(x, dtype=np.float64)
        rate = M.am_rate_hz(x, sr=M.SR)
        return rate, _lockin_db(_env_db_frames(x), rate)
    rb, db_ = m(bf_x)
    ri, di = m(irr_x)
    return {"bf": rb, "irr": ri, "bf_depth": db_, "irr_depth": di}


def _est_reverb_tail(bf_x, irr_x) -> dict:
    """Reverb tail level (dB rel. the held tone, the A3 metric) + the tail
    decay slope (dB/s, the NEW L8 measure; ReverbTime is fixed mid in the
    program, so the slope comparison judges the decay mapping)."""
    def both(x):
        env = _env_db_frames(x)
        if len(env) < 250:
            return float("nan"), float("nan")
        i_off = _plateau_noteoff_idx(env, REL_NOTEOFF_S)
        held = float(np.median(env[max(0, i_off - 60):max(1, i_off - 5)]))
        tail_i = i_off + 100                          # 1.0 s after note-off
        tail = env[tail_i:]
        if len(tail) < 50:
            return float("nan"), float("nan")
        # floor guard (session-4 evidence): with the reverb OFF (gain 0) or a
        # dead capture, held AND tail both sit at the interface floor and the
        # difference reads ~0 dB ("no reverb" masquerading as a loud tail:
        # bf@0 take2 read -1.27, a dead take read -6.65). Below this level
        # there is no reverb to measure on this rig -> honest nan.
        if float(np.mean(tail)) < -85:
            return float("nan"), float("nan")
        lvl = float(np.mean(tail)) - held
        t = np.arange(len(tail)) * 0.01
        k = np.polyfit(t, tail, 1)[0] if len(tail) > 10 else float("nan")
        return lvl, float(k)
    (lb, sb), (li, si) = both(bf_x), both(irr_x)
    return {"bf": lb, "irr": li, "bf_slope": sb, "irr_slope": si}


def _est_echo_decay(bf_x, irr_x) -> dict:
    """Delay feedback: dB decay per echo repeat (L10).

    Session-4 smoke-test findings that shaped this estimator:
    - M.echo_spacing_s on a sustained tone returns the FUNDAMENTAL's period
      (14 x 3.82 ms = 53.5 ms at C4) - the signal-domain autocorrelation of
      a comb-filtered sustained tone peaks at the tone period, not the delay
      time. That is the true explanation for T9's 'constant 0.054 s' (the
      journal's wrong-slot suspicion was wrong).
    - The dB-domain delay tail IS a linear decay (repeat k = g^k), so after
      detrending a staircase tail shows NO periodicity in the envelope ac;
      edge-spike ac proved fragile against frame ripple and truncation
      spikes. Instead: grid-search the repeat period and pick the one whose
      per-window maxima have the most uniform successive deltas (lowest
      variance) - that spacing is the repeat time, the median delta is the
      feedback."""
    def d(x):
        env = _env_db_frames(x)
        if len(env) < 250:
            return float("nan")
        i_off = _plateau_noteoff_idx(env, REL_NOTEOFF_S)
        tail = env[i_off + 10:]                    # from 100 ms after note-off
        audible = np.where(tail > -90)[0]          # cut the silent stretch
        if len(audible) < 30:
            return float("nan")
        tail = tail[:int(audible[-1]) + 1]
        tail = np.convolve(tail, np.ones(5) / 5, "same")   # kill frame ripple
        # Step edges: a 50 ms difference spans the smoothed edge and locates
        # the repeat boundaries; event = local minimum below a small
        # threshold (the smoothed frame ripple stays ~+-0.1 dB). The per-
        # repeat decay is the drop between the plateau levels BEFORE each
        # edge - that works for staircases (held-note repeats, contiguous)
        # and for discrete bursts (where the edge itself drops to silence).
        dd = tail[5:] - tail[:-5]
        ev = [i for i in range(1, len(dd) - 1)
              if dd[i] < -0.2 and dd[i] <= dd[i - 1] and dd[i] < dd[i + 1]]
        if len(ev) < 3:
            return float("nan")
        spacings = [b - a for a, b in zip(ev, ev[1:])]
        if float(np.median(spacings)) < 5:        # ripple double-trigger guard
            return float("nan")
        levels = [float(np.max(tail[max(0, i - 7):i + 1])) for i in ev]
        dec = float(np.median([a - b for a, b in zip(levels, levels[1:])]))
        return dec if dec >= 0.2 else float("nan")
    return {"bf": d(bf_x), "irr": d(irr_x)}


def _register_session4() -> None:
    from bloridium import qpat_map as qm

    def _mrow(slot, src, dst, amount):
        return {f"MatrixSrc{slot}": qm.MATRIX_SRC[src],
                f"MatrixDst{slot}": qm.MATRIX_DST[dst],
                f"MatrixAmount{slot}": float(amount),
                f"MatrixOnOff{slot}": 1.0}

    def _verify_row(slot, src, dst, amount):
        return [(f"MatrixSrc{slot}", qm.MATRIX_SRC[src]),
                (f"MatrixDst{slot}", qm.MATRIX_DST[dst]),
                (f"MatrixAmount{slot}", float(amount)),
                (f"MatrixOnOff{slot}", 1.0)]

    # M1: Blofeld Mod1 = MAXIMUM -> O1 Pitch (the constant/pitch-mod scale).
    # The shipped mapping is amt_bipolar (divisor 254) - MATRIX_PITCH_CAL says
    # the IR curve is asymmetric (bottom flattens at -13.8 semi, top +24).
    SETUPS["M1"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({261: 30, 262: 1, 263: int(v)}),
        irr_apply=lambda v: _mrow(1, "Constant", "Osc1 Pitch", v),
        verify=lambda v: _verify_row(1, "Constant", "Osc1 Pitch", v),
        convert=qm.amt_bipolar,
        estimator=_est_static_semi,
        capture_cfg={"dur": 2.0, "f0_expected": 0},   # shifts leave the f0 gate
        keep_raw=True)

    # M2: Blofeld Mod1 = LFO 1 -> Pitch (the A8 matrix variant; A8 proved
    # direct == matrix). Converted row lands at slot 1 (before the init
    # Velocity->Volume row) - offline-verified.
    SETUPS["M2"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({261: 1, 262: 0, 263: int(v)}),
        irr_apply=lambda v: _mrow(1, "LFO 1", "Pitch", v),
        verify=lambda v: _verify_row(1, "LFO 1", "Pitch", v),
        convert=qm.amt_bipolar,
        estimator=_est_vib_depth,
        capture_cfg={"dur": 6.0, "pre": 0.25, "f0_expected": 0},  # deep vibrato smears f0
        keep_raw=True)

    # M3: Blofeld Mod1 = LFO 1 -> F1 Cutoff + the A9 reference vibrato row 2
    # (its pitch trajectory gives the exact LFO rate per side for the lock-in).
    SETUPS["M3"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({8: 2, 78: 64, 261: 1, 262: 20, 263: int(v),
                                         264: 1, 265: 0, 266: 74}),
        irr_apply=lambda v: _mrow(1, "LFO 1", "Filter1 Cutoff", v),
        verify=lambda v: _verify_row(1, "LFO 1", "Filter1 Cutoff", v),
        convert=qm.amt_bipolar,
        estimator=_est_cutoff_lock_db,
        capture_cfg={"dur": 8.0, "pre": 0.25},
        keep_raw=True)

    # M4: F1 env amount with sustain 127 (the A10-comparable main sweep; the
    # sustain-0.5 sub-condition is deferred - the runner has no sub-conditions).
    SETUPS["M4"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({8: 2, 78: 64, 87: int(v),
                                         199: 0, 201: 64, 202: 127, 205: 127}),
        irr_apply=lambda v: {"Filter1EnvAmount": float(v)},
        verify=lambda v: [("Filter1EnvAmount", float(v))],
        convert=qm.norm,
        estimator=_est_env_sustain,
        capture_cfg={"dur": 4.0, "pre": 0.05},
        keep_raw=True)

    # M5: Osc2 Pulse, PWM source LFO 1 (the A1 protocol incl. LFO speed 20).
    # The converted PWM row is hard-wired -> slot 21 (offline-verified); the
    # osc2 pulse context is carried by irr_apply so the irr axis is audible.
    SETUPS["M5"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({8: 0, 24: 1, 25: 64, 26: 1, 27: int(v),
                                         63: 127, 161: 20}),
        irr_apply=lambda v: {"Osc2Type": qm.OSC_TYPE["Waveform"],
                             "Osc2WaveformShape": qm.WF_SHAPE["Square"],
                             "Osc2Vol": 1.0,
                             "Osc2WaveformPW": qm.norm(64) * 0.5,
                             **_mrow(21, "LFO 1", "WF2 Warp", v)},
        verify=lambda v: _verify_row(21, "LFO 1", "WF2 Warp", v),
        convert=qm.amt_bipolar,
        estimator=_est_timbre_mod,
        capture_cfg={"dur": 3.0},
        keep_raw=True)

    # M6: static PW on a pulse osc (shipped: WaveformPW = norm(raw)*0.5 -
    # Blofeld raw 127 already means 50 % duty).
    SETUPS["M6"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({8: 1, 9: int(v), 61: 127}),
        irr_apply=lambda v: {"Osc1WaveformPW": float(v)},
        verify=lambda v: [("Osc1WaveformPW", float(v))],
        convert=lambda raw: qm.norm(raw) * 0.5,
        estimator=_est_pulse_ratio,
        capture_cfg={"dur": 2.0},
        keep_raw=True)

    # M7: Amp Mod LFO1 -> Volume (tremolo). The converted row lands at slot 2
    # (after the init Velocity->Volume row) - offline-verified.
    SETUPS["M7"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({123: 1, 124: int(v)}),
        irr_apply=lambda v: _mrow(2, "LFO 1", "Volume", v),
        verify=lambda v: _verify_row(2, "LFO 1", "Volume", v),
        convert=qm.amt_bipolar,
        estimator=_est_am_depth_db,
        capture_cfg={"dur": 5.0},
        keep_raw=True)

    # M8: Filter1 Pan, source MAXIMUM (static pan). Converted row -> slot 21
    # (offline-verified). Stereo row: the estimator gets the L/R pairs.
    SETUPS["M8"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({94: 30, 95: int(v)}),
        irr_apply=lambda v: _mrow(21, "Constant", "Filter1 Pan", v),
        verify=lambda v: _verify_row(21, "Constant", "Filter1 Pan", v),
        convert=qm.bipolar_amount_full,
        estimator=_est_pan_db,
        capture_cfg={"dur": 2.0},
        stereo=True,
        keep_raw=True)

    # FX rows carry their own FX state (fx='none': the runner must not
    # dry-override them; the converter writes the FX params from the program).
    SETUPS["L7"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({128: 1, 129: 64, 130: int(v), 131: 64}),
        irr_apply=lambda v: {"FX1Type": 3.0, "FX2Type": 0.0,
                             "ChorusSpeed": float(v),
                             "ChorusDryWet": qm.norm(64),
                             "ChorusDepth": qm.norm(64)},
        verify=lambda v: [("FX1Type", 3.0), ("ChorusSpeed", float(v))],
        convert=qm.norm,
        estimator=_est_fx_rate,
        capture_cfg={"dur": 6.0, "pre": 0.25, "f0_expected": 0},  # wobble vs f0 gate
        fx="none", keep_raw=True)

    SETUPS["L8"] = RowSetup(
        # 148 = the FX2 reverb TIME byte; A3 (the seed protocol, tor_ group in
        # profile_todo_measure.py) ran it at 100, not 64 - at 64 the tail decays
        # before _est_reverb_tail's +1.0 s window and every fresh take reads the
        # floor (session-4 first-run evidence: all fresh L8 tails at the -58 dB
        # dry level despite readback-verified applies).
        bf_sdata=lambda v: _f_isolation({144: 8, 145: int(v), 147: 64, 148: 100}),
        irr_apply=lambda v: {"FX1Type": 0.0, "FX2Type": 6.0,
                             "ReverbGain": float(v),
                             "ReverbTime": qm.norm(100),
                             "ReverbColor": qm.norm(64)},
        verify=lambda v: [("FX2Type", 6.0), ("ReverbGain", float(v)),
                         ("ReverbTime", qm.norm(100))],
        convert=qm.norm,
        estimator=_est_reverb_tail,
        capture_cfg={"dur": 5.5, "f0_expected": 0},  # wet tail biases the
        # f0 tracker (+61 cents at high mix, Blofeld reverb shimmer) - the
        # gate must not block FX rows (L7/L9 pattern)
        capture_fn=_capture_release,
        fx="none", keep_raw=True)

    SETUPS["L9"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({128: 2, 129: 64, 130: int(v), 131: 64}),
        irr_apply=lambda v: {"FX1Type": 4.0, "FX2Type": 0.0,
                             "FlangerSpeed": float(v),
                             "FlangerDryWet": qm.norm(64),
                             "FlangerDepth": qm.norm(64)},
        verify=lambda v: [("FX1Type", 4.0), ("FlangerSpeed", float(v))],
        convert=qm.norm,
        estimator=_est_fx_rate,
        capture_cfg={"dur": 6.0, "pre": 0.25, "f0_expected": 0},
        fx="none", keep_raw=True)

    SETUPS["L10"] = RowSetup(
        bf_sdata=lambda v: _f_isolation({144: 6, 145: 100, 149: 64, 150: int(v)}),
        irr_apply=lambda v: {"FX1Type": 0.0, "FX2Type": 5.0,
                             "DelayDryWet": qm.norm(100),
                             "DelayFeed": float(v)},
        verify=lambda v: [("FX2Type", 5.0), ("DelayFeed", float(v)),
                         ("DelayDryWet", qm.norm(100))],
        convert=qm.norm,
        estimator=_est_echo_decay,
        capture_cfg={"dur": 4.0},
        capture_fn=_capture_release,
        fx="none", keep_raw=True)

    # --- seeds (curated research-doc values, provenance-tagged) ---
    # M1: the doc is IR-side device-scale data -> irr-axis anchors; 1.0 stays
    # fresh so the plan's high-amount endpoint is measured, not imported.
    SEEDS.setdefault("M1", [])
    SEEDS["M1"] += [
        {"row": "M1", "axis": "irr", "value": float(amt), "take": 1,
         "measures": {"irr": float(semi)},
         "provenance": "doc:MATRIX_PITCH_CAL-2026-11-21 (IR device scale)"}
        for amt, semi in qm.MATRIX_PITCH_CAL if amt != 1.0
    ]
    # M2: A8 direct table (matrix identical, readback-verified); raw 127
    # excluded - the doc says both trackers saturate there.
    SEEDS.setdefault("M2", [])
    _a8 = [(64, 0.333, 0.333), (66, 0.341, 0.336), (70, 0.365, 0.370),
           (74, 0.400, 0.441), (80, 0.501, 0.555), (88, 2.961, 1.532),
           (96, 15.754, 3.936), (112, 43.020, 8.335)]
    SEEDS["M2"] += [
        {"row": "M2", "axis": "bf", "value": float(raw), "take": 1,
         "measures": {"bf": float(b), "irr": float(i)},
         "provenance": "doc:LFO-PITCH-CALIB-2026-11-26 (A8 direct; matrix identical)"}
        for raw, b, i in _a8
    ]
    # M3: A9 direct table <= 103 (the confirmed region; > 103 measured fresh
    # under the survey's verified applies).
    SEEDS.setdefault("M3", [])
    _a9 = [(64, 0.03, 0.49), (74, 0.06, 0.38), (80, 0.02, 0.04),
           (88, 0.07, 0.28), (96, 0.43, 0.29), (103, 1.48, 0.32)]
    SEEDS["M3"] += [
        {"row": "M3", "axis": "bf", "value": float(raw), "take": 1,
         "measures": {"bf": float(b), "irr": float(i)},
         "provenance": "doc:LFO-CUTOFF-CALIB-2026-11-26 (A9 direct, lock-in dB)"}
        for raw, b, i in _a9
    ]
    # L8: the A3 reverb mix table (tail dB rel. held tone).
    SEEDS.setdefault("L8", [])
    _a3 = [(0, -58.5, -58.9), (32, -27.9, -34.0), (64, -19.5, -23.4),
           (127, -14.9, -15.7)]
    SEEDS["L8"] += [
        {"row": "L8", "axis": "bf", "value": float(mix), "take": 1,
         "measures": {"bf": float(b), "irr": float(i)},
         "provenance": "doc:todo_measure_reverb-2026-11-21 (A3 tail level, mix table)"}
        for mix, b, i in _a3
    ]
    # M4/M5/M8: no seeds - see the admission rulings at the top of the section.


# ---- session runner (Task 4) ----------------------------------------------

NOTE_HZ = 261.63          # C4, note 60
SPOT_POINTS: dict[str, tuple[int, ...]] = {
    "F2": (32, 64, 96), "F3": (32, 64, 112),
    "T5": (40, 64, 85), "M1": (64, 90, 127),
}
IDENTITY_IRR_POINTS = (0.25, 0.5, 0.75)


@dataclass
class RowSetup:
    """Per-row measurement definition, filled by the session tasks."""

    bf_sdata: Callable[[int], bytes]              # raw -> SDATA (init A066 + overrides)
    irr_apply: Callable[[float], dict[str, float]]  # norm -> set-param dict (both axes)
    verify: Callable[[float], list[tuple[str, float]]]  # readback targets at one norm
    estimator: Callable[..., dict[str, float]]
    convert: Callable[[int], float] | None = None   # shipped converter raw -> norm
    capture_cfg: dict = None                        # note(s)/vel/dur/pre/f0_expected/f0_of
    fx: str = "dry"                                 # dry | fx1 | fx2 | none policy
    capture_fn: Callable | None = None              # custom capture (release/glide):
                                                    # (bl, note_port, cfg) -> {note: data}
    stereo: bool = False                            # estimator takes (bfL, bfR, irrL, irrR)
    keep_raw: bool = False                           # save the consumed audio as .npz
                                                    # (session-2 lesson: without saved
                                                    # raw audio, estimator debugging
                                                    # means re-measuring)

    def __post_init__(self):
        if self.capture_cfg is None:
            self.capture_cfg = {}


SETUPS: dict[str, RowSetup] = {}


def session_plan(n: int, include_stretch: bool = False) -> list[dict]:
    """Pure condition list for session n: row x axis x value x take.

    Spot rows (F2/F3/T5/M1) carry their 3 fresh conditions as the take-1
    bf conditions at SPOT_POINTS, marked spot=True - never separate keys, so
    seeding and resume stay unambiguous. The runner re-measures a spot
    condition whose only logged record is a seed.
    """
    plan: list[dict] = []
    for rid in SESSIONS[n]:
        row = ROWS[rid]
        if row.stretch and not include_stretch:
            continue
        spot_vals = SPOT_POINTS.get(rid, ())
        for v in row.bf_sweep:
            for t in range(1, row.takes + 1):
                c = {"row": rid, "axis": "bf", "value": float(v), "take": t}
                if row.spot and t == 1 and v in spot_vals:
                    c["spot"] = True
                plan.append(c)
        irr_vals = row.irr_sweep if row.irr_sweep is not None else IDENTITY_IRR_POINTS
        for v in irr_vals:
            for t in range(1, row.takes + 1):
                plan.append({"row": rid, "axis": "irr", "value": float(v), "take": t})
    return plan


def loggable(verified: bool, sane: bool) -> bool:
    """A condition enters the log only if its readback was verified AND the
    take passed the sanity gate - a dead row must never be logged (A11)."""
    return verified and sane


def _fft_peak_hz(x, sr) -> float:
    x = np.asarray(x, dtype=np.float64)
    if len(x) < 1024:
        return 0.0
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return float(f[int(np.argmax(X))])


def _rms_db(x) -> float:
    x = np.asarray(x, dtype=np.float64)
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12))


class NotePort:
    """Iridium-side notes/CC. Wraps the Iridium USB port by default and the
    Launchpad DIN port during quiet runs (same channel, Part 1 = MIDI ch 6)."""

    def __init__(self, port_name: str):
        import mido
        self.port_name = port_name
        self._out = mido.open_output(port_name)

    def cc(self, control: int, value: int, channel: int = IRIDIUM_CH) -> None:
        import mido
        self._out.send(mido.Message("control_change", control=control,
                                    value=value, channel=channel))

    def all_sounds_off(self, channel: int = IRIDIUM_CH) -> None:
        self.cc(123, 0, channel)

    # _measure.capture() calls this name:
    silence_part = all_sounds_off

    def note_on(self, note: int = 60, velocity: int = 100,
                channel: int = IRIDIUM_CH) -> None:
        import mido
        self._out.send(mido.Message("note_on", note=note, velocity=velocity,
                                    channel=channel))

    def note_off(self, note: int = 60, channel: int = IRIDIUM_CH) -> None:
        import mido
        self._out.send(mido.Message("note_off", note=note, velocity=0,
                                    channel=channel))

    def close(self) -> None:
        self._out.close()


def _skip_ir_cc7(row) -> bool:
    """L2's hygiene exception applies only if the probe confirmed that CC7
    writes the patch MainVolume (otherwise CC7 hygiene is safe everywhere)."""
    return row.cc7_exception and bool(_load_probe().get("cc7_writes_mainvolume", False))


def _apply_hygiene(bl, note_port: NotePort, skip_ir_cc7: bool) -> None:
    for ch, cc, val in hygiene_ccs(skip_ir_cc7=skip_ir_cc7):
        if ch == BLOFELD_CH:
            bl.control_change(cc, val, channel=ch)
        else:
            note_port.cc(cc, val, channel=ch)


# QUIR get-param replies are quantized to 3 decimals (measured: want 0.27429
# -> got 0.274, 2026-11-28 session 1) - verify tolerance must sit above the
# readback quantization (established scripts use 0.002; 0.005 for margin).
VERIFY_TOL = 5e-3


def _verify_irr(irr, targets: list[tuple[str, float]], retries: int = 3) -> bool:
    """Readback of the parameter under test, with retries (QUIR flakiness)."""
    import time
    for _ in range(retries):
        try:
            if all(abs(irr.get(name) - float(exp)) < VERIFY_TOL
                   for name, exp in targets):
                return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def _find_launchpad_port() -> str | None:
    import mido
    for name in mido.get_output_names():
        if "launchpad" in name.lower():
            return name
    return None


def _mono(d, key: str) -> np.ndarray:
    """Mean of the device's stereo channels from a full capture."""
    from bloridium import audio
    return np.mean(d[list(audio.CHANNELS[key]), :], axis=0)


def _load_probe() -> dict:
    p = LOG_DIR / "probe.json"
    if p.exists():
        import json as _json
        return _json.loads(p.read_text())
    return {}


def _flatten_overrides(ov: dict) -> dict[str, float]:
    """`overrides_for()` (qpat_map) returns {key: (value, label)} tuples;
    the QUIR set-param path needs plain floats."""
    out: dict[str, float] = {}
    for k, v in ov.items():
        out[k] = float(v[0]) if isinstance(v, (tuple, list)) else float(v)
    return out


def _init_sdata() -> bytes:
    """Init sound A066 SDATA (single sine, the CALIBRATE.md isolation base)."""
    from profile_init_sweep import load_init
    return load_init()["sdata"]


def probe_rig(single_mode: bool | None = None) -> dict:
    """Session-0 rig probe (hardware, user present, ~5 min).

    Decides the L2 hygiene rule empirically (does CC7 write the patch
    MainVolume?), measures the USB ground-loop noise floor on the Iridium
    inputs, checks both devices are alive and tuned on their INIT programs,
    and discovers the Launchpad DIN port for the quiet runs. Single mode is
    confirmed on the device (channel scans are unreliable - check_blofeld_mode);
    pass single_mode=True to pre-answer (stdin is unreliable after the audio
    framework loads). Writes recordings/param_survey/probe.json.
    """
    import time
    import mido  # noqa: F401  (environment sanity)
    from bloridium import audio, midi
    import _device_tool
    import _measure as M

    out: dict = {}
    bl = midi.connect("blofeld")
    irr = _device_tool.Iridium()
    port = NotePort(_device_tool.PORT)
    try:
        # 1. CC7 vs MainVolume collision probe (decides the L2 exception)
        mv0 = float(irr.get("MainVolume"))
        irr.set_many([("MainVolume", 0.3)])
        time.sleep(0.3)
        port.cc(7, 127)
        time.sleep(0.3)
        mv1 = float(irr.get("MainVolume"))
        out["cc7_writes_mainvolume"] = abs(mv1 - 0.3) > 1e-3
        irr.set_many([("MainVolume", mv0)])            # restore
        print(f"CC7/MainVolume: was {mv0:.4f}, set 0.3, CC7=127 -> {mv1:.4f} "
              f"=> collision: {out['cc7_writes_mainvolume']}", flush=True)

        # 2. noise floor on the Iridium inputs (USB ground loop)
        _apply_hygiene(bl, port, skip_ir_cc7=False)
        time.sleep(0.3)
        d = audio.record(duration=2.0, channels=None)
        out["noise_floor_db"] = round(_rms_db(_mono(d, "iridium")), 2)
        out["noise_floor_blofeld_db"] = round(_rms_db(_mono(d, "blofeld")), 2)
        print(f"noise floor: Iridium In 5/6 {out['noise_floor_db']} dBFS, "
              f"Blofeld In 3/4 {out['noise_floor_blofeld_db']} dBFS", flush=True)

        # 3. alive + tuned: one C4 on each device from the INIT programs
        M.load_sndd_actual(bl, _init_sdata())
        irr.cmd("init-patch", wait=1.2, timeout=1.5)
        time.sleep(1.0)
        bl.note_on(note=60, velocity=100)
        port.note_on(note=60, velocity=100)
        time.sleep(0.25)
        d2 = audio.record(duration=1.2, channels=None)
        bl.note_off(note=60)
        port.note_off(note=60)
        out["f0_blofeld_hz"] = round(_fft_peak_hz(_mono(d2, "blofeld"),
                                                 audio.SAMPLERATE), 2)
        out["f0_iridium_hz"] = round(_fft_peak_hz(_mono(d2, "iridium"),
                                                 audio.SAMPLERATE), 2)
        print(f"f0 (C4 = 261.63 Hz expected): Blofeld {out['f0_blofeld_hz']} Hz, "
              f"Iridium {out['f0_iridium_hz']} Hz", flush=True)

        # 4. Launchpad DIN port for the quiet runs (sessions 3/4)
        out["launchpad_port"] = _find_launchpad_port()
        if out["launchpad_port"] is None:
            print("Launchpad DIN port: NOT FOUND - connect it before the "
                  "quiet-run sessions", flush=True)
        else:
            print(f"Launchpad DIN port: {out['launchpad_port']}", flush=True)

        # 5. Single mode: must be checked on the device (repo finding)
        if single_mode is None:
            ans = input("Blofeld in Single mode (Shift+Sound/Multi on the device)? [Y/n] ")
            out["blofeld_single_mode"] = not ans.strip().lower().startswith("n")
        else:
            out["blofeld_single_mode"] = single_mode
    finally:
        port.close()
        irr.close()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / "probe.json").write_text(json.dumps(out, indent=2))
    return out


def _record_condition(c: dict, row, setup: RowSetup,
                       captures: dict[int, np.ndarray], sr,
                       quiet: bool = False) -> dict:
    """Estimate one condition from per-note captures (single note = key 60
    default; multi-note rows like F6 pass one capture per note).

    Stereo rows (setup.stereo, M8) hand the estimator the L/R pairs instead
    of the mono fold - a pan is invisible in the channel mean. keep_raw rows
    save the consumed arrays to recordings/param_survey/raw/ so estimator
    debugging never means re-measuring (the session-2 lesson).
    """
    from bloridium import audio

    measures: dict[str, float] = {}
    for note, d in sorted(captures.items()):
        suffix = "" if len(captures) == 1 else f"_{int(note)}"
        ch = audio.CHANNELS
        bf_x = _mono(d, "blofeld")
        irr_x = _mono(d, "iridium")
        if setup.stereo:
            bfL, bfR = d[ch["blofeld"][0], :], d[ch["blofeld"][1], :]
            irrL, irrR = d[ch["iridium"][0], :], d[ch["iridium"][1], :]
            m = setup.estimator(bfL, bfR, irrL, irrR)
            arrays = {"bfL": bfL, "bfR": bfR, "irrL": irrL, "irrR": irrR}
        else:
            m = setup.estimator(bf_x, irr_x)
            arrays = {"bf": bf_x, "irr": irr_x}
        for k, v in m.items():
            measures[f"{k}{suffix}"] = float(v)
        if setup.capture_cfg.get("f0_expected", -1) != 0:   # 0 disables f0 sanity
            measures[f"f0_bf{suffix}"] = _fft_peak_hz(bf_x, sr)
            measures[f"f0_irr{suffix}"] = _fft_peak_hz(irr_x, sr)
        measures[f"rms_db_bf{suffix}"] = _rms_db(bf_x)
        measures[f"irr_db{suffix}"] = _rms_db(irr_x)
        if setup.keep_raw:
            raw_dir = LOG_DIR / "raw"
            raw_dir.mkdir(parents=True, exist_ok=True)
            tag = (f"{c['row']}_{c['axis']}_{c['value']:g}_{c['take']}"
                   f"{('_' + str(int(note))) if suffix else ''}")
            np.savez(raw_dir / f"{tag}.npz",
                     **{k: np.asarray(a, dtype=np.float32)
                        for k, a in arrays.items()})
    rec = {"row": c["row"], "axis": c["axis"], "value": float(c["value"]),
           "take": int(c["take"]), "spot": bool(c.get("spot", False)),
           "quiet": quiet, "verified": True, "measures": measures}
    return rec


def _sane(g: dict, rec: dict, setup: RowSetup) -> bool:
    """Per-take sanity gate. The Blofeld fundamental must sit within tolerance
    of its EXPECTED pitch: the note for rows that do not shift pitch, or the
    setup-declared shift (cfg['f0_of'](value, note)) for pitch rows like F1/F2
    (their whole point is that the oscillator moves). For irr-axis groups the
    Blofeld program stays neutral -> note pitch. Rows that disable f0
    (cfg f0_expected=0, spectral-peak rows) fall back to an RMS liveliness
    check. A wrong patch in a buffer shows up here immediately."""
    measures = rec["measures"]
    cfg = setup.capture_cfg
    f0_keys = [k for k in measures if k.startswith("f0_bf")]
    if f0_keys:
        for k in f0_keys:
            note = int(k[5:].rsplit("_", 1)[-1]) if "_" in k[5:] \
                else int(cfg.get("note", 60))
            note_hz = 440.0 * 2 ** ((note - 69) / 12.0)
            if g["axis"] == "irr":
                expected = note_hz                 # BF base is the neutral program
            elif "f0_of" in cfg:
                expected = cfg["f0_of"](float(g["value"]), note)
            else:
                expected = cfg.get("f0_expected") or note_hz
            if not sanity_ok(measures[k], float(expected)):
                return False
        return True
    return any(v > -70.0 for k, v in measures.items() if k.startswith("rms_db_bf"))


def run_session(n: int, rows: list[str] | None = None, log: Path | None = None,
                include_stretch: bool = False) -> int:
    """Run the remaining conditions of session n (resume from the log).

    Flow per condition (CALIBRATE.md section 1): Blofeld verified load ->
    Iridium init-patch (>=1 s) -> converter base apply -> condition apply ->
    readback-verified -> FX state -> hygiene (row-aware) -> capture per take
    -> sanity gate -> estimator -> log. DTD guard: 3 consecutive unverified
    conditions abort with exit code 2 (power-cycle, rerun resumes).
    """
    import time
    from bloridium import audio, midi
    import _device_tool
    import _measure as M

    log = Path(log) if log is not None else LOG_DIR / f"session{n}.jsonl"
    row_ids = list(rows) if rows else SESSIONS[n]
    plan = [c for c in session_plan(n, include_stretch) if c["row"] in set(row_ids)]
    import json as _json
    records = []
    if log.exists():
        records = [_json.loads(line) for line in log.read_text().splitlines()
                   if line.strip()]
    done = {(r["row"], r["axis"], float(r["value"]), int(r["take"]))
            for r in records}
    seeded = {(r["row"], r["axis"], float(r["value"]), int(r["take"]))
              for r in records if r.get("provenance")}
    # spot conditions are always measured fresh: a condition whose only
    # logged record is a seed is re-measured (seed record stays as provenance)
    todo = [c for c in plan
            if (c["row"], c["axis"], c["value"], c["take"]) not in done
            or (c.get("spot")
                and (c["row"], c["axis"], c["value"], c["take"]) in seeded)]
    print(f"session {n}: {len(plan)} conditions, {len(done & {(c['row'], c['axis'], c['value'], c['take']) for c in plan})} already logged, {len(todo)} to measure")
    if not todo:
        return 0
    missing = sorted({c["row"] for c in todo} - set(SETUPS))
    if missing:
        raise SystemExit(f"no RowSetup for: {', '.join(missing)}")

    probe = _load_probe()
    floor_db = float(probe.get("noise_floor_db", -58.0))
    bl = midi.connect("blofeld")
    irr = _device_tool.Iridium()
    note_port = NotePort(_device_tool.PORT)
    quiet_queue: list[dict] = []
    unverified_streak = 0
    # Group pending conditions by (row, axis, value): ONE device setup per
    # group with all pending takes inside. Takes are flattened in the plan;
    # a setup per plan entry would double QUIR load (DTD pressure) and runtime.
    groups: dict[tuple[str, str, float], dict] = {}
    for c in todo:
        key = (c["row"], c["axis"], c["value"])
        g = groups.setdefault(key, {"row": c["row"], "axis": c["axis"],
                                    "value": c["value"], "takes": set(),
                                    "spot": False})
        g["takes"].add(int(c["take"]))
        g["spot"] = g["spot"] or bool(c.get("spot"))
    try:
        for g in groups.values():
            row = ROWS[g["row"]]
            setup = SETUPS[g["row"]]
            # --- Blofeld: verified load (device-normalized SDATA is the truth)
            raw = int(g["value"]) if g["axis"] == "bf" else int(row.neutral_bf)
            sdata = setup.bf_sdata(raw)
            actual = M.load_sndd_actual(bl, sdata)
            if actual is None:
                print(f"  WARN {g['row']}: no Blofeld readback", flush=True)
            # --- Iridium: init, wait, converter base, condition, verify
            irr.cmd("init-patch", wait=1.2, timeout=1.5)
            time.sleep(1.0)
            try:
                from profile_todo_measure import overrides_for
                base_ov = _flatten_overrides(
                    overrides_for(actual if actual is not None else sdata))
                irr.set_many(sorted(base_ov.items()))
            except Exception as exc:
                print(f"  WARN {g['row']}: base apply: {exc}", flush=True)
            norm = float(g["value"]) if g["axis"] == "irr" else (
                float(setup.convert(raw)) if setup.convert else float(raw) / 127.0)
            irr.set_many(sorted(setup.irr_apply(norm).items()))
            targets = setup.verify(norm)
            verified = _verify_irr(irr, targets)
            if not verified:
                unverified_streak += 1
                try:
                    got = {name: irr.get(name) for name, _ in targets}
                except Exception:
                    got = {}
                print(f"  UNVERIFIED {g['row']} {g['axis']}={g['value']} "
                      f"(streak {unverified_streak}): want {targets}, got {got}",
                      flush=True)
                if unverified_streak >= 3:
                    print("3 consecutive unverified conditions - 'No free DTD'? "
                          "Power-cycle the Iridium, then rerun; the log resumes.")
                    return 2
                continue
            unverified_streak = 0
            try:
                from profile_todo_measure import apply_fx
                if setup.fx != "none":             # 'none': the row carries its own FX state
                    apply_fx(irr, {"kind": "fx1" if setup.fx == "fx1"
                                   else "fx2" if setup.fx == "fx2" else "dry"})
            except Exception as exc:
                print(f"  WARN {g['row']}: apply_fx: {exc}", flush=True)
            cfg = setup.capture_cfg
            notes = list(cfg.get("notes", [cfg.get("note", 60)]))
            for take in sorted(g["takes"]):
                _apply_hygiene(bl, note_port, skip_ir_cc7=_skip_ir_cc7(row))
                if setup.capture_fn is not None:
                    captures = setup.capture_fn(bl, note_port, cfg)
                else:
                    captures = {}
                    for note in notes:
                        captures[int(note)] = M.capture(
                            bl, note_port, note=int(note),
                            vel=int(cfg.get("vel", 100)),
                            dur=float(cfg.get("dur", 2.0)),
                            pre=float(cfg.get("pre", 0.35)))
                cond = dict(g)
                cond["take"] = take
                rec = _record_condition(cond, row, setup, captures, M.SR)
                irr_lvls = [v for k, v in rec["measures"].items()
                            if k.startswith("irr_db")]
                irr_lvl = min(irr_lvls) if irr_lvls else None
                if row.quiet and irr_lvl is not None and needs_quiet(irr_lvl, floor_db):
                    quiet_queue.append({"cond": cond, "setup": setup, "notes": notes,
                                        "vel": int(cfg.get("vel", 100)),
                                        "dur": float(cfg.get("dur", 2.0)),
                                        "pre": float(cfg.get("pre", 0.35))})
                    print(f"  QUEUED(quiet) {g['row']} {g['axis']}={g['value']} "
                          f"take {take} (irr {irr_lvl:.1f} dB vs floor {floor_db:.1f})",
                          flush=True)
                    break
                if not loggable(verified, _sane(g, rec, setup)):
                    print(f"  RETRY {g['row']} {g['axis']}={g['value']} take {take} "
                          f"(sanity failed: {rec['measures']})", flush=True)
                    continue
                append_record(log, rec)
                done.add((rec["row"], rec["axis"], rec["value"], rec["take"]))
                print(f"  ok {g['row']} {g['axis']}={g['value']} take {take} "
                      f"{rec['measures']}", flush=True)
    finally:
        note_port.close()
        irr.close()
    if quiet_queue:
        _quiet_pass(quiet_queue, bl, log, floor_db)
    return 0


def _quiet_pass(queued: list[dict], bl, log: Path, floor_db: float) -> None:
    """Re-record queued floor-crossing conditions with the Iridium USB
    unplugged (notes via Launchpad DIN). No readback here - every condition
    was verified before unplugging. Points still below the floor are logged
    with below_floor=True and become 'below floor, n/a' in the report."""
    import time
    import _measure as M

    lp = _find_launchpad_port()
    if lp is None:
        print(f"quiet pass skipped: no Launchpad port found; {len(queued)} "
              "conditions remain unlogged (connect the Launchpad and rerun)")
        return
    irr = None
    try:
        irr.close()
    except Exception:
        pass
    input(f"\nQUIET PASS ({len(queued)} conditions): unplug the Iridium USB now, then press Enter...")
    port = NotePort(lp)
    try:
        for item in queued:
            c, setup = item["cond"], item["setup"]
            _apply_hygiene(bl, port, skip_ir_cc7=_skip_ir_cc7(ROWS[c["row"]]))
            captures = {}
            for note in item["notes"]:
                captures[int(note)] = M.capture(bl, port, note=int(note),
                                                vel=item["vel"], dur=item["dur"],
                                                pre=item["pre"])
            rec = _record_condition(c, ROWS[c["row"]], setup, captures, M.SR,
                                    quiet=True)
            lvl = min(v for k, v in rec["measures"].items()
                      if k.startswith("irr_db")) \
                if any(k.startswith("irr_db") for k in rec["measures"]) else None
            rec["below_floor"] = bool(lvl is not None and needs_quiet(lvl, floor_db))
            append_record(log, rec)
            print(f"  ok(quiet) {c['row']} {c['axis']}={c['value']} "
                  f"{rec['measures']}", flush=True)
    finally:
        port.close()
    input("\nPlug the Iridium USB back in, wait for it to enumerate, then press Enter...")


def report(session: int, log: Path | None = None) -> None:
    """Per-row verdict lines: bands applied to the logged curves, provenance
    shown (imported/spot/extend/fresh). Verdict bands are post-hoc
    re-appliable to the recorded curves."""
    log = Path(log) if log is not None else LOG_DIR / f"session{session}.jsonl"
    if not log.exists():
        print(f"no log at {log}")
        return
    import json as _json
    records = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    for rid in SESSIONS[session]:
        row = ROWS[rid]
        recs = [r for r in records if r["row"] == rid]
        if not recs:
            print(f"{rid}: no data")
            continue
        # comparison pairs: one capture holds BOTH devices at the same condition
        pairs = sorted(
            (float(r["value"]), float(r["measures"]["bf"]), float(r["measures"]["irr"]))
            for r in recs
            if r["axis"] == "bf" and "bf" in r.get("measures", {})
            and "irr" in r.get("measures", {}))
        # irr-axis records are Iridium device-scale ANCHOR data (for fix sessions)
        anchors = sum(1 for r in recs if r["axis"] == "irr")
        if len(pairs) >= 2:
            verdict, details = evaluate_row(
                row.quantity,
                [(v, b) for v, b, _ in pairs],
                [(v, i) for v, _, i in pairs])
        else:
            verdict, details = "pending", {"n_pairs": len(pairs)}
        prov = ",".join(row.reuse) if row.reuse else "fresh"
        print(f"{rid} [{row.quantity}] {verdict} ({prov}) {details} "
              f"irr_anchors={anchors}")


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--list", action="store_true", help="print the row registry")
    ap.add_argument("--plan", type=int, metavar="N", help="print session N conditions")
    ap.add_argument("--seed", type=int, metavar="N", help="seed session N reuse rows into the log")
    ap.add_argument("--run", type=int, metavar="N", help="run session N (hardware)")
    ap.add_argument("--report", type=int, metavar="N", help="verdict lines for session N")
    ap.add_argument("--row", action="append", metavar="ID", help="restrict to row ID(s)")
    ap.add_argument("--include-stretch", action="store_true")
    ap.add_argument("--log", type=Path, default=None)
    ap.add_argument("--probe", action="store_true", help="session-0 rig probe (Task 5)")
    ap.add_argument("--single-mode", action="store_true",
                    help="pre-answer the probe's Single-mode question (stdin is "
                         "unreliable after the audio framework loads)")
    args = ap.parse_args(argv)

    if args.list:
        for rid in SESSIONS[sorted(SESSIONS)[0]]:
            pass
        for n in sorted(SESSIONS):
            for rid in SESSIONS[n]:
                r = ROWS[rid]
                tags = [t for t, on in (("spot", r.spot), ("quiet", r.quiet),
                                        ("cc7x", r.cc7_exception),
                                        ("stretch", r.stretch)) if on]
                print(f"{rid:4} s{n} {r.quantity:9} {'/'.join(tags) or '-':12} "
                      f"{r.title}")
        return 0
    if args.plan is not None:
        plan = session_plan(args.plan, args.include_stretch)
        if args.row:
            plan = [c for c in plan if c["row"] in set(args.row)]
        for c in plan:
            mark = " spot" if c.get("spot") else ""
            print(f"{c['row']:4} {c['axis']:3} {c['value']:7.3f} take {c['take']}{mark}")
        print(f"{len(plan)} conditions")
        return 0
    if args.seed is not None:
        rows = args.row or SESSIONS[args.seed]
        log = args.log or LOG_DIR / f"session{args.seed}.jsonl"
        n = seed_log(log, rows)
        print(f"seeded {n} records into {log}")
        return 0
    if args.run is not None:
        return run_session(args.run, rows=args.row, log=args.log,
                           include_stretch=args.include_stretch)
    if args.report is not None:
        report(args.report, log=args.log)
        return 0
    if args.probe:
        result = probe_rig(single_mode=args.single_mode)
        print(json.dumps(result, indent=2))
        return 0
    ap.print_help()
    return 1


# session-1 row setups register at import (tests exercise the builders;
# sessions 2-4 register theirs the same way)
_register_session1()
_register_session2()
_register_session3()
_register_session4()


if __name__ == "__main__":
    raise SystemExit(main())
