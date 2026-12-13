"""Regression tests for the param-survey anchor curves shipped in 0.7.0.

Source: CALIBRATE.md §2 master table + journal consolidated per-row reference
(docs/research/PARAM-SURVEY-2026-11-28.md); fix queue TODO_MEASURE.md §0 items 1-7.
Every anchor point of the proposals is frozen here.
"""

import pytest

from bloridium import blofeld_dump as bd, qpat_map as qm, workflow

REPO = __import__("pathlib").Path(__file__).resolve().parent.parent
DUMP = "dumps/blofeld_sndd_A043_20261108_135516.bin"


def _parsed(param_fixes=None, sdata_fixes=None):
    parsed = bd.parse_sndd(workflow.load_sndd_file(REPO / DUMP))
    parsed["params"].update(param_fixes or {})
    if sdata_fixes:
        sd = bytearray(parsed["sdata"])
        for i, v in sdata_fixes.items():
            sd[i] = v
        parsed["sdata"] = bytes(sd)
    return parsed


# --- T6: LFO free speed Hz bridge (IR was 2-4x too slow under norm()) ---
# raw 50/60 re-anchored 2026-12-06 (ab_slots_followup, device-vs-Blofeld on
# full sounds: raw 50 -> bf 5.29 Hz, raw 58 -> bf 9.63 Hz; the old line was
# ~11-16% too slow above raw 40 and ~18% too fast at raw 35-36)

@pytest.mark.parametrize("raw,expected", [(20, 0.247), (30, 0.316), (35, 0.334),
                                         (40, 0.396), (50, 0.481), (58, 0.555),
                                         (60, 0.574)])
def test_t6_lfo_speed_anchors(raw, expected):
    assert qm.lfo_speed_norm(raw) == pytest.approx(expected, abs=1e-9)


def test_t6_lfo_speed_edges():
    assert qm.lfo_speed_norm(0) == pytest.approx(0.247)        # clamped at slowest measured
    assert qm.lfo_speed_norm(10) == pytest.approx(0.247)
    assert qm.lfo_speed_norm(127) == pytest.approx(1.0)        # extrapolated, clamped
    assert qm.lfo_speed_norm(60) < qm.lfo_speed_norm(80) < 1.0  # monotone up
    # steeper than the old norm() (the 2-4x factor is in the Hz domain)
    assert qm.lfo_speed_norm(40) > 40 / 127


def test_t6_free_speed_wired_not_sync():
    parsed = _parsed({"LFO 1 Clocked": 0}, {161: 40})   # LFO1 Speed raw = 40, free
    ov, _ = qm.blofeld_to_qpat_params(parsed)
    assert ov["Lfo1Speed"][0] == pytest.approx(0.396)
    parsed = _parsed({"LFO 1 Clocked": 1}, {161: 40})   # clocked: unchanged (T8 open)
    ov, _ = qm.blofeld_to_qpat_params(parsed)
    assert ov["Lfo1Speed"][0] == pytest.approx(40 / 127)


# --- L2: MainVolume (IR scale ~2x compressive) ---

@pytest.mark.parametrize("raw,expected", [(0, 0.0), (32, 0.338), (64, 0.463),
                                          (96, 0.562), (127, 0.649)])
def test_l2_mainvolume_anchors(raw, expected):
    assert qm.main_volume_norm(raw) == pytest.approx(expected, abs=1e-9)


def test_l2_mainvolume_wired():
    ov, _ = qm.blofeld_to_qpat_params(_parsed({"Amplifier Volume": 64}))
    assert ov["MainVolume"][0] == pytest.approx(0.463)


# --- T3: AmpEnv Release (IR ~2x too fast) ---

@pytest.mark.parametrize("raw,expected", [(0, 0.29), (32, 0.31), (64, 0.50)])
def test_t3_release_anchors(raw, expected):
    assert qm.amp_release_norm(raw) == pytest.approx(expected, abs=1e-9)


def test_t3_release_tail_extrapolated_not_clamped():
    # 96/127 unmeasured (capture window) -> tail lengthens instead of clamping
    assert qm.amp_release_norm(96) > 0.50
    assert qm.amp_release_norm(127) <= 1.0
    assert qm.amp_release_norm(127) > qm.amp_release_norm(64)


