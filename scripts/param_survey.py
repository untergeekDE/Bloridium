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
from dataclasses import dataclass, field
from pathlib import Path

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
              reuse=("doc:semitone_slots-2026-11-22",),
              notes="raw encodes semitones -12/-7/-1/0/+1/+7/+12 (raw 64 = +0)"),
    "F2": Row("F2", "Osc Detune -> OscNFinePitch", 1, "pitch",
              (32, 48, 56, 64, 72, 80, 96), 64,
              reuse=("doc:PROFILING-INIT-2026-11-21",), spot=True,
              notes="heterodyne cents; +/-101 cent per norm on the Blofeld"),
    "F3": Row("F3", "F1/F2 Cutoff parallel -> FilterN CutOff", 1, "pitch",
              (32, 48, 64, 80, 96, 112), 64,
              reuse=("doc:CALIBRATE-2026-11-14-calib-200-205",), spot=True,
              notes="Hz bridge; Blofeld semitone steps around raw 64"),
    "F4": Row("F4", "F2 Cutoff serial -> DigiFormerAmount (per Former model)", 1,
              "pitch", (32, 48, 64, 80, 96, 112), 64,
              notes="serial context: Filter2State=Off, DigiFormerType Nave/PPG LP24; A12: no global scalar"),
    "F5": Row("F5", "Filter Resonance -> FilterNReso / DigiFormerColor", 1, "level",
              (0, 32, 64, 80, 96, 104, 112, 120, 127), 0,
              reuse=("doc:CALIBRATE-self-osc-threshold-raw-113",),
              notes="dB peak at f0 vs flat; threshold raw 113 -> 1.0 stands"),
    "F6": Row("F6", "Filter Keytrack -> FilterNKeytrack", 1, "pitch",
              (0, 32, 64, 96, 127), 0,
              notes="f0 at notes 48/60/72; delta Hz per octave"),
    "F7": Row("F7", "Unisono Detune -> UnisonoDetune (+OscNWaveformSpread)", 1, "pitch",
              (0, 16, 32, 64, 96, 127), 0,
              notes="TAINTED: 0.6.8 spread fix writes OscNWaveformSpread too - full fresh sweep, verify reads it"),
    "F8": Row("F8", "Unisono Count -> UnisonoCount", 1, "pitch",
              (0, 16, 48, 112), 0,
              reuse=("doc:TODO-MEASURE-2026-11-21",),
              notes="voices = (raw>>4)+1 -> 1/2/4/8; readback authoritative, width re-check at Detune 127 under 0.6.8"),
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
              (0, 16, 32, 48, 64, 80, 96, 112), 64,
              notes="clock indices; measured against documented 120 BPM default"),
    "T9": Row("T9", "FX Delay time (Effect 2 p4/p11)", 2, "time",
              (32, 64, 96, 112, 127), 64, quiet=True,
              notes="echo spacing via tail autocorrelation; converter writes NO delay time - the gap is the finding; fx=fx2 Delay"),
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
              reuse=("doc:MATRIX_PITCH_CAL-2026-11-21",), spot=True,
              notes="static semitones via heterodyne; spot + IR high-amount region check"),
    "M2": Row("M2", "LFO->Pitch depth (direct + matrix)", 4, "mod_pitch",
              (64, 72, 80, 88, 96, 104, 112, 120, 127), 64,
              reuse=("doc:LFO-PITCH-CALIB-2026-11-26",),
              notes="A8 covers 64-127 both paths; NEW: Iridium device-scale axis > 0.748"),
    "M3": Row("M3", "LFO->F1/F2 Cutoff depth", 4, "mod_cutoff",
              (64, 72, 80, 88, 96, 104, 112, 120, 127), 64,
              reuse=("doc:LFO-CUTOFF-CALIB-2026-11-26",),
              notes="confirmed <= raw 103 / <= 0.75; NEW: IR axis > 0.75 (A9b unblock)"),
    "M4": Row("M4", "Filter Env Amount -> FilterNEnvAmount", 4, "mod_pitch",
              (64, 77, 90, 103, 116, 127), 64,
              reuse=("doc:FILTER-ENV-2026-11-27",),
              notes="peak (transient) AND sustained cutoff position separately; sub-conditions sustain 1.0/0.5"),
    "M5": Row("M5", "PWM Amount -> WF Warp", 4, "mod_cutoff",
              (0, 32, 64, 96, 127), 64,
              reuse=("doc:TODO-MEASURE-pulse_amt-2026-11-21",),
              notes="converter bug: amt!=0 should be amt!=64 (bipolar, 64=neutral) - document, do not fix here"),
    "M6": Row("M6", "Pulsewidth static -> OscNWaveformPW / WT Position", 4, "level",
              (0, 32, 64, 96, 127), 64,
              notes="harmonic ratios vs PW, pulse osc; wavetable-mode position spot-check on Osc 1"),
    "M7": Row("M7", "Amp Mod amount -> matrix->Volume", 4, "level",
              (64, 80, 96, 112, 127), 64,
              notes="tremolo depth dB"),
    "M8": Row("M8", "Filter Pan amount -> matrix->F1 Pan", 4, "level",
              (0, 64, 127), 64,
              reuse=("doc:Test-E-2026-11-21",),
              notes="stereo balance; Test E cos 0.997/0.998 at 0%/100%"),
    "L7": Row("L7", "FX Chorus Rate/Depth/Mix -> Chorus*", 4, "rate",
              (0, 32, 64, 96, 127), 64,
              notes="sub-quantities: rate (rate class), depth (mod_cutoff), mix (level); AM demod window >= 60 ms"),
    "L8": Row("L8", "Reverb Mix/Decay -> ReverbGain/ReverbTime", 4, "level",
              (0, 32, 64, 96, 127), 64, quiet=True,
              reuse=("doc:todo_measure_reverb-2026-11-21",),
              notes="mix table imported (A3); NEW: decay"),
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
