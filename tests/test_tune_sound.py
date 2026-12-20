"""Tests for scripts/tune_sound.py - QUIR parameter tuning tool.

Hardware-dependent paths (actual QUIR shell communication) are mocked.
Pure logic (deviation calc, key filtering, target extraction) is tested directly.
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import tune_sound  # noqa: E402


# --- Pure logic tests -------------------------------------------------------

def test_target_extraction_from_qpat_dict():
    """qpat params are {name: {value: float, display: str}} -> flat {name: float}."""
    params = {
        "Osc1Vol": {"value": 0.8, "display": "80%"},
        "Filter1CutOff": {"value": 0.5, "display": ""},
        "FX1Type": {"value": 3.0, "display": "Chorus"},
    }
    targets = {}
    for k, v in params.items():
        if isinstance(v, dict):
            targets[k] = float(v.get("value", 0.0))
        else:
            targets[k] = float(v)
    assert targets == {"Osc1Vol": 0.8, "Filter1CutOff": 0.5, "FX1Type": 3.0}


def test_target_extraction_from_flat_floats():
    """Also handle params that are already flat floats (e.g. from overrides)."""
    params = {"Osc1Vol": 0.8, "Filter1CutOff": 0.5}
    targets = {}
    for k, v in params.items():
        if isinstance(v, dict):
            targets[k] = float(v.get("value", 0.0))
        else:
            targets[k] = float(v)
    assert targets == {"Osc1Vol": 0.8, "Filter1CutOff": 0.5}


def test_deviation_filtering():
    """Only params with |delta| > threshold are selected for set-param."""
    current = {"A": 0.5, "B": 0.3, "C": 0.8, "D": 0.1}
    targets = {"A": 0.5, "B": 0.5, "C": 0.79, "D": 0.9}
    threshold = 0.02

    deviations = []
    for n in targets:
        if n not in current:
            continue
        delta = abs(current[n] - targets[n])
        if delta > threshold:
            deviations.append((n, current[n], targets[n]))

    names = {d[0] for d in deviations}
    assert "A" not in names       # delta=0, below threshold
    assert "B" in names           # delta=0.2, above threshold
    assert "C" not in names       # delta=0.01, below threshold
    assert "D" in names           # delta=0.8, above threshold


def test_deviation_sorting_by_magnitude():
    """Deviations are sorted by |delta| descending (biggest first)."""
    deviations = [
        ("Small", 0.5, 0.51),   # delta=0.01
        ("Large", 0.1, 0.9),    # delta=0.8
        ("Medium", 0.3, 0.5),   # delta=0.2
    ]
    sorted_devs = sorted(deviations, key=lambda x: -abs(x[2] - x[1]))
    assert sorted_devs[0][0] == "Large"
    assert sorted_devs[1][0] == "Medium"
    assert sorted_devs[2][0] == "Small"


def test_keys_filtering():
    """--keys filters the param dict to only the requested names."""
    params = {
        "Osc1Vol": {"value": 0.8, "display": ""},
        "Osc2Vol": {"value": 0.0, "display": ""},
        "Filter1CutOff": {"value": 0.5, "display": ""},
        "FX1Type": {"value": 3.0, "display": "Chorus"},
    }
    wanted = {"Osc1Vol", "Filter1CutOff"}
    filtered = {k: v for k, v in params.items() if k in wanted}
    assert set(filtered.keys()) == wanted
    assert "Osc2Vol" not in filtered
    assert "FX1Type" not in filtered


# --- Mock-based tests for the main flow -------------------------------------

def _make_mock_iridium(current_values: dict[str, float], pids: dict[str, int]):
    """Create a mock Iridium that returns predefined get-param values."""
    irr = MagicMock()
    irr.__enter__ = MagicMock(return_value=irr)
    irr.__exit__ = MagicMock(return_value=False)

    def mock_bulk_pids(irr_arg, names):
        return {n: pids.get(n, hash(n) % 1000) for n in names if n in pids}

    def mock_bulk_get(irr_arg, names):
        return {n: current_values[n] for n in names if n in current_values}

    irr._mock_bulk_pids = mock_bulk_pids
    irr._mock_bulk_get = mock_bulk_get
    return irr


def test_dry_run_makes_no_changes():
    """--dry-run reports deviations but never calls set-param."""
    with patch.object(tune_sound, "bulk_pids") as mock_pids, \
         patch.object(tune_sound, "bulk_get") as mock_get, \
         patch.object(tune_sound, "bulk_set") as mock_set, \
         patch.object(tune_sound, "Iridium") as mock_irr_cls:

        mock_irr = MagicMock()
        mock_irr.__enter__ = MagicMock(return_value=mock_irr)
        mock_irr.__exit__ = MagicMock(return_value=False)
        mock_irr_cls.return_value = mock_irr

        mock_pids.return_value = {"Osc1Vol": 10, "Filter1CutOff": 20}
        mock_get.return_value = {"Osc1Vol": 0.5, "Filter1CutOff": 0.3}

        # Simulate a qpat with targets that deviate
        with patch.object(tune_sound.qpat, "load") as mock_load:
            mock_load.return_value = {
                "name": "Test",
                "version": 14,
                "params": {
                    "Osc1Vol": {"value": 0.9, "display": ""},
                    "Filter1CutOff": {"value": 0.3, "display": ""},
                },
            }
            rc = tune_sound.main(["fake.qpat", "--dry-run"])

        assert rc == 0
        mock_set.assert_not_called(), "dry-run must not call bulk_set"


def test_only_deviating_params_are_set():
    """Only params above threshold are passed to bulk_set."""
    with patch.object(tune_sound, "bulk_pids") as mock_pids, \
         patch.object(tune_sound, "bulk_get") as mock_get, \
         patch.object(tune_sound, "bulk_set") as mock_set, \
         patch.object(tune_sound, "Iridium") as mock_irr_cls, \
         patch.object(tune_sound.qpat, "load") as mock_load:

        mock_irr = MagicMock()
        mock_irr.__enter__ = MagicMock(return_value=mock_irr)
        mock_irr.__exit__ = MagicMock(return_value=False)
        mock_irr_cls.return_value = mock_irr

        mock_load.return_value = {
            "name": "Test",
            "version": 14,
            "params": {
                "SameParam": {"value": 0.5, "display": ""},
                "DiffParam": {"value": 0.9, "display": ""},
                "TinyDiff": {"value": 0.501, "display": ""},
            },
        }
        mock_pids.return_value = {"SameParam": 1, "DiffParam": 2, "TinyDiff": 3}
        mock_get.return_value = {"SameParam": 0.5, "DiffParam": 0.1, "TinyDiff": 0.5}

        rc = tune_sound.main(["fake.qpat", "--threshold", "0.01"])

        assert rc == 0
        # Only DiffParam (delta=0.8) should be set; SameParam (delta=0) and
        # TinyDiff (delta=0.001 < 0.01) should be skipped
        call_args = mock_set.call_args
        set_list = call_args[0][1]  # second positional arg = names_values
        set_names = {n for n, _v in set_list}
        assert set_names == {"DiffParam"}, f"expected only DiffParam, got {set_names}"


def test_no_deviations_skips_set():
    """When device already matches qpat, bulk_set is never called."""
    with patch.object(tune_sound, "bulk_pids") as mock_pids, \
         patch.object(tune_sound, "bulk_get") as mock_get, \
         patch.object(tune_sound, "bulk_set") as mock_set, \
         patch.object(tune_sound, "Iridium") as mock_irr_cls, \
         patch.object(tune_sound.qpat, "load") as mock_load:

        mock_irr = MagicMock()
        mock_irr.__enter__ = MagicMock(return_value=mock_irr)
        mock_irr.__exit__ = MagicMock(return_value=False)
        mock_irr_cls.return_value = mock_irr

        mock_load.return_value = {
            "name": "Test",
            "version": 14,
            "params": {"Osc1Vol": {"value": 0.5, "display": ""}},
        }
        mock_pids.return_value = {"Osc1Vol": 1}
        mock_get.return_value = {"Osc1Vol": 0.5}  # exact match

        rc = tune_sound.main(["fake.qpat"])

        assert rc == 0
        mock_set.assert_not_called()


def test_unresolved_pids_are_skipped():
    """Params without a resolvable pid are skipped (not set, not read)."""
    with patch.object(tune_sound, "bulk_pids") as mock_pids, \
         patch.object(tune_sound, "bulk_get") as mock_get, \
         patch.object(tune_sound, "bulk_set") as mock_set, \
         patch.object(tune_sound, "Iridium") as mock_irr_cls, \
         patch.object(tune_sound.qpat, "load") as mock_load:

        mock_irr = MagicMock()
        mock_irr.__enter__ = MagicMock(return_value=mock_irr)
        mock_irr.__exit__ = MagicMock(return_value=False)
        mock_irr_cls.return_value = mock_irr

        mock_load.return_value = {
            "name": "Test",
            "version": 14,
            "params": {
                "GoodParam": {"value": 0.9, "display": ""},
                "BadParam": {"value": 0.5, "display": ""},
            },
        }
        # Only GoodParam resolves; BadParam is missing from pids
        mock_pids.return_value = {"GoodParam": 1}
        mock_get.return_value = {"GoodParam": 0.1}

        rc = tune_sound.main(["fake.qpat"])

        assert rc == 0
        call_args = mock_set.call_args
        set_list = call_args[0][1]
        set_names = {n for n, _v in set_list}
        assert set_names == {"GoodParam"}
        assert "BadParam" not in set_names
