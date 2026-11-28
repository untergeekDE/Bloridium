"""Internal measurement helpers: verified Blofeld load + stereo/descriptor features.

Block 0 of the measurement plan: every SNDD dump is read back from the edit buffer
and byte-compared before it is used for a measurement.
"""
from __future__ import annotations

import time

import numpy as np

from bloridium import audio, blofeld_dump as bd, waldorf

SR = audio.SAMPLERATE
NOTE_HZ = 261.63  # C4


def load_sndd_actual(bl, sdata: bytes, retries: int = 3, wait: float = 0.35):
    """Send SNDD and return the SDATA the device actually holds (or None).

    The Blofeld normalises out-of-range values (e.g. Osc 3 Shape 18 -> 1), so a
    byte-identical readback is not always possible. Callers measure the *actual*
    state and record the effective value.
    """
    sdata = bytes(sdata)
    body = [0x3E, 0x13, 0x00, 0x10, 0x7F, 0x00, *sdata]
    body.append(bd.checksum(sdata))
    for _attempt in range(retries + 1):
        if bl.inp:
            while bl.inp.poll() is not None:
                pass
        bl.send_sysex(body)
        time.sleep(wait)
        bl.send_sysex(bd.build_sndr(0x7F, 0x00))
        deadline = time.time() + 2.0
        while time.time() < deadline:
            m = bl.inp.poll() if bl.inp else None
            if m is None:
                time.sleep(0.005)
                continue
            if m.type != "sysex":
                continue
            if waldorf.parse_sysex(m.data).get("cmd") != 0x10:
                continue
            return bd.parse_sndd(bytes([0xF0, *m.data, 0xF7]))["sdata"]
    return None


def load_sndd_verified(bl, sdata: bytes, retries: int = 2, wait: float = 0.35) -> bool:
    """Send SNDD to the edit buffer and verify it by reading the buffer back."""
    sdata = bytes(sdata)
    body = [0x3E, 0x13, 0x00, 0x10, 0x7F, 0x00, *sdata]
    body.append(bd.checksum(sdata))
    for _attempt in range(retries + 1):
        if bl.inp:
            while bl.inp.poll() is not None:
                pass
        bl.send_sysex(body)
        time.sleep(wait)
        bl.send_sysex(bd.build_sndr(0x7F, 0x00))
        deadline = time.time() + 2.0
        while time.time() < deadline:
            m = bl.inp.poll() if bl.inp else None
            if m is None:
                time.sleep(0.005)
                continue
            if m.type != "sysex":
                continue
            if waldorf.parse_sysex(m.data).get("cmd") != 0x10:
                continue
            got = bd.parse_sndd(bytes([0xF0, *m.data, 0xF7]))
            if got["sdata"] == sdata:
                return True
            break
    return False


def capture(bl, irr, note: int = 60, vel: int = 100, dur: float = 2.0,
            pre: float = 0.35) -> np.ndarray:
    """Play the same note on both synths, return all 20 channels."""
    for ch in range(16):
        bl.control_change(123, 0, channel=ch)
        bl.control_change(7, 127, channel=ch)
    irr.silence_part()
    time.sleep(0.05)
    bl.note_on(note=note, velocity=vel)
    irr.note_on(note=note, velocity=vel)
    try:
        time.sleep(pre)
        data = audio.record(duration=dur, channels=None)
    finally:
        bl.note_off(note=note)
        irr.note_off(note=note)
    return data


# ---- descriptors ---------------------------------------------------------

_BANDS = [(60, 180), (180, 500), (500, 1200), (1200, 2600), (2600, 5500), (5500, 12000)]


def _bands_db(x: np.ndarray) -> np.ndarray:
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / SR)
    e = np.array([np.sqrt(np.sum(X[(f >= lo) & (f < hi)] ** 2)) for lo, hi in _BANDS])
    e = 20 * np.log10(e + 1e-12)
    return e - np.median(e)


