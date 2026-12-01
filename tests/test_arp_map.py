"""Arpeggiator mapping Phase 1 (release 0.7.0): TODO.md §2 + design
`docs/research/ARPEGGIATOR-DESIGN-2026-11-28.md`.

Blofeld SDATA 311..358 -> Iridium arp keys via `qpat_map.arp_overrides`,
integrated in `blofeld_to_qpat_params`. P4: every arp enum key is written on
every conversion, even for arp-off sounds (stale v8 template enums).
"""

import pytest

from bloridium import blofeld_dump as bd, qpat_map, workflow

REPO = __import__("pathlib").Path(__file__).resolve().parent.parent
DUMP = "dumps/blofeld_sndd_A043_20261108_135516.bin"

ARP_ENUM_KEYS = ["ArpOn", "PlayerMode", "Latch", "ArpAlgo", "ArpOct", "ArpSortOrder",
                 "ArpVeloMode", "ArpStepLength", "ArpPattern", "ArpReset", "ArpSwing"]


def _sndd(bb, nn, sdata, chk):
    # mido-style body (no F0/F7): 3E 13 DEV 10 BB NN SDATA... CHK
    return bytes([0x3E, 0x13, 0x00, 0x10, bb, nn]) + bytes(sdata) + bytes([chk])


def _parsed(sdata_fixes=None):
    """A043 dump with SDATA bytes patched (params re-derived, labels included)."""
    base = bd.parse_sndd(workflow.load_sndd_file(REPO / DUMP))
    sd = bytearray(base["sdata"])
    for i, v in (sdata_fixes or {}).items():
        sd[i] = v
    return bd.parse_sndd(_sndd(base["bb"], base["nn"], sd, base["chk"]))


def test_p4_all_arp_enum_keys_written_even_when_arp_off():
    parsed = _parsed({311: 0})
    ov, _un = qpat_map.blofeld_to_qpat_params(parsed)
    for key in ARP_ENUM_KEYS:
        assert key in ov, key
    assert ov["PlayerMode"][0] == 1.0          # 'Arp' - template 0 reads 'Off' at runtime
    assert ov["PlayerMode"][1] == "Arp"
    assert ov["ArpOn"][0] == 0.0
    assert ov["Latch"][0] == 0.0


def test_enable_block_per_mode():
    # SDATA 311: 0 off, 1 on, 2 One Shot, 3 Hold (spec §3.1)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 0}))
    assert (ov["ArpOn"][0], ov["PlayerMode"][0], ov["Latch"][0]) == (0.0, 1.0, 0.0)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 1}))
    assert (ov["ArpOn"][0], ov["PlayerMode"][0], ov["Latch"][0]) == (1.0, 1.0, 0.0)
    assert not any("One Shot" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 2}))
    assert (ov["ArpOn"][0], ov["PlayerMode"][0], ov["Latch"][0]) == (1.0, 1.0, 0.0)
    assert any("One Shot" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 3}))
    assert (ov["ArpOn"][0], ov["PlayerMode"][0], ov["Latch"][0]) == (1.0, 1.0, 1.0)


def test_direction_bridge():
    # 317: 0 Up -> 0, 1 Down -> 1, 2 Alt Up -> 2 'Up^Down', 3 Alt Down -> 4 'DownvUp'
    # (ARP-M5 may switch Alt to 3/5 if the boundary note repeats)
    for raw, val in ((0, 0.0), (1, 1.0), (2, 2.0), (3, 4.0)):
        ov, _ = qpat_map.blofeld_to_qpat_params(_parsed({317: raw}))
        assert ov["ArpAlgo"][0] == val, raw


def test_octave_identity_and_clamp():
    for raw, val in ((0, 0.0), (3, 3.0)):
        ov, un = qpat_map.blofeld_to_qpat_params(_parsed({316: raw}))
        assert ov["ArpOct"][0] == val
        assert not any("Octave" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({316: 9}))   # 10 oct -> clamp
    assert ov["ArpOct"][0] == 3.0
    assert any("clamped to 4 oct" in u for u in un)


def test_sort_order_identity():
    for i, label in enumerate(bd.ARP_SORT):
        ov, _ = qpat_map.blofeld_to_qpat_params(_parsed({318: i}))
        assert ov["ArpSortOrder"][0] == float(i), label


def test_velocity_identity_and_fixed_velocity_note():
    for i, label in enumerate(bd.ARP_VEL[:3]):        # Each/First/Last Note
        ov, un = qpat_map.blofeld_to_qpat_params(_parsed({319: i}))
        assert ov["ArpVeloMode"][0] == float(i)
        assert not any("Velocity" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({319: 4}))    # fix 64
    assert ov["ArpVeloMode"][0] == 0.0
    assert any("fix 64" in u and "not representable" in u for u in un)


