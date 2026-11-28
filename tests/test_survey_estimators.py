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


# ---- session 4: param-survey estimator smoke tests (2026-11-28) ------------

def _delay_tail(sr, sp_s: float, decay_db: float):
    """Held note, then contiguous feedback-delay repeats (the realistic tail:
    delay time < note length -> repeats are a dB staircase)."""
    import numpy as np
    n = int(sr * 6)
    t = np.arange(n) / sr
    y = np.zeros(n)
    i_off = int(1.2 * sr)
    y[:i_off] = (0.6 + 0.4 * np.sin(2 * np.pi * 261.63 * t))[:i_off]
    for k in range(1, 12):
        i0 = i_off + int((k - 1) * sp_s * sr)
        seg = y[i_off - int(sp_s * sr):i_off]
        if i0 + len(seg) <= n:
            y[i0:i0 + len(seg)] += seg * 10 ** (-decay_db * k / 20)
    return y


def test_echo_decay_staircase_recovers_feedback():
    import numpy as np
    import param_survey as ps
    sr = 48000
    m = ps._est_echo_decay(_delay_tail(sr, 0.3, 2.0), _delay_tail(sr, 0.3, 4.0))
    assert abs(m["bf"] - 2.0) < 0.3 and abs(m["irr"] - 4.0) < 0.3


def test_echo_decay_discrete_bursts_recovers_feedback():
    import numpy as np
    import param_survey as ps
    sr = 48000
    n = int(sr * 6)
    t = np.arange(n) / sr
    def bursts(sp_s, decay_db):
        y = np.zeros(n)
        i_off = int(1.2 * sr)
        y[:i_off] = (0.6 + 0.4 * np.sin(2 * np.pi * 261.63 * t))[:i_off]
        seg = y[i_off - int(0.05 * sr):i_off]
        for k in range(1, 30):
            i0 = i_off + int((k - 1) * sp_s * sr)
            if i0 + len(seg) > n:
                break
            y[i0:i0 + len(seg)] += seg * 10 ** (-decay_db * k / 20)
        return y
    m = ps._est_echo_decay(bursts(0.25, 3.0), bursts(0.25, 5.0))
    assert abs(m["bf"] - 3.0) < 0.5 and abs(m["irr"] - 5.0) < 0.5


def test_echo_decay_flat_tail_is_nan():
    import numpy as np
    import param_survey as ps
    x = 0.2 * np.sin(2 * np.pi * 261.63 * np.arange(48000 * 6) / 48000)
    m = ps._est_echo_decay(x, x)
    assert m["bf"] != m["bf"] and m["irr"] != m["irr"]     # nan, not 0.0


def test_fx_rate_locks_each_device_to_its_own_rate():
    import numpy as np
    import param_survey as ps
    sr = 48000
    t = np.arange(int(sr * 6)) / sr
    sine = 0.2 * np.sin(2 * np.pi * 261.63 * t)
    bf = sine * (0.5 + 0.4 * np.sin(2 * np.pi * 2.0 * t))
    irr = sine * (0.5 + 0.4 * np.sin(2 * np.pi * 1.0 * t))
    m = ps._est_fx_rate(bf, irr)
    assert abs(m["bf"] - 2.0) < 0.1 and abs(m["irr"] - 1.0) < 0.1


def test_reverb_tail_level_and_slope():
    import numpy as np
    import param_survey as ps
    sr = 48000
    n = int(sr * 6)
    rng = np.random.default_rng(3)
    def prog(lvl, slope):
        env = np.zeros(n)
        i_off = int(1.2 * sr)
        env[:i_off] = 0.5
        tt = np.arange(n - i_off) / sr
        env[i_off:] = 10 ** ((lvl + slope * tt) / 20) * 0.5
        return env * (1 + rng.normal(0, 0.01, n)) * (0.6 + 0.4 * np.sin(2 * np.pi * 261.63 * np.arange(n) / sr))
    m = ps._est_reverb_tail(prog(-20, -3), prog(-30, -6))
    assert m["bf"] < 0 and m["irr"] < 0        # tails measured below held
    assert m["bf"] > m["irr"]                  # -20 dB tail louder than -30 dB
    assert abs(m["bf_slope"] - (-3.0)) < 0.3
    assert abs(m["irr_slope"] - (-6.0)) < 0.3
