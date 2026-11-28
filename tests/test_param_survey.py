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
    ROWS, SEEDS, SESSIONS, append_record, load_log, seed_log,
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