def desc(x: np.ndarray) -> np.ndarray:
    """Compact, phase-insensitive descriptor: centroid, level, 6 relative bands."""
    x = np.asarray(x, dtype=np.float64)
    X = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / SR)
    cen = float((f * X).sum() / max(X.sum(), 1e-12))
    rms = float(np.sqrt(np.mean(x ** 2)))
    return np.concatenate([[np.log2(max(cen, 10) / 1000.0), 20 * np.log10(max(rms, 1e-9)) / 10],
                           _bands_db(x) / 10])


def pan_desc(L: np.ndarray, R: np.ndarray) -> np.ndarray:
    """Stereo descriptor: static balance, temporal pan movement, L/R timbre, level."""
    L = np.asarray(L, dtype=np.float64)
    R = np.asarray(R, dtype=np.float64)
    rl, rr = np.sqrt(np.mean(L ** 2)), np.sqrt(np.mean(R ** 2))
    pan_db = 20 * np.log10(max(rl, 1e-9) / max(rr, 1e-9))
    # temporal pan movement in 50 ms frames (auto-pan)
    n = min(len(L), len(R))
    fr = 2400
    series = []
    for i in range(0, n - fr, fr):
        a = np.sqrt(np.mean(L[i:i + fr] ** 2))
        b = np.sqrt(np.mean(R[i:i + fr] ** 2))
        series.append(20 * np.log10(max(a, 1e-9) / max(b, 1e-9)))
    pan_std = float(np.std(series)) if series else 0.0
    XL = np.abs(np.fft.rfft(L * np.hanning(len(L))))
    XR = np.abs(np.fft.rfft(R * np.hanning(len(R))))
    f = np.fft.rfftfreq(len(L), 1 / SR)
    cenL = float((f * XL).sum() / max(XL.sum(), 1e-12))
    cenR = float((f * XR).sum() / max(XR.sum(), 1e-12))
    lvl = 20 * np.log10(max(np.sqrt(np.mean(((L + R) / 2) ** 2)), 1e-9))
    return np.array([pan_db / 10, pan_std / 5,
                     np.log2(max(cenL, 10) / 1000), np.log2(max(cenR, 10) / 1000),
                     lvl / 10])


def classify(db, di, thr=2.0):
    mb, mi = float(np.linalg.norm(db)), float(np.linalg.norm(di))
    if mb < thr and mi < thr:
        return "n/a", mb, mi, None
    if mb < thr:
        return "Mismatch", mb, mi, None
    if mi < thr:
        return "defekt", mb, mi, None
    cos = float(np.dot(db, di) / (mb * mi))
    if cos >= 0.80 and 0.5 <= mi / mb <= 2.0:
        return "OK", mb, mi, cos
    if cos >= 0.50:
        return "teilweise", mb, mi, cos
    return "Mismatch", mb, mi, cos


# ---- param survey estimators (2026-11-28 campaign) ------------------------

def thd_db(x, f0: float, sr: int = SR, n_harm: int = 5) -> float:
    """Total harmonic distortion in dB (rows L4: Filter Drive).

    Harmonics 2..n_harm of f0 vs the fundamental peak. Sine test signals only;
    noise-floor limited below ~-58 dBFS on the Iridium inputs (quiet runs).
    """
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    df = sr / len(x)
    k0 = int(round(f0 / df))
    harm = [int(round(k0 * h)) for h in range(2, n_harm + 1)
            if int(round(k0 * h)) < len(X)]
    fund = float(X[k0]) if k0 < len(X) else 0.0
    if fund <= 0 or not harm:
        return float("nan")
    thd = float(np.sqrt(sum(X[h] ** 2 for h in harm)) / fund)
    return 20 * np.log10(max(thd, 1e-12))


