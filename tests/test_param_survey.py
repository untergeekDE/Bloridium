"""Param survey Task 1: row registry + JSONL log/resume core.

Campaign spec: docs/research/superpowers/specs/2026-11-28-param-survey-design.md
Plan: docs/research/superpowers/plans/2026-11-28-param-survey.md
"""

import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
for p in (REPO, REPO / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from param_survey import (  # noqa: E402
    ROWS, SEEDS, SESSIONS, SETUPS, append_record, evaluate_row, hygiene_ccs,
    load_log, loggable, needs_quiet, sanity_ok, seed_log, session_plan,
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
    saved = SEEDS.get("F2")
    SEEDS["F2"] = [{"row": "F2", "axis": "bf", "value": 32.0, "take": 1,
                    "cents": 25.2, "provenance": "doc:PROFILING-INIT-2026-11-21"}]
    try:
        assert seed_log(p, ["F2"]) == 1          # seeds once ...
        assert seed_log(p, ["F2"]) == 0          # ... and never twice
        assert ("F2", "bf", 32.0, 1) in load_log(p)
    finally:
        if saved is None:
            SEEDS.pop("F2", None)
        else:
            SEEDS["F2"] = saved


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


def test_evaluate_monotonicity_ignores_noise_dips():
    """A dip within the 2 %-of-span deadband is noise, not a sign flip
    (F5 session-1 evidence: 36.63 -> 36.61 dB tripped 'non-monotone')."""
    bf = [(0, 24.3), (32, 30.2), (64, 35.4), (96, 36.63), (112, 36.61)]
    irr = [(0, 23.9), (32, 24.1), (64, 34.0), (96, 36.1), (112, 36.1)]
    verdict, _ = evaluate_row("level", bf, irr)
    assert verdict in ("confirmed", "curve")      # NOT "broken"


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


# ---- Task 4: session plan + verify gates ---------------------------------

def test_session_plan_pure_and_complete():
    plan = session_plan(1)
    assert {c["row"] for c in plan} == set(SESSIONS[1])
    assert all(c["axis"] in ("bf", "irr") and c["take"] in (1, 2) for c in plan)
    assert all(c["value"] in ROWS[c["row"]].bf_sweep
               for c in plan if c["axis"] == "bf" and not c.get("spot"))
    # spot rows carry exactly 3 fresh conditions, marked, on the bf axis
    for rid in ("F2", "F3"):
        spots = [c for c in plan if c["row"] == rid and c.get("spot")]
        assert len(spots) == 3 and all(c["axis"] == "bf" for c in spots)


def test_session_plan_skips_stretch_unless_requested():
    assert {c["row"] for c in session_plan(4)} == set(SESSIONS[4]) - {"L9", "L10"}
    assert {c["row"] for c in session_plan(4, include_stretch=True)} == set(SESSIONS[4])


def test_session_plan_irr_axis_for_identity_rows():
    plan = session_plan(2)
    # T1 has irr_sweep=None -> identity 3-point spot-check on the irr axis
    t1_irr = [c for c in plan if c["row"] == "T1" and c["axis"] == "irr"]
    assert len(t1_irr) == 3 * ROWS["T1"].takes
    assert all(c["value"] in (0.25, 0.5, 0.75) for c in t1_irr)


def test_plan_minus_log_is_remaining_work():
    plan = session_plan(1)
    done = {("F2", "bf", 32.0, 1), ("F2", "bf", 32.0, 2)}
    left = [c for c in plan if (c["row"], c["axis"], c["value"], c["take"]) not in done]
    assert len(left) == len(plan) - 2


def test_loggable_gate():
    assert loggable(verified=True, sane=True)
    assert not loggable(verified=False, sane=True)   # dead row must not be logged
    assert not loggable(verified=True, sane=False)


def test_quiet_values_flagged():
    assert needs_quiet(-70.0, -58.0)
    assert evaluate_row("level", [(0.0, -70.0)], [(0.0, -70.0)])[0] == "na"


# ---- Task 6: session-1 F-row setup builders -------------------------------

def _mk_setup(cfg: dict):
    """Minimal RowSetup stand-in for testing _sane."""
    from dataclasses import dataclass as _dc
    @_dc
    class _S:
        capture_cfg: dict
    return _S(cfg)


def test_sane_accepts_pitch_shifted_f0_via_f0_of():
    from param_survey import _sane
    setup = _mk_setup({"f0_of": lambda v, note: 261.63 * 2 ** ((v - 64) / 12.0)})
    g = {"row": "F1", "axis": "bf", "value": 52.0}
    rec = {"measures": {"f0_bf": 131.0}}          # F1 raw 52 = -12 semi = C3
    assert _sane(g, rec, setup)


def test_sane_rejects_wrong_patch_at_neutral():
    from param_survey import _sane
    setup = _mk_setup({})                          # default: note 60 -> 261.63 Hz
    g = {"row": "F5", "axis": "bf", "value": 64.0}
    rec = {"measures": {"f0_bf": 440.0}}            # wrong patch would show this
    assert not _sane(g, rec, setup)


def test_sane_irr_axis_expects_neutral_bf():
    from param_survey import _sane
    setup = _mk_setup({"f0_of": lambda v, note: 261.63 * 2 ** ((v - 64) / 12.0)})
    g = {"row": "F1", "axis": "irr", "value": 12.0}   # BF base stays neutral
    rec = {"measures": {"f0_bf": 261.0}}
    assert _sane(g, rec, setup)


def test_flatten_overrides():
    from param_survey import _flatten_overrides
    ov = {"Filter1CutOff": (0.51, "440 Hz"), "Filter1Reso": 0.25}
    flat = _flatten_overrides(ov)
    assert flat == {"Filter1CutOff": 0.51, "Filter1Reso": 0.25}


def test_f_builders_place_the_parameter_byte():
    cases = [("F1", 2, 65), ("F2", 3, 96), ("F3", 78, 96), ("F5", 80, 104),
             ("F6", 86, 32), ("F7", 59, 32), ("F8", 58, 48)]
    for rid, idx, val in cases:
        assert SETUPS[rid].bf_sdata(val)[idx] == val, rid


def test_f_isolation_bytes_intact():
    s = SETUPS["F2"].bf_sdata(96)
    assert s[128] == 0                    # FX1 bypass
    assert s[129] == 0                    # FX1 mix
    assert s[261] == 0 and s[262] == 0 and s[263] == 64   # matrix row 1 off + neutral
    assert s[167] == 64                   # LFO1 fade neutral (0.6.6 lesson)
    assert s[61] == 127 and s[62] == 0    # only osc 1 audible
    assert s[80] == 0                     # resonance neutral in the base


def test_f_convert_matches_shipped_mappings():
    import math
    assert SETUPS["F2"].convert(96) == 0.5 + (96 - 64) / 127.0
    assert SETUPS["F1"].convert(76) == 36.0                # +12 semi -> cp 36
    assert SETUPS["F8"].convert(112) == 7.0                # 8 voices -> enum 7
    # cutoff via the Hz bridge: raw 64 -> 440 Hz both sides
    norm64 = SETUPS["F3"].convert(64)
    hz = 10 ** (0.9117 + 3.387 * norm64)
    assert abs(hz - 440.0) < 1.0
    assert SETUPS["F5"].convert(120) == 1.0                # raw/113 clamp


def test_f7_writes_and_verifies_spread():
    apply = SETUPS["F7"].irr_apply(0.75)
    assert apply == {"UnisonoDetune": 0.75, "Osc1WaveformSpread": 0.75}
    assert ("Osc1WaveformSpread", 0.75) in SETUPS["F7"].verify(0.75)


def test_l5_mirrors_shipped_converter():
    setup = SETUPS["L5"]
    norm64 = setup.convert(64)
    apply = setup.irr_apply(norm64)
    assert abs(apply["AmpVeloAmount"] - 64 / 127) < 1e-9      # no double norm!
    assert abs(apply["MatrixAmount1"] - (0.5 + 0.5 * 64 / 127)) < 1e-9
    assert ("MatrixAmount1", apply["MatrixAmount1"]) in setup.verify(norm64)
    zero = setup.irr_apply(0.0)
    assert zero["MatrixOnOff1"] == 0.0


def test_l_builders_place_the_parameter_byte():
    cases = [("L1", 63, 96), ("L2", 121, 64), ("L3", 71, 96),
             ("L4", 81, 96), ("L5", 122, 64), ("L6", 88, 96)]
    for rid, idx, val in cases:
        assert SETUPS[rid].bf_sdata(val)[idx] == val, rid
    # level/balance interleaved: byte 62 is O1 BALANCE, 63 is O2 LEVEL
    s = SETUPS["L1"].bf_sdata(96)
    assert s[62] == 0 and s[61] == 96


def test_l4_verify_matches_fx_drive_context():
    v96 = SETUPS["L4"].convert(96)
    assert ("FX1Type", 8.0) in SETUPS["L4"].verify(v96)
    assert ("FX1Type", 0.0) in SETUPS["L4"].verify(0.0)       # no drive -> FX off


def test_f2_f3_seeds_carry_provenance():
    assert len(SEEDS["F2"]) == 4
    assert all(r["provenance"].startswith("doc:") for r in SEEDS["F2"])
    assert len(SEEDS["F3"]) == 1 and SEEDS["F3"][0]["value"] == 64.0


# ---- Task 7: session-2 T-row setup builders --------------------------------

def test_t_builders_place_the_parameter_byte():
    cases = [("T1", 211, 96), ("T2", 213, 64), ("T3", 217, 96),
             ("T5", 57, 85), ("T6", 161, 40), ("T7", 167, 80),
             ("T8", 161, 110)]
    for rid, idx, val in cases:
        assert SETUPS[rid].bf_sdata(val)[idx] == val, rid


def test_t4_sets_all_three_filter_env_bytes():
    s = SETUPS["T4"].bf_sdata(96)
    assert s[199] == 96 and s[201] == 96 and s[205] == 96   # A/D/R same value
    assert s[202] == 32            # low sustain -> decay + release visible
    assert s[87] == 100            # F1 env amount +36 for a strong cutoff swing


def test_t5_t6_seeds_and_converts():
    assert len(SEEDS["T5"]) == 4 and len(SEEDS["T6"]) == 7
    assert abs(SETUPS["T5"].convert(70) - 0.79) < 0.01      # shipped glide anchor
    # T7: shipped 0.6.6+ semantics - fade-in maps to Attack, fade-out unmapped
    assert SETUPS["T7"].convert(80) > 0.0 and SETUPS["T7"].convert(40) == 0.0
    # T8: clock index -> SyncRatio enum index (shipped tables)
    assert SETUPS["T8"].convert(114) == 23.0


def test_t9_carries_its_own_fx_state():
    apply = SETUPS["T9"].irr_apply(0.5)
    assert apply["FX2Type"] == 5.0          # qpat Delay enum
    assert ("FX2Type", 5.0) in SETUPS["T9"].verify(0.5)
    assert SETUPS["T9"].fx == "none"        # runner must not dry/override it


# ---- Task 9: session-4 M/FX-row setup builders -----------------------------

def test_m_builders_place_the_parameter_byte():
    cases = [("M1", 263, 96), ("M2", 263, 96), ("M3", 263, 96), ("M4", 87, 96),
             ("M5", 27, 96), ("M6", 9, 96), ("M7", 124, 96), ("M8", 95, 96),
             ("L7", 130, 96), ("L8", 145, 96), ("L9", 130, 96), ("L10", 150, 96)]
    for rid, idx, val in cases:
        assert SETUPS[rid].bf_sdata(val)[idx] == val, rid


def test_m_row_contexts():
    s = SETUPS["M1"].bf_sdata(96)
    assert s[261] == 30 and s[262] == 1          # Mod1 = MAXIMUM -> O1 Pitch
    s = SETUPS["M2"].bf_sdata(96)
    assert s[261] == 1 and s[262] == 0           # Mod1 = LFO1 -> Pitch
    s = SETUPS["M3"].bf_sdata(96)
    assert s[262] == 20 and s[8] == 2 and s[78] == 64    # F1 Cutoff dest, saw, 440 Hz
    assert (s[264], s[265], s[266]) == (1, 0, 74)       # ref vibrato row 2 (A9 lock-in)
    s = SETUPS["M4"].bf_sdata(96)
    assert s[199] == 0 and s[202] == 127 and s[205] == 127   # fast attack, sustain full
    s = SETUPS["M5"].bf_sdata(96)
    assert s[8] == 0 and s[24] == 1 and s[63] == 127   # osc1 off, osc2 pulse, audible
    assert s[26] == 1 and s[161] == 20                 # PWM src LFO1, speed 20 (A1)
    s = SETUPS["M6"].bf_sdata(96)
    assert s[8] == 1 and s[61] == 127                 # osc1 pulse audible
    s = SETUPS["M7"].bf_sdata(96)
    assert s[123] == 1                                 # Amp mod source = LFO 1
    s = SETUPS["M8"].bf_sdata(96)
    assert s[94] == 30                                 # Pan source = MAXIMUM (constant)
    s = SETUPS["L7"].bf_sdata(96)
    assert s[128] == 1 and s[129] == 64 and s[131] == 64   # FX1 chorus, mix/depth mid
    s = SETUPS["L8"].bf_sdata(96)
    assert s[144] == 8 and s[148] == 100               # FX2 reverb, time byte at
    # the A3 protocol value (64 decays before the +1.0 s tail window)
    s = SETUPS["L10"].bf_sdata(96)
    assert s[144] == 6 and s[145] == 100               # FX2 delay, mix fixed


def test_m_converts_match_shipped():
    from bloridium import qpat_map as qm
    assert SETUPS["M1"].convert(96) == qm.amt_bipolar(96)
    assert SETUPS["M2"].convert(112) == qm.amt_bipolar(112)
    assert SETUPS["M3"].convert(127) == qm.amt_bipolar(127)
    assert SETUPS["M4"].convert(103) == qm.norm(103)
    assert SETUPS["M5"].convert(127) == qm.amt_bipolar(127)
    assert SETUPS["M6"].convert(127) == qm.norm(127) * 0.5      # PW *0.5 shipped
    assert SETUPS["M7"].convert(96) == qm.amt_bipolar(96)
    assert SETUPS["M8"].convert(127) == qm.bipolar_amount_full(127)
    assert SETUPS["L7"].convert(32) == qm.norm(32)
    assert SETUPS["L8"].convert(32) == qm.norm(32)
    assert SETUPS["L9"].convert(96) == qm.norm(96)
    assert SETUPS["L10"].convert(64) == qm.norm(64)


def test_m_matrix_rows_use_runtime_enums():
    from bloridium import qpat_map as qm
    a = SETUPS["M1"].irr_apply(0.6)
    assert a["MatrixSrc1"] == qm.MATRIX_SRC["Constant"]
    assert a["MatrixDst1"] == qm.MATRIX_DST["Osc1 Pitch"]
    assert a["MatrixAmount1"] == 0.6
    a = SETUPS["M2"].irr_apply(0.6)
    assert a["MatrixSrc1"] == qm.MATRIX_SRC["LFO 1"]
    assert a["MatrixDst1"] == qm.MATRIX_DST["Pitch"]
    a = SETUPS["M3"].irr_apply(0.6)
    assert a["MatrixDst1"] == qm.MATRIX_DST["Filter1 Cutoff"]
    a = SETUPS["M5"].irr_apply(0.6)
    assert a["MatrixDst21"] == qm.MATRIX_DST["WF2 Warp"]       # hard-wired slot 21
    assert a["Osc2Type"] == qm.OSC_TYPE["Waveform"]            # pulse context carried
    assert a["Osc2WaveformShape"] == qm.WF_SHAPE["Square"]
    assert a["Osc2Vol"] == 1.0
    a = SETUPS["M7"].irr_apply(0.6)
    assert a["MatrixSrc2"] == qm.MATRIX_SRC["LFO 1"]           # amp row lands at slot 2
    assert a["MatrixDst2"] == qm.MATRIX_DST["Volume"]
    a = SETUPS["M8"].irr_apply(0.9)
    assert a["MatrixSrc21"] == qm.MATRIX_SRC["Constant"]
    assert a["MatrixDst21"] == qm.MATRIX_DST["Filter1 Pan"]
    for rid, key in (("L7", "ChorusSpeed"), ("L8", "ReverbGain"),
                     ("L9", "FlangerSpeed"), ("L10", "DelayFeed")):
        assert key in SETUPS[rid].irr_apply(0.5), rid
    # the parameter under test is always in the verify list
    for rid, key in (("M1", "MatrixAmount1"), ("M2", "MatrixAmount1"),
                     ("M3", "MatrixAmount1"), ("M4", "Filter1EnvAmount"),
                     ("M5", "MatrixAmount21"), ("M6", "Osc1WaveformPW"),
                     ("M7", "MatrixAmount2"), ("M8", "MatrixAmount21"),
                     ("L7", "ChorusSpeed"), ("L8", "ReverbGain"),
                     ("L9", "FlangerSpeed"), ("L10", "DelayFeed")):
        assert any(k == key for k, _ in SETUPS[rid].verify(0.6)), rid


def test_m_fx_rows_carry_their_own_fx_state():
    for rid in ("L7", "L8", "L9", "L10"):
        assert SETUPS[rid].fx == "none", rid


def test_m8_is_stereo_and_pan_estimator():
    assert SETUPS["M8"].stereo is True
    rng = np.random.default_rng(1)
    L = rng.normal(0, 0.1, 4800)
    m = SETUPS["M8"].estimator(L, L * 0.5, L, L * 0.5)  # same balance both devices
    assert abs(m["bf"]) > 5.0 and abs(m["irr"] - m["bf"]) < 1e-9


def test_session4_keeps_raw_and_t_followups():
    for rid in ("M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "L7", "L8"):
        assert SETUPS[rid].keep_raw, rid          # session-2 lesson: save the audio
    for rid in ("T1", "T2", "T4", "T7", "T8", "T9"):   # estimator-open follow-ups
        assert SETUPS[rid].keep_raw, rid


def test_m123_irr_axes_reach_the_high_amount_region():
    for rid in ("M1", "M2", "M3"):
        assert min(ROWS[rid].irr_sweep) > 0.748, rid


def test_session4_seeds():
    # M1: MATRIX_PITCH_CAL as IR device-scale anchors; 1.0 stays fresh
    assert len(SEEDS["M1"]) == 7
    assert all(r["axis"] == "irr" and "MATRIX_PITCH_CAL" in r["provenance"]
               for r in SEEDS["M1"])
    assert 1.0 not in [r["value"] for r in SEEDS["M1"]]
    # M2: A8 direct table minus raw 127 (doc: trackers saturate there)
    assert len(SEEDS["M2"]) == 8
    assert 127.0 not in [r["value"] for r in SEEDS["M2"]]
    # M3: A9 direct table <= 103 (the confirmed region only)
    assert len(SEEDS["M3"]) == 6
    assert max(r["value"] for r in SEEDS["M3"]) == 103.0
    # L8: A3 reverb mix table
    assert [r["value"] for r in SEEDS["L8"]] == [0.0, 32.0, 64.0, 127.0]
    # M4/M5/M8: NO seeds - A10/A1/Test-E fail the spec's admission criteria
    # (unverified applies / a similarity metric, not a position quantity)
    assert not SEEDS.get("M4") and not SEEDS.get("M5") and not SEEDS.get("M8")

