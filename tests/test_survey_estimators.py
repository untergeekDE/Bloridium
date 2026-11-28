"""Param survey Task 2: synthetic-signal tests for the new _measure estimators."""

import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
for p in (REPO, REPO / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import _measure as M  # noqa: E402


def _sine(f: float, dur: float, sr: int, amp: float = 0.5) -> np.ndarray:
    t = np.arange(int(dur * sr)) / sr
    return amp * np.sin(2 * np.pi * f * t)


def test_thd_db_of_sine_with_5pct_third_harmonic():
    sr = M.SR
    x = _sine(1000.0, 0.5, sr) + 0.05 * _sine(3000.0, 0.5, sr)
    assert abs(M.thd_db(x, 1000.0, sr=sr) - 20 * np.log10(0.05)) <= 1.0


def test_thd_db_of_pure_sine_is_below_minus_45_db():
    sr = M.SR
    x = _sine(1000.0, 0.5, sr)
    assert M.thd_db(x, 1000.0, sr=sr) < -45.0


def test_release_time_s_from_known_noteoff():
    sr = M.SR
    tau, t_off, dur = 0.05, 0.5, 1.0
    t = np.arange(int(dur * sr)) / sr
    env = np.where(t < t_off, 1.0, np.exp(-(t - t_off) / tau))
    x = 0.5 * env * np.sin(2 * np.pi * 440.0 * t)
    expected = (60 - 20) / 20 / np.log10(np.e) * tau      # 4.605 * tau
    got = M.release_time_s(x, t_off, sr=sr)
    assert abs(got - expected) <= 0.05 * expected


def test_echo_spacing_pulse_train():
    sr = M.SR
    spacing = 0.35
    x = np.zeros(int(1.6 * sr))
    burst_len = int(0.02 * sr)
    burst = 0.5 * np.exp(-np.arange(burst_len) / (0.005 * sr)) \
        * np.sin(2 * np.pi * 1000.0 * np.arange(burst_len) / sr)
    for i in range(4):
        s = int(i * spacing * sr)
        x[s:s + burst_len] += burst
    assert abs(M.echo_spacing_s(x, sr=sr) - spacing) <= 0.01


def test_echo_spacing_silent_returns_none():
    sr = M.SR
    assert M.echo_spacing_s(np.zeros(int(1.0 * sr)), sr=sr) is None


def test_am_rate_5hz():
    sr = M.SR
    t = np.arange(int(2.0 * sr)) / sr
    x = (1.0 + 0.5 * np.sin(2 * np.pi * 5.0 * t)) * np.sin(2 * np.pi * 1000.0 * t)
    assert abs(M.am_rate_hz(x, sr=sr) - 5.0) <= 0.1


def test_band_level_separates_bands():
    sr = M.SR
    x = _sine(440.0, 1.0, sr)
    assert M.band_level_db(x, 400, 500, sr=sr) > M.band_level_db(x, 100, 200, sr=sr) + 20