def test_t3_release_wired_amp_only():
    ov, _ = qm.blofeld_to_qpat_params(_parsed({"Amplifier Envelope Release": 64}))
    assert ov["AmpEnvRelease"][0] == pytest.approx(0.50)
    # filter env release stays norm() (T4 open)
    ov, _ = qm.blofeld_to_qpat_params(_parsed({"Filter Envelope Release": 64}))
    assert ov["Filter1EnvRelease"][0] == pytest.approx(64 / 127)


# --- F5: resonance low-end boost, plateau, self-osc preserved ---

@pytest.mark.parametrize("raw,expected", [(0, 0.263), (32, 0.50), (64, 0.717)])
def test_f5_reso_anchors(raw, expected):
    assert qm.blofeld_reso_norm(raw) == pytest.approx(expected, abs=1e-9)


def test_f5_reso_plateau_and_self_osc():
    assert qm.blofeld_reso_norm(80) == pytest.approx(0.72, abs=0.01)   # plateau from ~80
    assert qm.blofeld_reso_norm(112) == pytest.approx(0.72, abs=1e-9)
    assert qm.blofeld_reso_norm(113) == 1.0    # self-oscillation threshold kept
    assert qm.blofeld_reso_norm(127) == 1.0
    # low end boosted vs the old raw/113
    assert qm.blofeld_reso_norm(32) > 32 / 113


def test_f5_reso_wired():
    ov, _ = qm.blofeld_to_qpat_params(_parsed({"Filter 1 Resonance": 32,
                                              "Filter 2 Resonance": 32}))
    assert ov["Filter1Reso"][0] == pytest.approx(0.50)
    assert ov["Filter2Reso"][0] == pytest.approx(0.50)


# --- F7: unisono detune low-boost, joint Detune+Spread ---

@pytest.mark.parametrize("raw,expected", [(0, 0.10), (16, 0.36), (32, 0.54),
                                          (64, 0.76), (127, 1.0)])
def test_f7_unison_detune_anchors(raw, expected):
    assert qm.unison_detune_norm(raw) == pytest.approx(expected, abs=1e-9)


def test_f7_wired_detune_and_spread():
    parsed = _parsed({"Unisono Detune": 32, "Allocation/Unisono": 0x20})  # 3 voices
    parsed["params"]["Osc 1 Shape"] = "Saw"
    ov, _ = qm.blofeld_to_qpat_params(parsed)
    assert ov["UnisonoDetune"][0] == pytest.approx(0.54)
    assert ov["Osc1WaveformSpread"][0] == pytest.approx(0.54)


# --- M1: amt_bipolar calibrated divisor (was /254, compressed 3-10x) ---

@pytest.mark.parametrize("raw,expected", [(64, 0.5), (77, 0.512), (90, 0.614),
                                          (103, 0.882), (116, 1.0), (127, 1.0)])
def test_m1_amt_bipolar_upper_anchors(raw, expected):
    assert qm.amt_bipolar(raw) == pytest.approx(expected, abs=1e-9)


def test_m1_amt_bipolar_mirrored_and_neutral():
    assert qm.amt_bipolar(64) == pytest.approx(0.5)
    assert qm.amt_bipolar(0) == pytest.approx(0.0)                 # mirror of 127
    assert qm.amt_bipolar(51) == pytest.approx(1.0 - 0.512)         # mirror of 77
    assert qm.amt_bipolar(104) == pytest.approx(0.89, abs=0.01)     # M2 proposal ~0.9
    # steeper than the old /254 in the upper range
    assert qm.amt_bipolar(103) > 0.5 + (103 - 64) / 254.0


def test_m1_matrix_amount_wired():
    parsed = _parsed({"Modulation 1 Source": "LFO 1", "Modulation 1 Destination": "O1 Pitch",
                      "Modulation 1 Amount": 103})
    ov, _ = qm.blofeld_to_qpat_params(parsed)
    assert ov["MatrixAmount1"][0] == pytest.approx(0.882)


# --- L8: ReverbTime x1.3 (IR decay ~30 % faster) ---

def test_l8_reverb_time_factor():
    parsed = _parsed({"Effect 2 Type": "Reverb", "Effect 2 Parameter 3": 100})
    ov, _ = qm.blofeld_to_qpat_params(parsed)
    assert ov["ReverbTime"][0] == pytest.approx(min(1.0, 1.3 * 100 / 127))
    parsed = _parsed({"Effect 2 Type": "Reverb", "Effect 2 Parameter 3": 127})
    ov, _ = qm.blofeld_to_qpat_params(parsed)
    assert ov["ReverbTime"][0] == pytest.approx(1.0)     # clamped