def test_step_length_verified_indices_exact():
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({314: 8}))    # ARP_CLOCKS[8] = 1/8
    assert ov["ArpStepLength"][0] == 7.0
    assert ov["ArpStepLength"][1] == "1/8"
    assert not any("Clock" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({314: 5}))    # ARP_CLOCKS[5] = 1/16
    assert ov["ArpStepLength"][0] == 10.0
    assert not any("Clock" in u for u in un)


def test_step_length_unverified_clock_nearest_anchor_plus_note():
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({314: 11}))   # 1/4 -> nearest 1/8
    assert ov["ArpStepLength"][0] == 7.0
    assert any("nearest verified anchor" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({314: 0}))    # 1/96 -> clamp to 1/16
    assert ov["ArpStepLength"][0] == 10.0
    assert any("nearest verified anchor" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({314: 42}))   # 64 bars -> clamp to 1/8
    assert ov["ArpStepLength"][0] == 7.0
    assert any("nearest verified anchor" in u for u in un)


def test_clock_beats_parsing():
    assert qpat_map._clock_beats("1/16") == pytest.approx(0.25)
    assert qpat_map._clock_beats("1/8") == pytest.approx(0.5)
    assert qpat_map._clock_beats("1/4") == pytest.approx(1.0)
    assert qpat_map._clock_beats("1/16T") == pytest.approx(1 / 6)
    assert qpat_map._clock_beats("1/8.") == pytest.approx(0.75)
    assert qpat_map._clock_beats("1 bar") == pytest.approx(4.0)
    assert qpat_map._clock_beats("2.5 bars") == pytest.approx(10.0)


def test_gate_not_written_in_phase1_but_noted_when_arp_on():
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 1, 315: 20}))
    assert "ArpGate" not in ov                      # Phase 1 leaves the template value
    assert any("Arpeggiator Length raw 20" in u and "ARP-M4" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 0, 315: 20}))
    assert not any("Arpeggiator Length" in u for u in un)


def test_tempo_not_converted_noted_when_arp_on():
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 1, 326: 100}))
    assert "TimeBpm" not in ov
    assert any("Arpeggiator Tempo raw 100" in u for u in un)
    _ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 0, 326: 100}))
    assert not any("Tempo" in u for u in un)


def test_pattern_off_maps_to_1_others_note():
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({312: 0}))
    assert ov["ArpPattern"][0] == 0.0
    assert not any("Pattern" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({312: 5}))
    assert ov["ArpPattern"][0] == 0.0
    assert any("Arpeggiator Pattern 5" in u and "ARP-M6" in u for u in un)


def test_ptn_reset_and_length_to_arp_reset():
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({322: 0, 323: 7}))
    assert ov["ArpReset"][0] == 0.0
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({322: 1, 323: 7}))
    assert ov["ArpReset"][0] == 7.0                  # raw 7 = Ptn Length 8 = limit 8
    assert ov["ArpReset"][1] == "Limit 8"
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({322: 1, 323: 0}))
    assert ov["ArpReset"][0] == 0.0                  # Ptn Length 1 -> Off + note
    assert any("Ptn Length 1" in u for u in un)


def test_swing_neutral_with_note_when_timing_factor_set():
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({320: 0}))
    assert ov["ArpSwing"][0] == 0.5
    assert not any("Timing Factor" in u for u in un)
    ov, un = qpat_map.blofeld_to_qpat_params(_parsed({320: 90}))
    assert ov["ArpSwing"][0] == 0.5
    assert any("Timing Factor 90" in u for u in un)


def test_step_bytes_single_grouped_note():
    # arp off + all 32 step bytes 0 -> no note (signal, not noise)
    zero_steps = {i: 0 for i in range(327, 359)}
    _ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 0, **zero_steps}))
    assert not any("step bytes" in u for u in un)
    # arp on -> exactly one grouped note
    _ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 1}))
    assert sum("step bytes" in u for u in un) == 1
    # arp off but a step byte set -> note
    _ov, un = qpat_map.blofeld_to_qpat_params(_parsed({311: 0, 327: 5}))
    assert sum("step bytes" in u for u in un) == 1


def test_no_bare_arp_param_names_left_in_unmapped():
    parsed = _parsed({311: 1, 312: 3, 314: 11, 315: 20, 316: 9, 317: 2, 319: 5,
                      320: 90, 322: 1, 323: 4, 326: 100, 327: 0x55})
    _ov, un = qpat_map.blofeld_to_qpat_params(parsed)
    arp_names = {k for k in parsed["params"] if k.startswith("Arp")}
    assert not (arp_names & set(un))     # old behavior dumped bare names; now: notes
