"""Param survey Task 1: row registry + JSONL log/resume core.

Campaign spec: docs/research/superpowers/specs/2026-11-28-param-survey-design.md
Plan: docs/research/superpowers/plans/2026-11-28-param-survey.md
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
for p in (REPO, REPO / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from param_survey import (  # noqa: E402
    ROWS, SEEDS, SESSIONS, append_record, evaluate_row, hygiene_ccs,
    load_log, needs_quiet, sanity_ok, seed_log,
)


def test_registry_complete():
    assert len([r for r in ROWS.values() if not r.stretch]) == 33
    assert set(ROWS) == {r.id for r in ROWS.values()}            # unique ids
    assert SESSIONS == {1: ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"],
                        2: ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9"],
                        3: ["L1", "L2", "L3", "L4", "L5", "L6"],
                        4: ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8",
                            "L7", "L8", "L9", "L10"]}


def test_registry_flags():
    assert {r.id for r in ROWS.values() if r.quiet} == {"T9", "L3", "L4", "L8"}
    assert {r.id for r in ROWS.values() if r.cc7_exception} == {"L2"}
    assert {r.id for r in ROWS.values() if r.stretch} == {"L9", "L10"}
    assert {r.id for r in ROWS.values() if r.spot} == {"F2", "F3", "T5", "M1"}
    for r in ROWS.values():                  # neutral zero-check in every BF sweep
        assert r.neutral_bf in r.bf_sweep
    for r in ROWS.values():                  # reuse tags only on import/extend rows
        assert (bool(r.reuse) or r.spot) == (r.id in {"F1", "F2", "F3", "F5", "F8",
                                                      "T5", "T6", "M1", "M2", "M3",
                                                      "M4", "M5", "M8", "L8"})


def test_seed_log_imports_with_provenance(tmp_path):
    p = tmp_path / "log.jsonl"
    SEEDS["F2"] = [{"row": "F2", "axis": "bf", "value": 32.0, "take": 1,
                    "cents": 25.2, "provenance": "doc:PROFILING-INIT-2026-11-21"}]
    try:
        assert seed_log(p, ["F2"]) == 1          # seeds once ...
        assert seed_log(p, ["F2"]) == 0          # ... and never twice
        assert ("F2", "bf", 32.0, 1) in load_log(p)
    finally:
        SEEDS.pop("F2", None)


def test_log_roundtrip(tmp_path):
    p = tmp_path / "log.jsonl"
    append_record(p, {"row": "F2", "axis": "bf", "value": 96.0, "take": 1, "f0_hz": 261.9})
    append_record(p, {"row": "F2", "axis": "bf", "value": 96.0, "take": 2, "f0_hz": 261.8})
    assert load_log(p) == {("F2", "bf", 96.0, 1), ("F2", "bf", 96.0, 2)}


# ---- Task 3: verdict bands, hygiene, quiet rule --------------------------

def test_evaluate_identity_confirmed():
    pts = [(v, float(v)) for v in (32, 64, 96)]
    assert evaluate_row("level", pts, pts)[0] == "confirmed"


def test_evaluate_time_curve_needed():
    bf = [(32, 1.0), (64, 2.0), (96, 4.0)]
    irr = [(32, 0.5), (64, 1.0), (96, 2.0)]        # 2x off everywhere
    v, d = evaluate_row("time", bf, irr)
    assert v == "curve" and d["worst_ratio"] == 0.5


def test_evaluate_broken_nonmonotone():
    bf = [(32, 1.0), (64, 2.0), (96, 3.0)]
    irr = [(32, 1.0), (64, 0.5), (96, 3.0)]
    assert evaluate_row("time", bf, irr)[0] == "broken"


def test_evaluate_na_when_both_inert():
    bf = [(32, 0.0), (64, 0.0)]
    assert evaluate_row("level", bf, bf)[0] == "na"


def test_evaluate_broken_one_sided_inert():
    bf = [(32, 1.0), (64, 2.0), (96, 3.0)]
    irr = [(32, 2.0), (64, 2.0), (96, 2.0)]        # Iridium flat
    assert evaluate_row("level", bf, irr)[0] == "broken"


def test_evaluate_pitch_band():
    bf = [(32, 440.0), (64, 466.16), (96, 493.88)]
    dev15 = [(v, m * 2 ** (15 / 1200)) for v, m in bf]   # +15 cents
    dev5 = [(v, m * 2 ** (5 / 1200)) for v, m in bf]    # +5 cents
    assert evaluate_row("pitch", bf, dev15)[0] == "curve"
    assert evaluate_row("pitch", bf, dev5)[0] == "confirmed"


def test_evaluate_mod_cutoff_band():
    bf = [(64, 3.0), (96, 6.0)]
    assert evaluate_row("mod_cutoff", bf, [(64, 6.0), (96, 9.0)])[0] == "curve"  # +3 dB
    assert evaluate_row("mod_cutoff", bf, [(64, 4.0), (96, 7.0)])[0] == "confirmed"  # +1 dB


def test_evaluate_convert_interpolates_ir_curve():
    """With convert given, IR is evaluated at the converted BF points."""
    bf = [(32, 1.0), (64, 2.0)]                       # raw 32 -> norm 0.25
    irr = [(0.25, 0.5), (0.5, 1.0)]                   # IR device-scale axis
    v, d = evaluate_row("time", bf, irr, convert=lambda r: r / 128.0)
    assert v == "curve" and d["worst_ratio"] == 0.5


def test_hygiene_and_quiet_and_sanity():
    full = hygiene_ccs()
    assert (5, 7, 127) in full
    assert (5, 7, 127) not in hygiene_ccs(skip_ir_cc7=True)
    assert needs_quiet(-65.0, -58.0) and not needs_quiet(-40.0, -58.0)
    assert sanity_ok(261.9, 261.63) and not sanity_ok(300.0, 261.63)