def release_time_s(x, t_noteoff_s: float, sr: int = SR,
                   from_db: float = -20.0, to_db: float = -60.0) -> float:
    """Time for the envelope to fall from from_db to to_db after a KNOWN
    note-off (rows T3/T4). The caller knows when it sent note-off, so no
    detection; thresholds are relative to the level at the note-off frame.
    Returns nan if a threshold is never crossed inside the capture.
    """
    x = np.asarray(x, dtype=np.float64)
    fr = int(0.010 * sr)                                  # 10 ms RMS frames
    n = len(x) // fr
    if n < 3:
        return float("nan")
    env = np.sqrt(np.mean(x[:n * fr].reshape(n, fr) ** 2, axis=1))
    times = (np.arange(n) + 0.5) * fr / sr
    db = 20 * np.log10(env + 1e-12)
    i0 = min(int(t_noteoff_s * sr / fr), n - 1)
    ref = db[i0]

    def cross(thr: float):
        target = ref + thr
        for i in range(i0, n - 1):
            if db[i + 1] < db[i] and (db[i] - target) * (db[i + 1] - target) <= 0:
                if db[i] == db[i + 1]:
                    return times[i + 1]
                frac = (db[i] - target) / (db[i] - db[i + 1])
                return times[i] + frac * (times[i + 1] - times[i])
        return None

    t_from, t_to = cross(from_db), cross(to_db)
    if t_from is None or t_to is None:
        return float("nan")
    return float(t_to - t_from)


def echo_spacing_s(x, sr: int = SR, max_lag_s: float = 2.0) -> float | None:
    """Echo spacing from the first dominant autocorrelation peak of the tail
    (row T9: FX delay time). None if no peak > 0.2 x zero-lag.
    """
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    if not np.any(x):
        return None
    n = len(x)
    X = np.fft.rfft(x, 2 * n)
    ac = np.fft.irfft(X * np.conj(X), 2 * n)[: n]          # FFT autocorrelation
    max_lag = min(int(max_lag_s * sr), n - 2)
    min_lag = int(0.05 * sr)
    r0 = float(ac[0])
    if r0 <= 0 or max_lag <= min_lag:
        return None
    for lag in range(min_lag, max_lag):
        if ac[lag] > 0.2 * r0 and ac[lag] >= ac[lag - 1] and ac[lag] > ac[lag + 1]:
            a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
            denom = a - 2 * b + c
            d = 0.5 * (a - c) / denom if denom != 0 else 0.0
            return float((lag + d) / sr)
    return None


def am_rate_hz(x, sr: int = SR, fmin: float = 0.05, fmax: float = 20.0) -> float:
    """AM/tremolo rate in Hz from the RMS envelope spectrum (rows T6/T7/T8/L7).
    10 ms RMS frames (100 Hz frame rate, Nyquist 50 Hz), parabolic peak
    interpolation. Window >= 60 ms lesson applies to heterodyne pitch, not here.
    """
    x = np.asarray(x, dtype=np.float64)
    fr = int(0.010 * sr)
    n = len(x) // fr
    if n < 8:
        return float("nan")
    env = np.sqrt(np.mean(x[:n * fr].reshape(n, fr) ** 2, axis=1))
    env = env - env.mean()
    E = np.abs(np.fft.rfft(env * np.hanning(n)))
    f = np.fft.rfftfreq(n, d=0.010)
    m = (f >= fmin) & (f <= fmax)
    if not m.any():
        return float("nan")
    k = int(np.argmax(np.where(m, E, 0)))
    step = f[1] - f[0]
    if 0 < k < len(E) - 1:
        a, b, c = E[k - 1], E[k], E[k + 1]
        denom = a - 2 * b + c
        d = 0.5 * (a - c) / denom if denom != 0 else 0.0
        return float((k + d) * step)
    return float(k * step)


def band_level_db(x, flo: float, fhi: float, sr: int = SR) -> float:
    """Hann-FFT band energy in dB re 1.0 (rows F5/L3/L4: resonance peak,
    ringmod sidebands, THD-adjacent band checks).
    """
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    e = float(np.sqrt(np.sum(X[(f >= flo) & (f < fhi)] ** 2)))
    return 20 * np.log10(e + 1e-12)
