"""Mapping Blofeld SNDD -> Iridium/Quantum .qpat parameters (key level).

Values: Blofeld raw 0..127 -> Iridium norm = raw/127 (for 0..1 parameters);
bipolar (center 64) -> raw/127 (0.5 ~ center). Enums see tables below
(extracted from official factory .qpat files).

General polarity rule: unipolar Blofeld values (0..127 = 0..100 %) map to
norm = raw/127; bipolar values (center 64 = 0) also map via raw/127, because
the Iridium represents bipolar ranges as norm 0..1 centered at 0.5 - EXCEPT
matrix amounts, see amt_bipolar().
"""

from __future__ import annotations

import math
import re

from .blofeld_dump import ARP_SORT, ARP_VEL

# Enum tables (display -> value) = RUNTIME values of OS 4.1.0b2, live-verified
# on 2026-11-18 (docs/refs/runtime_enums_2026-11-18.md). KEY FINDING
# 2026-11-18 (controlled load test, v14 file written by us, loaded on the device):
# the loader interprets qpat enum values with the CURRENT runtime layout
# (file value == runtime value, e.g. file dst 109 -> runtime 109; device saves of
# v11 patches are identity too: 17->17). The old displays in dumps/export-001
# (v14 files from an older OS build, e.g. 95='DF Amount') are STALE - do not use them.
OSC_TYPE = {"Wavetable": 0.0, "Waveform": 1.0, "Particle": 2.0, "Resonator": 3.0,
            "Kernels": 4.0, "Seeds": 5.0, "Off": 6.0}
WF_SHAPE = {"Sawtooth": 0.0, "Sine": 1.0, "Triangle": 2.0, "Square": 3.0,
            "Pink Noise": 4.0, "White Noise": 5.0}
FILTER12_TYPE = {"12dB LP": 0.0, "12dB sat. LP": 1.0, "12dB dirty LP": 2.0,
                 "24dB LP": 3.0, "24dB sat. LP": 4.0, "24dB dirty LP": 5.0,
                 "12dB HP": 6.0, "12dB sat. HP": 7.0, "12dB dirty HP": 8.0,
                 "24dB HP": 9.0, "24dB sat. HP": 10.0, "24dB dirty HP": 11.0,
                 "12dB BP": 12.0, "12dB sat. BP": 13.0, "12dB dirty BP": 14.0,
                 "24dB BP": 15.0, "24dB sat. BP": 16.0, "24dB dirty BP": 17.0}
# DigiFormerType (v14, from own OS4 exports) - sits in the chain AFTER the filter
# (FilterFormerRouting 'Filter > Former') and thus corresponds to Blofeld filter 2
DIGIFORMER_TYPE = {"Bypass": 0.0, "Drive": 1.0, "Gain": 2.0, "Comb+": 3.0, "Comb-": 4.0,
                   "Bit Crusher": 5.0, "Ring Mod": 6.0,
                   "Nave LP24": 7.0, "PPG LP24": 8.0, "Largo LP24": 9.0, "SVF LP24": 10.0,
                   "Nave LP12": 11.0, "Nave HP12": 18.0, "SVF HP12": 20.0}
# Blofeld F2 type -> DigiFormer model (more faithful to the character than Filter12Type)
BLOFELD_FILTER2_TO_FORMER = {
    "LP 24dB": "Nave LP24", "LP 12dB": "Nave LP12", "PPG LP": "PPG LP24",
    "HP 24dB": "Nave HP12", "HP 12dB": "Nave HP12",
    "Comb+": "Comb+", "Comb-": "Comb-",
    "BP 24dB": "Nave LP24", "BP 12dB": "Nave LP24",      # approximation (no BP24 seen in v14 exports)
    "Notch24dB": "Nave LP24", "Notch12dB": "Nave LP24",  # approximation
}
# FX1Type/FX2Type runtime enum (param-info 2754/2756): Tremolo was inserted at 1,
# so everything from Phaser on shifts +1 vs the old tables.
FX_TYPE = {"Off": 0.0, "Tremolo": 1.0, "Phaser": 2.0, "Chorus": 3.0, "Flanger": 4.0,
           "Delay": 5.0, "Reverb": 6.0, "EQ": 7.0, "Drive": 8.0, "Compressor": 9.0}

# Blofeld shape (Spec 4.1) -> Iridium (OscType, WF shape)
BLOFELD_SHAPE_TO_IRIDIUM = {
    "off": ("Off", None), "Pulse": ("Waveform", "Square"), "Saw": ("Waveform", "Sawtooth"),
    "Triangle": ("Waveform", "Triangle"), "Sine": ("Waveform", "Sine"),
}
# Blofeld wavetable (SHAPES label, spec 4.1 from index 5) -> Iridium OscN WavetableTable
# ID = RUNTIME enum (param-info 19, 2026-11-18). The Iridium table names match the
# Blofeld SHAPES 1:1 for almost every entry -> near-complete bridge (P2-4 solved).
BLOFELD_WAVETABLE_TO_IRIDIUM = {
    "Alt 1": 66.0, "Alt 2": 67.0, "Resonant": 0.0, "Resonant2": 1.0, "MalletSyn": 2.0,
    "Sqr-Sweep": 3.0, "Bellish": 4.0, "Pul-Sweep": 5.0, "Saw-Sweep": 6.0,
    "MellowSaw": 7.0, "Feedback": 8.0, "Add Harm": 9.0, "Reso 3 HP": 10.0,
    "Wind Syn": 11.0, "High Harm": 12.0, "Clipper": 13.0, "Organ Syn": 14.0,
    "SquareSaw": 15.0, "Formant 1": 16.0, "Polated": 17.0, "Transient": 18.0,
    "ElectricP": 19.0, "Robotic": 20.0, "StrongHrm": 21.0, "PercOrgan": 22.0,
    "ClipSweep": 23.0, "ResoHarms": 24.0, "2 Echoes": 25.0, "Formant 2": 26.0,
    "FmnVocal": 27.0, "MicroSync": 28.0, "Micro PWM": 29.0, "Glassy": 30.0,
    "Square HP": 31.0, "SawSync 1": 32.0, "SawSync 2": 33.0, "SawSync 3": 34.0,
    "PulSync 1": 35.0, "PulSync 2": 36.0, "PulSync 3": 37.0,
    "SinSync 1": 38.0, "SinSync 2": 39.0, "SinSync 3": 40.0,
    "PWM Pulse": 41.0, "PWM Saw": 42.0, "Fuzz Wave": 43.0, "Distorted": 44.0,
    "HeavyFuzz": 45.0, "Fuzz Sync": 46.0, "K+Strong1": 47.0, "K+Strong2": 48.0,
    "K+Strong3": 49.0, "1-2-3-4-5": 50.0, "19/twenty": 51.0,
    "Wavetrip1": 52.0, "Wavetrip2": 53.0, "Wavetrip3": 54.0, "Wavetrip4": 55.0,
    "MaleVoice": 56.0, "Low Piano": 57.0, "ResoSweep": 58.0, "Xmas Bell": 59.0,
    "FM Piano": 60.0, "Fat Organ": 61.0, "Vibes": 62.0, "Chorus 2": 63.0,
    "True PWM": 64.0, "UpperWaves": 65.0,
}
# Blofeld filter type (Spec 4.4) -> Iridium Filter12Type (v14 values).
# Notch/Comb are approximations (the real Comb-/PPG models live in the DigiFormer,
# but selecting them would be a routing change of its own -> see unmapped).
BLOFELD_FILTER_TO_IRIDIUM = {
    # PPG LP is a 24dB ladder-type on the Blofeld -> "24dB LP" (NOT 12dB LP:
    # user finding 2026-11-21, A005 @ Iridium slot 204 showed FilterModel=svf /
    # FilterType=12dB LP and sounded wrong; 24dB LP is a valid Filter12Type in
    # factory qpats without touching Filter1Model).
    "Bypass": None, "LP 24dB": "24dB LP", "LP 12dB": "12dB LP", "PPG LP": "24dB LP",
    "BP 24dB": "24dB BP", "BP 12dB": "12dB BP",
    "HP 24dB": "24dB HP", "HP 12dB": "12dB HP",
    "Notch24dB": "24dB BP", "Notch12dB": "12dB BP",
    "Comb+": "24dB BP", "Comb-": "24dB BP",
}
# Blofeld FX-Type (Spec 5.1) -> Iridium FX slot type.
# "Triple FX" is NOT in this table: it expands to Drive + Chorus + S&H (DF Bit Crusher)
# in the FX chain allocator below (5-slot signal-flow chain, 2026-12).
BLOFELD_FX_TO_IRIDIUM = {
    "Bypass": "Off", "Chorus": "Chorus", "Flanger": "Flanger", "Phaser": "Phaser",
    "Overdrive": "Drive", "Delay": "Delay", "Clk.Delay": "Delay",
    "Reverb": "Reverb",
}

# Signal-flow priority for the Iridium 5-slot FX chain (lower = earlier in chain).
# Iridium signal path: Osc -> Filter -> DF -> Amp -> FX1 -> FX2 -> FX3 -> FX4 -> FX5.
# Classic audio order: Drive (distortion) -> Modulation -> Delay (echo) -> Reverb (space).
FX_SIGNAL_PRIORITY = {"Drive": 1, "Chorus": 2, "Flanger": 2, "Phaser": 2,
                      "Delay": 3, "Reverb": 4}

# ---- Iridium routing/matrix enums (values from dumps/export-001 = own OS4 exports, qpat v14) ----
OSC_DESTINATION = {"Main": 0.0, "VCA": 1.0, "DF 0 Fil 100": 2.0, "DF 100 Fil 0": 22.0}
# Blofeld LFO shape -> Iridium LfoNShape. Enum aus 1186 Factory-qpats
# (docs/refs/Quantum_Factories.zip, Histogramm): 0 Sine, 1 Triangle, 2 Square,
# 3 Saw (down), 4 Saw (up), 5 S&H. Blofeld "Saw" -> Saw (up); Blofeld "Random"
# hat kein Iridium-Pendant -> S&H als Naeherung (2026-11-20).
BLO_LFO_SHAPE_TO_IRIDIUM = {"Sine": 0.0, "Triangle": 1.0, "Square": 2.0,
                           "Saw": 4.0, "S&H": 5.0, "Random": 5.0}
FILTER_FORMER_ROUTING = {"Former > Filter": 0.0, "Filter > Former": 1.0, "Parallel": 2.0}
FILTER_LINK = {"Single": 0.0, "Boost": 1.0, "Independent": 6.0, "Linked": 7.0}
# Filter2State (v14/v15 same values: 0=Active, 1=Bypass, 2=Off).
# ATTENTION: 'Bypass' leaked the dry signal past F1 - only 'Off' switches F2
# off cleanly (evidence: dumps/00202-SH Power.qpat, v15 Filter2State=2.0 'Off').
# That is why the mapping below sets Filter2State to 'Off', never 'Bypass',
# whenever filter 2 must not be heard.
FILTER2_STATE = {"Active": 0.0, "Bypass": 1.0, "Off": 2.0}
# MATRIX_SRC/DST = OS 4.1.0b2 runtime enum (param-info 2478/2480, 2026-11-18; qpat file
# values are read 1:1 - see docs/refs/runtime_enums_2026-11-18.md).
# After Touch = 17 (Poly AT decision 2026-11-18: AfterTouchDoPoly=1.0).
MATRIX_SRC = {"Off": 0.0, "Amp Env": 1.0, "Filter1 Env": 2.0, "Filter2 Env": 3.0,
              "Free Env1": 4.0, "Free Env2": 5.0, "Free Env3": 6.0,
              "LFO 1": 7.0, "LFO 2": 8.0, "LFO 3": 9.0, "LFO 4": 10.0, "LFO 5": 11.0, "LFO 6": 12.0,
              "Wheel": 14.0, "Pitch Bend": 15.0, "After Touch": 17.0, "Pedal": 19.0,
              "Breath Control": 21.0, "CC 22": 22.0, "CC 23": 23.0, "CC 24": 24.0, "CC 25": 25.0,
              "Keytrack": 32.0, "Velocity": 33.0, "Release Velocity": 34.0, "Constant": 40.0}
MATRIX_DST = {"Off": 0.0, "Pitch": 1.0, "Osc1 Pitch": 2.0, "Osc2 Pitch": 3.0, "Osc3 Pitch": 4.0,
              "Osc1 Mix": 5.0, "Osc2 Mix": 6.0, "Osc3 Mix": 7.0,
              "Osc1 Pan": 8.0, "Osc2 Pan": 9.0, "Osc3 Pan": 10.0,
              "WT1 Position": 11.0, "WF1 Warp": 18.0, "WF1 Sync": 19.0,
              "WT2 Position": 42.0, "WF2 Warp": 49.0, "WF2 Sync": 50.0,
              "WT3 Position": 73.0, "WF3 Warp": 80.0, "WF3 Sync": 81.0,
              "DF Amount": 104.0, "DF Color": 105.0, "DF Pan": 107.0, "DF Level": 108.0,
              "Filter1 Cutoff": 109.0, "Filter1 Reso": 110.0, "Filter1 Pan": 111.0,
              "Filter1 Level": 112.0, "Filter2 Cutoff": 113.0, "Filter2 Reso": 114.0,
              "Filter2 Pan": 115.0, "Filter2 Level": 116.0, "VCA": 117.0,
              "AmpEnv Attack": 118.0, "AmpEnv Decay": 119.0, "AmpEnv Sustain": 120.0,
              "AmpEnv Release": 121.0,
              "Filt1Env Attack": 122.0, "Filt1Env Decay": 123.0, "Filt1Env Sustain": 124.0,
              "Filt1Env Release": 125.0,
              "Free1Env Attack": 130.0, "Free1Env Decay": 131.0, "Free1Env Sustain": 132.0,
              "Free1Env Release": 133.0, "Free2Env Attack": 134.0, "Free2Env Decay": 135.0,
              "Free2Env Sustain": 136.0, "Free2Env Release": 137.0,
              "FX1 DryWet": 142.0, "FX2 DryWet": 144.0,
              "Volume": 152.0, "Pan": 153.0,
              "LFO1 Speed": 154.0, "LFO2 Speed": 155.0, "LFO3 Speed": 156.0,
              "Chorus DryWet": 174.0, "Delay DryWet": 190.0, "Drive DryWet": 196.0}
# All MATRIX_* values above are the OS 4.1.0b2 RUNTIME enum (param-info 2478/2480,
# 2026-11-18) - the qpat loader uses them 1:1 (controlled load test 2026-11-18).
# Blofeld mod source -> Iridium MatrixSrc display (pressure combos approx. to After Touch)
BLOFELD_MOD_SRC = {
    "LFO 1": "LFO 1", "LFO 2": "LFO 2", "LFO 3": "LFO 3",
    # NOTE: products "LFO1*MW"/"LFO2*Press"/... are deliberately NOT here — they are
    # resolved by _resolve_mod_source() to Src=LFO x + matrix Ctrl (see below).
    "Mod Wheel": "Wheel", "Pressure": "After Touch", "Poly Press": "After Touch",
    "Velocity": "Velocity", "Rel. Velo": "Release Velocity",
    "Keytrack": "Keytrack", "Pitch Bend": "Pitch Bend",
    "FilterEnv": "Filter1 Env", "AmpEnv": "Amp Env",
    "Env3": "Free Env1", "Env4": "Free Env2",
    "Sustain": "Pedal", "BreathCtrl": "Breath Control",
    # approx: Blofeld Control W-Z (assignable controllers) -> generic CC sources;
    # exact CC numbers unverified. MAXIMUM/minimum -> Constant.
    "Control W": "CC 22", "Control X": "CC 23", "Control Y": "CC 24", "Control Z": "CC 25",
    "MAXIMUM": "Constant", "minimum": "Constant",
}
# Blofeld mod destination -> Iridium MatrixDst display (FE = filter envelope -> Filt1Env)
BLOFELD_MOD_DST = {
    "Pitch": "Pitch", "O1 Pitch": "Osc1 Pitch", "O2 Pitch": "Osc2 Pitch", "O3 Pitch": "Osc3 Pitch",
    "O1 Level": "Osc1 Mix", "O2 Level": "Osc2 Mix", "O3 Level": "Osc3 Mix",
    "F1 Cutoff": "Filter1 Cutoff", "F1 Reson.": "Filter1 Reso",
    "F2 Cutoff": "Filter2 Cutoff", "F2 Reson.": "Filter2 Reso",
    "FE Attack": "Filt1Env Attack", "FE Decay": "Filt1Env Decay", "FE Sustain": "Filt1Env Sustain",
    "FE Release": "Filt1Env Release",
    "AE Attack": "AmpEnv Attack", "AE Decay": "AmpEnv Decay",
    "AE Sustain": "AmpEnv Sustain", "AE Release": "AmpEnv Release",
    "E3 Attack": "Free1Env Attack", "E3 Decay": "Free1Env Decay",
    "E3 Sustain": "Free1Env Sustain", "E3 Release": "Free1Env Release",
    "E4 Attack": "Free2Env Attack", "E4 Decay": "Free2Env Decay",
    "E4 Sustain": "Free2Env Sustain", "E4 Release": "Free2Env Release",
    "F1 Pan": "Filter1 Pan", "F2 Pan": "Filter2 Pan",
    "LFO1Speed": "LFO1 Speed", "LFO2Speed": "LFO2 Speed", "LFO3Speed": "LFO3 Speed",
    "Volume": "Volume",
    # no Iridium matrix dst exists for: F1/F2 Drive, F1/F2 FM, O1-3 FM, RMod Level/Bal.,
    # NoiseLevel/Bal., O1-3 Balance, M1-4 Amount (runtime dst list, param-info 2480)
}


def _resolve_mod_source(p: dict, src, depth: int = 0):
    """Blofeld mod source -> (MATRIX_SRC key, matrix Ctrl key or None,
    product flag, approx note).

    Products like "LFO2*MW" or "Modifier 1" (= LFO 2 * Mod Wheel, op "*") are
    represented on the Iridium as a matrix row with Src=LFO x AND Ctrl
    (MatrixControlN)=Wheel — the "LFO2 CTRL: ModWheel" structure
    (user finding 2026-11-21, A006 @ Iridium slot 205, Mod 10-12 via Modifier 1).

    Modifier products A x B whose B the Iridium can take as a Controller (any
    matrix source — manual: "All modulation sources can also be used as
    controllers") map to Src=A with Ctrl=B as an exact product row: MatrixAmount
    neutral 0.5 and the row amount in the ControlAmount (confirm_073_074 parts
    e/f, 2026-12-06: Src=LFO1 x Ctrl=LFO2 shows the Blofeld Modifier sideband
    pair at f1 +/- f2; E048 Synthmania Modifier 1 = LFO1 x LFO2, whose missing
    rows left O1/O2 silent). LFO x {Mod Wheel, Pressure} products get the
    wheel-product form ("mw", A/B 2026-12-06 E002): A neutral 0.5 (the Blofeld
    row is silent when the controller rests) and CA = modwheel_product_ca(raw).

    Remaining ops (-, AND, OR, XOR, MAX, min) fall back to Source A alone — the
    continuous approximation of the Blofeld result (AND/OR/XOR quantize A
    against the constant, manual "binäre Operation"; user fallback decision
    2026-12-06). The approximation is reported in `approx`.
    """
    if not isinstance(src, str) or src == "off":
        return None, None, None, None
    m = re.match(r"^LFO\s*([1-3])\s*\*\s*(MW|Mod\s*Wheel)$", src, re.IGNORECASE)
    if m:
        return f"LFO {m.group(1)}", "Wheel", "mw", None
    m = re.match(r"^LFO\s*([1-3])\s*\*\s*Press", src, re.IGNORECASE)
    if m:
        return f"LFO {m.group(1)}", "After Touch", "mw", None
    m = re.match(r"^Modifier\s*([1-4])$", src, re.IGNORECASE)
    if m and depth < 2:                      # guard: no modifier recursion loops
        mi = m.group(1)
        op = p.get(f"Modifier {mi} Operation")
        sa = p.get(f"Modifier {mi} Source A")
        sb = p.get(f"Modifier {mi} Source B")
        a = (_resolve_mod_source(p, sa, depth + 1)
             if isinstance(sa, str) and sa != "off" else (None,) * 4)
        if op == "*":
            if re.fullmatch(r"LFO\s*[1-3]", sa or "") and sb in ("Mod Wheel",
                                                                 "Pressure"):
                # anchored wheel/pressure products: A neutral, CA from the
                # wheel scale (A/B 2026-12-06, E002; kills the wheel-0
                # constant term and the neutral-row phantom vibrato)
                return a[0], "Wheel" if sb == "Mod Wheel" else "After Touch", \
                    "mw", None
            b = (_resolve_mod_source(p, sb, depth + 1)
                 if isinstance(sb, str) and sb != "off" else (None,) * 4)
            if a[0] and not a[1] and b[0] and not b[1]:
                # exact product: Src=A, Ctrl=B; the row amount -> ControlAmount
                return a[0], b[0], "product", None
            if a[0]:
                return a[0], a[1], a[2], \
                    f"Approx: Modifier {mi} ({sa} * {sb}) -> Source A alone"
            if b[0]:
                return b[0], b[1], b[2], \
                    f"Approx: Modifier {mi} ({sa} * {sb}) -> Source B alone"
            return None, None, None, None
        if op == "+" and a[0]:
            # Modifier = SourceA + Constant: map SourceA alone, constant offset lost
            return a[0], None, None, None
        if a[0]:
            return a[0], a[1], a[2], \
                f"Approx: Modifier {mi} ({op} {sa} x {sb}) -> Source A alone"
        if isinstance(sb, str) and sb not in ("off",):
            b = _resolve_mod_source(p, sb, depth + 1)
            if b[0]:
                return b[0], b[1], b[2], \
                    f"Approx: Modifier {mi} ({op} {sa} x {sb}) -> Source B alone"
        return None, None, None, None
    if m:                                    # depth limit reached
        return None, None, None, None
    r = BLOFELD_MOD_SRC.get(src)
    return r, None, None, None


def norm(raw: int) -> float:
    """Blofeld raw 0..127 -> Iridium norm 0..1."""
    return max(0.0, min(1.0, raw / 127.0))


def osc_destination(raw: int) -> float:
    """Blofeld F1/F2 balance (raw 0 = F1, 127 = F2) -> Iridium OscNDestination.

    OscNDestination is continuous 2..22 (own exports: 2='DF 0 Fil 100',
    10='DF 40 Fil 60', 22='DF 100 Fil 0'). The DigiFormer is the Iridium's F2
    stage in the serial model, so balance 127 -> 22 ('all F2') and 0 -> 2
    ('all F1'). Measured balance direction 2026-11-21 (direct test).
    """
    raw = max(0, min(127, int(raw)))
    return 2.0 + 20.0 * raw / 127.0


def bipolar_amount_full(raw: int) -> float:
    """Blofeld bipolar amount raw 0..127 (64 = neutral) -> Iridium full-range norm.

    The live calibration (detune 2026-11-21: 203 cent per norm unit; filter pan
    2026-11-21: /254 gave only half the pan) shows that the Iridium matrix/offset
    range is +/-100 % at 0/1, so the divisor is 127, not 254.
    """
    raw = max(0, min(127, int(raw)))
    return max(0.0, min(1.0, 0.5 + (raw - 64) / 127.0))


def noise_level_norm(raw) -> float:
    """Blofeld "Mixer Noise Level" raw 0..127 -> Iridium OscNVol of the noise osc.

    NOT plain norm(): the Iridium OscVol dB curve is much steeper at the bottom
    than the Blofeld noise level, so linear norm() made quiet noise practically
    inaudible (A/B 2026-12-02: E086/285 noise raw 15 -> OSC3 -37 dB, turning it
    up restored the sound; E050/249 noise raw 25 -> -28 dB). User decision
    ("moderat anheben"): sqrt lift of the low end - raw 15 -> 0.34, raw 25 -> 0.44.
    An anchor curve from a proper noise-level sweep (A9, TODO_FIX) can replace this.
    """
    raw = max(0, min(127, raw if isinstance(raw, (int, float)) else 0))
    return math.sqrt(raw / 127.0)


# DF env-matrix row: Blofeld filter env amount -> Iridium MatrixAmount (0.5 = 0%).
# The row opens the DigiFormer with the filter envelope. Ear anchor 2026-12-02
# (user, E073 @ Iridium slot 272): Blofeld F2 env raw 107 (display +43) sounds
# right at an Iridium row display of +76% -> amount 0.88. Linear deviation
# around the neutral raw 64 -> 0.5 with that anchor slope; +100% is reached at
# raw ~121, the negative side clamps at 0.
DF_ENV_ANCHOR_RAW = 107.0
DF_ENV_ANCHOR_AMOUNT = 0.88


def df_env_amount(raw: int) -> float:
    """Blofeld filter env amount (bipolar, center 64) -> DF-env row MatrixAmount."""
    raw = max(0, min(127, int(raw)))
    slope = (DF_ENV_ANCHOR_AMOUNT - 0.5) / (DF_ENV_ANCHOR_RAW - 64.0)
    return max(0.0, min(1.0, 0.5 + slope * (raw - 64.0)))


# ---- Glide Rate: time calibration (both sides are log-scaled in time) ----
# Why not plain norm(): Blofeld "Glide Rate" raw 0..127 is NOT linear in time
# (low values = milliseconds, high = several seconds); the Iridium "GlideRate"
# norm 0..1 is not either. Linear norm() therefore maps too high (A073 raw 48
# -> 0.378 -> "0.29 s" on the Iridium, clearly longer than the Blofeld).
# Block 5 (2026-11-21) measured both curves; mapping raw -> norm via
# t_blo(raw) = t_irr(norm) keeps the audible glide time equal.
GLIDE_BLO_ANCHORS = ((0.0, 0.018), (20.0, 0.045), (50.0, 0.155), (64.0, 0.592),
                     (70.0, 1.013), (85.0, 2.117), (127.0, 5.0))
# Iridium GlideRate norm -> measured glide time (s). Max ~1.6 s, so Blofeld
# times above that cannot be reached 1:1 (clamped at norm 1.0).
GLIDE_IRR_ANCHORS = ((0.15, 0.045), (0.30, 0.139), (0.40, 0.267), (0.50, 0.379),
                     (0.60, 0.608), (0.75, 0.896), (0.90, 1.349), (1.00, 1.600))
# Iridium has only Onset/Legato. Stepped Glissando/fingered G cannot be
# represented; they fall back to continuous Onset/Legato.
GLIDE_MODE_TO_IRIDIUM = {"Portamento": 0.0, "fingered P": 1.0,
                         "Glissando": 0.0, "fingered G": 1.0}


def _interp_log_x(anchors, x):
    """Piecewise interpolation, linear in x and logarithmic in y."""
    x = max(anchors[0][0], min(anchors[-1][0], float(x)))
    for (x0, y0), (x1, y1) in zip(anchors, anchors[1:]):
        if x <= x1:
            if x1 == x0:
                return y1
            f = (x - x0) / (x1 - x0)
            return y0 * (y1 / y0) ** f
    return anchors[-1][1]


def blofeld_glide_seconds(raw: int) -> float:
    """Blofeld Glide Rate raw 0..127 -> glide time in s (measured anchors)."""
    return _interp_log_x(GLIDE_BLO_ANCHORS, max(0, min(127, int(raw))))


def iridium_glide_seconds(norm_v: float) -> float:
    """Iridium GlideRate norm 0..1 -> glide time in s (measured anchors)."""
    return _interp_log_x(GLIDE_IRR_ANCHORS, max(0.0, min(1.0, float(norm_v))))


def glide_rate_norm(raw: int) -> float:
    """Blofeld Glide Rate raw -> Iridium GlideRate norm via equal glide time."""
    t = blofeld_glide_seconds(raw)
    if t <= GLIDE_IRR_ANCHORS[0][1]:
        return GLIDE_IRR_ANCHORS[0][0]
    for (n0, t0), (n1, t1) in zip(GLIDE_IRR_ANCHORS, GLIDE_IRR_ANCHORS[1:]):
        if t <= t1:
            f = math.log(t / t0) / math.log(t1 / t0)
            return min(1.0, n0 + (n1 - n0) * f)
    return 1.0


# ---- LFO clock: Blofeld sync speed (SysEx doc 4.6) -> Iridium SyncRatio ----
# Blofeld LFO speed raw (Sync=1): raw//2 -> bars per cycle (fractions < 1 bar decimal)
# FIX 2026-12: aligned with SysEx spec 4.6 and _lfo_bars in blofeld_dump.py.
# Index 48 = "1/2." (dotted half) = 0.75 bars was MISSING, shifting all subsequent
# values. E098 raw=119 is "1/16" (0.0625 bars) per spec, not "1/32." as the old
# table claimed. Array now has 64 entries (indices 0-63) matching spec 4.6 exactly.
BLO_LFO_BARS = [1280, 1152, 1024, 896, 768, 640, 576, 512, 448, 384, 320, 288, 256, 224, 192,
                160, 144, 128, 112, 96, 80, 72, 64, 56, 48, 40, 36, 32, 28, 24, 20, 18, 16,
                14, 12, 10, 9, 8, 7, 6, 5, 4, 3.5, 3, 2.5, 2, 1.5, 1,
                0.75, 2/3, 0.5, 0.375, 1/3, 0.25, 0.1875, 1/6, 0.125, 0.09375, 1/12, 0.0625,
                0.046875, 1/24, 0.03125, 1/48]
# Iridium LfoN SyncRatio index -> beats per cycle.
# EMPIRICALLY VERIFIED 2026-12 via device display readback (Lfo2SyncRatio pid 2207):
#   22="1/4 trip"(0.667), 23="1/8"(0.5), 24="1/16 dotted"(0.375), 25="1/8 trip"(0.333),
#   26="1/16"(0.25), 27="1/32 dotted"(0.1875), 28="1/16 trip"(0.167), 29="1/32"(0.125),
#   30="1/64 dotted"(0.094).
# Lower indices from factory qpat display strings: 16="4", 18="2", 19="1.5", 20="1",
#   21=".75", 22=".5"(old fw). v15 reference: 22="1/4 trip", 23="1/8".
# The old table was MISSING triplet values from index 22 on, shifting everything.
IRR_SYNC_BEATS = [1024, 768, 512, 384, 256, 192, 128, 96, 64, 48, 32, 24, 16, 12, 8, 6, 4,
                  3, 2, 1.5, 1, 0.75, 2/3, 0.5, 0.375, 1/3, 0.25, 0.1875, 1/6, 0.125,
                  0.09375, 1/12, 0.0625, 0.046875]


def blofeld_lfo_clock_beats(raw: int) -> float:
    """Blofeld LFO clock index (Sync=1) -> beats per cycle (1 bar = 4 beats)."""
    bars = BLO_LFO_BARS[min(max(raw, 0) // 2, len(BLO_LFO_BARS) - 1)]
    return bars * 4.0


def iridium_sync_ratio_index(beats: float) -> int:
    """Nearest Iridium SyncRatio index for a beats/cycle count (log distance)."""
    lb = [math.log(b) for b in IRR_SYNC_BEATS]
    t = math.log(max(beats, 1e-6))
    return min(range(len(lb)), key=lambda i: abs(lb[i] - t))


# M1 (param survey 2026-12-01): the old linear divisor 254 compressed matrix
# amounts 3-10x (Constant -> Pitch row). Calibrated upper-side anchors for
# raw >= 64 (77->0.512, 90->0.614, 103->0.882, 116/127->1.0); the lower side
# mirrors (bipolar around 64 -> 0.5). M2's proposal 104->~0.9 is satisfied by
# this curve (~0.89). M7: the IR volume-mod saturates at ~10.4 dB, so the top
# region cannot be matched by amount alone (ceiling documented, CALIBRATE §2).
AMT_BIPOLAR_ANCHORS = ((64, 0.5), (77, 0.512), (90, 0.614), (103, 0.882),
                       (116, 1.0), (127, 1.0))

# A/B 2026-12-02 (E001/200, E002/201, E086/285): the converter hardcoded the
# "scaling" knobs of a matrix row at full. Live comparison against the Blofeld
# showed them systematically too strong, and the ctrl amount turned out to be
# BIPOLAR-centered on the Iridium (factory qpats: Wheel-ctrl rows cluster at
# 0.5 = 0% 'reserved' and 0.54..0.73 = +8..+46%; the v15 default is 0.5):
MATRIX_CTRL_AMOUNT = 0.375    # matrix Ctrl rows: user ear 2026-12-02 - display -25%
                             # (0.25 in 0.7.1 read -50%; audibly |25%| is the target)
WF_WARP_AMOUNT_SCALE = 0.25  # WF{n} Warp rows: bipolar amount compressed to 1/4
                             # around the 0.5 center (E001: 96% display -> 24%)
WHEEL_SRC_AMOUNT_SCALE = 0.25
# Rows with Wheel as the SOURCE: the M1 amount curve (calibrated Constant ->
# Pitch) over-blows them ~4x (E001 @ slot 200: Wheel->F1/F2 Cutoff raw 18 showed
# -89%, ear verdict -22% = quarter deviation). User decision 2026-12-02: quarter
# ALL Wheel rows; WF Warp targets keep the warp scale (no double quartering).
# NOTE (confirm_073_074 part a, 2026-12-06): the quarter is right for Cutoff-type
# targets but ~20x too weak for Pitch targets (raw 90: bf +149 cent vs irr +7) -
# per-destination wheel scaling is the open follow-up (fix queue).
# 0.7.6 tried an extra 1/16 for matrix-origin cutoff rows (centroid metric);
# the ear rejected it (inaudible: -0.2 dB vs the Blofeld's -2.4 dB at full
# wheel - perception follows the harmonic-energy loss, not the spectral
# centroid). 0.7.7 restores the uniform 1/4 per the user's original decision
# ("Modulation auf 1/4 des Effekts"): 0.3886 for raw 18 = -2.0 dB ~= bf.

# LFO x {Mod Wheel, Pressure} products (matrix Ctrl row, Ctrl=Wheel/AT): the
# Blofeld gates the row to SILENCE at wheel 0 (product!), so the Iridium row
# must carry NO constant amount (A = 0.5) and the depth entirely in the
# ControlAmount. A/B 2026-12-06 (ab_e001_e003, E002 JP Wannabe raw 82, full
# sound, wheel 0/64/127): A-dev 0.0512 gave a constant +0.27-0.29 semi
# vibrato at wheel 0 where the Blofeld is silent (0.07-0.11) -> A := 0.5.
# CA sweep {0.440, 0.455, 0.464}: the Blofeld depth (0.25/0.32 semi at
# w64/127, band-limited trajectory FFT) is matched at CA ~0.445-0.455;
# CA = 0.5 - (amt_bipolar(raw) - 0.5) gives 0.4488 for raw 82 -> scale 1.0.
# Neutral rows (raw 64) -> CA exactly 0.5: this also kills the phantom wheel
# vibrato of neutral OscPitch rows (E003: 1.25 semi at w127 with CA 0.375 ->
# 0.15 = Blofeld level at CA 0.5).
MODWHEEL_PRODUCT_CA_SCALE = 1.0

# Blofeld hard-wired "Filter N Mod" (cutoff): NON-wheel sources. User ear
# 2026-12-06 (A001/A002 @ slots 300/301 after the 0.7.7 import): raw 103
# (dev 0.382) reads +76.4% on the Iridium matrix display while the Blofeld
# patch's audible effect corresponds to ~8% max -> scale the deviation by
# 0.105 (raw 103 -> +8.0% display; A001 row 22 Velocity raw 107 -> +8.8%).
# Wheel sources keep WHEEL_SRC_AMOUNT_SCALE (E003 raw 111 was measured as a
# match at 1/4 - the static wheel mod sits at a different operating point).
# Per-sound operating-point dependence and the Filter N FM rows are the open
# follow-up (CALIBRATE fix queue).
FILTER_MOD_AMOUNT_SCALE = 0.105

# Blofeld Modifier products A x B -> Iridium product row (Src=A, Ctrl=B,
# MatrixAmount neutral, row amount in the ControlAmount). The ControlAmount
# needs ~6x the deviation of amt_bipolar() to match the Blofeld row depth
# (confirm_073_074 part f, 2026-12-06: row raw 77 -> matching CA_bp 0.073 vs
# amt_bp 0.012 at the Pitch destination; part e: total = Amount + CA x ctrl in
# MatrixAmount units). Deep raws saturate at +/-100%; a raw-vs-CA sweep per
# destination is the follow-up anchor (fix queue).
MODIFIER_PRODUCT_CTRL_GAIN = 6.0


def modifier_product_ca(raw: int) -> float:
    """Blofeld mod-row amount (raw, bipolar 64=neutral) -> Iridium
    MatrixControlAmount for a product row (Src=A x Ctrl=B)."""
    amt = amt_bipolar(raw if isinstance(raw, (int, float)) else 64)
    return max(0.0, min(1.0, 0.5 + MODIFIER_PRODUCT_CTRL_GAIN * (amt - 0.5)))


def modwheel_product_ca(raw: int) -> float:
    """Blofeld mod-row amount (raw, bipolar 64=neutral) -> Iridium
    MatrixControlAmount for an LFO x {Mod Wheel, Pressure} product row
    (Src=LFO, Ctrl=Wheel/AT, MatrixAmount neutral). Neutral raw 64 -> 0.5
    (exactly off - no phantom wheel vibrato on neutral rows)."""
    amt = amt_bipolar(raw if isinstance(raw, (int, float)) else 64)
    return max(0.0, min(1.0, 0.5 - MODWHEEL_PRODUCT_CA_SCALE * (amt - 0.5)))


def amt_bipolar(raw: int) -> float:
    """Blofeld mod amount (bipolar, center 64 = 0) -> Iridium MatrixAmount 0..1
    centered around 0.5: 64 -> 0.5 (neutral), 127 -> 1.0, 0 -> 0.0.
    Unlike plain norm() this keeps the center at the neutral point. The curve is
    anchor-calibrated (M1, survey 2026-12-01) instead of the old linear /254."""
    raw = max(0, min(127, int(raw)))
    if raw >= 64:
        return _anchor_norm(raw, AMT_BIPOLAR_ANCHORS)
    return 1.0 - _anchor_norm(128 - raw, AMT_BIPOLAR_ANCHORS)


# MatrixAmount -> Pitch-Verschiebung in Halbtönen, gemessen am Iridium 2026-11-21
# (private device-side calibration script, not part of this project: init patch, only Osc1
# Sine, Matrix Row 1 = Constant -> Osc1 Pitch, note 60, FFT-Grundton):
#   amount 0.5 = 0 semi (neutral), 1.0 = +24.0 semi, 0.0 = -13.8 semi (unten
#   abgeflacht), dazwischen nichtlinear (exponentiell).
MATRIX_PITCH_CAL = [  # (amount, semi)
    (0.0, -13.78), (0.25, -5.95), (0.375, -1.53), (0.5, 0.0),
    (0.625, 1.66), (0.75, 6.06), (0.875, 13.46), (1.0, 24.02),
]


def matrix_pitch_amount_for_semi(semi: float) -> float:
    """Inverse der Kalibrierung: gewünschter Pitch-Shift in Halbtönen -> MatrixAmount 0..1."""
    pts = sorted(MATRIX_PITCH_CAL, key=lambda p: p[1])
    if semi <= pts[0][1]:
        return pts[0][0]
    if semi >= pts[-1][1]:
        return pts[-1][0]
    for (a0, s0), (a1, s1) in zip(pts, pts[1:]):
        if s0 <= semi <= s1:
            t = (semi - s0) / (s1 - s0) if s1 != s0 else 0.0
            return a0 + t * (a1 - a0)
    return 0.5


# Blofeld shapes whose PWM/PW actually affects the pulse width. On all other
# waveform shapes (Saw/Triangle/Sine) the Blofeld ignores PWM, but the Iridium
# "WF Warp" destination would audibly change the waveform (A1, profiling 2026-11-21).
PULSE_LIKE_SHAPES = {"Pulse", "PWM Pulse", "PWM Saw", "True PWM", "Micro PWM"}


def has_pulse_width(shape) -> bool:
    """True if a Blofeld shape reacts to PWM (pulse width / wave position)."""
    if not isinstance(shape, str):
        return False
    return (shape in PULSE_LIKE_SHAPES
            or shape.startswith("Square") or shape.startswith("PulSync"))


def unison_count(raw: int) -> float:
    """Blofeld Allocation/Unisono (bitfield 0uuu000a, spec 4.10) -> Iridium enum.

    uuu (bits 4-6) = 0 Off, 1 Dual/2 voices, 2 = 3 voices ... 5 = 6 voices.
    Iridium UnisonoCount uses the same enum (runtime param-info 3691:
    0 Off, 1 2 ... 7 8). The old >>5 read bits 5-7 and halved the voice count.
    """
    raw = max(0, min(127, int(raw)))
    return float((raw >> 4) & 0x07)


def fine_pitch_norm(raw: int) -> float:
    """Blofeld osc detune (bipolar, center 64 = 0) -> Iridium OscNFinePitch norm 0..1.

    Live calibration 2026-11-21 (Init sweep, docs/research/PROFILING-INIT-2026-11-21.md):
    Blofeld raw 0/127 = -101/+100 cent, Iridium norm 0/1 = -101/+101 cent
    (measured +203 cent per norm unit). The matching curve is therefore
    norm = 0.5 + (raw-64)/127; the earlier divisor 254 produced only half the
    detune (+/-51 cent) and is fixed here."""
    raw = max(0, min(127, int(raw)))
    return max(0.0, min(1.0, 0.5 + (raw - 64) / 127.0))


# ---- filter cutoff calibration (2026-11-14) ----
# Blofeld manual: cutoff raw 0..127 scales in SEMITONE steps, anchor raw 64 = 440 Hz
# ("At a value of 64 and a Resonance value of 114, the filter oscillates with 440 Hz").
# Iridium (calib 200-205, HANDOVER-2026-11-09): 17.8 Hz @ norm 0.10, 19912 Hz @ 1.00
# -> log10(f) = 0.9117 + 3.387*norm.  Direct norm(raw) was wrong (finding 2026-11-14:
# A001 raw 64 -> 416 Hz instead of 440 Hz; serially with DF 199 Hz this attenuates
# note C5 by ~40 dB -> Iridium -66 dBFS, "filter lets almost nothing through").
# Both scales are logarithmic in Hz, so the mapping goes through the Hz bridge.
IRIDIUM_CUTOFF_LOG_A = 0.9117   # log10(Hz) at Iridium norm 0
IRIDIUM_CUTOFF_LOG_B = 3.387    # decades per norm
BLOFELD_CUTOFF_ANCHOR_RAW = 64.0
BLOFELD_CUTOFF_ANCHOR_HZ = 440.0


def blofeld_cutoff_norm(raw) -> float:
    """Blofeld filter cutoff raw 0..127 -> Iridium FilterCutOff/DigiFormerAmount norm 0..1
    via the Hz bridge (both scales log; Blofeld in semitone steps around 440 Hz @ raw 64)."""
    raw = max(0, min(127, raw))
    logf = math.log10(BLOFELD_CUTOFF_ANCHOR_HZ) \
        + (raw - BLOFELD_CUTOFF_ANCHOR_RAW) / 12.0 * math.log10(2.0)
    x = (logf - IRIDIUM_CUTOFF_LOG_A) / IRIDIUM_CUTOFF_LOG_B
    return max(0.0, min(1.0, x))


# Blofeld manual: the filter starts to self-oscillate above resonance raw 113;
# the Iridium starts at 100 % resonance. Linear norm() only reached 0.89 there,
# so the Iridium stayed below self-oscillation for raw 113-126. Calibrate the
# threshold: raw 113 -> 1.0, raw 127 clamps to 1.0.
BLOFELD_RESO_SELF_OSC_RAW = 113.0


# F5 (param survey 2026-12-01): the IR compresses the low end (+6.0 dB @ raw 32),
# so the old linear raw/113 under-mapped it. Anchors boost the low end and
# plateau at 0.72 from raw ~80 (>=80 was sweep edge). raw >= 113 keeps 1.0 so
# self-oscillation survives (BLOFELD_RESO_SELF_OSC_RAW above).
RESO_ANCHORS = ((0, 0.263), (32, 0.50), (64, 0.717), (112, 0.72),
                (BLOFELD_RESO_SELF_OSC_RAW, 1.0), (127, 1.0))


def blofeld_reso_norm(raw) -> float:
    """Blofeld filter resonance raw 0..127 -> Iridium FilterNReso norm 0..1 (F5 anchors)."""
    return _anchor_norm(raw, RESO_ANCHORS)


def filter_keytrack_norm(raw) -> float:
    """Blofeld filter keytrack raw 0..127 -> Iridium FilterNKeytrack norm 0..1.

    Blofeld: -200%..+196% (64 = 0%, offset binary, ASYMMETRIC: 64 steps down
    for -200%, 63 steps up for +196%). Iridium: -200%..+200% (0.5 = 0%, symmetric).
    FIX 2026-12: norm(raw) was wrong — raw 64 mapped to 0.504 (+1.6% instead of 0%),
    raw 96 (+100%) mapped to 0.756 (+102.4%). Piecewise-linear map:
      raw 0..64:   norm = (raw/64) * 0.5            (-200%..0%)
      raw 64..127: norm = 0.5 + ((raw-64)/63)*0.49  (0%..+196%)
    Anchors: raw 64 -> 0.5000 (0%), raw 96 -> 0.7489 (+100%), raw 127 -> 0.9900 (+196%).
    """
    raw = max(0, min(127, int(raw)))
    if raw <= 64:
        return (raw / 64.0) * 0.5
    return 0.5 + ((raw - 64) / 63.0) * 0.49


# Envelope time calibration (measured live 2026-11-22 with the clean test patch,
# Lin curves, 10-90 % attack / -20 dB decay). The Blofeld times and the Iridium
# norm are both non-linear; the old raw/127 mapping was up to ~3x off.
ENVELOPE_TIME_ANCHORS = {
    "attack": [(0, 0.0), (16, 0.0), (32, 0.02), (48, 0.10), (64, 0.22),
               (80, 0.38), (96, 0.52), (112, 0.54), (127, 0.55)],
    "decay": [(0, 0.0), (16, 0.15), (32, 0.29), (48, 0.32), (64, 0.35),
              (80, 0.47), (96, 0.58), (112, 0.60), (127, 0.60)],
}


def _anchor_norm(raw, anchors, extrapolate_high=False) -> float:
    """Piecewise-linear anchor table raw -> norm (CALIBRATE.md §1.5 anchor style).

    extrapolate_high: beyond the last anchor continue with the last segment's
    slope (clamped to 1.0) - for curves whose top end is unmeasured but the
    direction is known (e.g. T3 release: "lengthen tail for raw >= 96").
    """
    raw = float(raw)
    if raw <= anchors[0][0]:
        return anchors[0][1]
    for (x0, y0), (x1, y1) in zip(anchors, anchors[1:]):
        if raw <= x1:
            if x1 == x0:
                return y1
            return y0 + (y1 - y0) * (raw - x0) / (x1 - x0)
    if extrapolate_high and len(anchors) >= 2:
        (x0, y0), (x1, y1) = anchors[-2], anchors[-1]
        return min(1.0, y1 + (y1 - y0) * (raw - x1) / max(1, x1 - x0))
    return anchors[-1][1]


def envelope_time_norm(stage: str, raw) -> float:
    """Blofeld envelope time raw 0..127 -> Iridium norm (measured anchors)."""
    return _anchor_norm(raw, ENVELOPE_TIME_ANCHORS[stage])


# ---- Param-survey anchor curves (campaign 2026-11-28..12-01, shipped in 0.7.0) ----
# Source: CALIBRATE.md §2 master table + journal consolidated per-row reference
# (docs/research/PARAM-SURVEY-2026-11-28.md); fix queue: TODO_MEASURE.md §0.
# T6 LFO free speed: norm() was 2-4x too slow; anchors from the A7 curves.
# Below raw 20 clamped (slowest measured point); above raw 60 extrapolated and
# clamped to 1.0 (raw 70/80 are edge - the IR sweep must be extended there).
# Device-vs-Blofeld re-anchors 2026-12-06 (ab_slots_followup, full sounds,
# vibrato/centroid probes): raw 35 -> bf ~1.6 Hz (A002 Random; the old interp
# ran ~+18% too fast - consistent with Q1's raw-36 note), raw 50 -> bf 5.29 Hz
# (E002; old 0.467 ran 4.70 = -11%), raw 58 -> bf 9.63 Hz (A001; old 0.535 ran
# 8.14 = -16%). The device LfoNSpeed axis is log-linear (~8.1 ln-Hz per param
# unit), so the true anchors spread wider than the old line above raw 40.
LFO_SPEED_ANCHORS = ((20, 0.247), (30, 0.316), (35, 0.334), (40, 0.396),
                     (50, 0.481), (58, 0.555), (60, 0.574))


def lfo_speed_norm(raw) -> float:
    """Blofeld LFO free speed raw -> Iridium LfoNSpeed norm (T6 anchors)."""
    return _anchor_norm(raw, LFO_SPEED_ANCHORS, extrapolate_high=True)


# L2 MainVolume: the Iridium scale is ~2x compressive vs norm()
MAINVOLUME_ANCHORS = ((0, 0.0), (32, 0.338), (64, 0.463), (96, 0.562), (127, 0.649))


def main_volume_norm(raw) -> float:
    """Blofeld Amplifier Volume raw -> Iridium MainVolume norm (L2 anchors)."""
    return _anchor_norm(raw, MAINVOLUME_ANCHORS)


# T3 AmpEnv release: the IR was ~2x too fast; raw 96/127 unmeasured (4.5 s capture
# window) -> extrapolate the tail upward instead of clamping it short.
AMP_RELEASE_ANCHORS = ((0, 0.29), (32, 0.31), (64, 0.50))


def amp_release_norm(raw) -> float:
    """Blofeld AmpEnv Release raw -> Iridium AmpEnvRelease norm (T3 anchors)."""
    return _anchor_norm(raw, AMP_RELEASE_ANCHORS, extrapolate_high=True)


# F7 Unisono Detune: low-detune boost (bf width 1.39 Hz @ raw 16 vs irr 0.43 Hz
# @ norm 0.25; raw 127 -> 1.0 = 9.04 Hz, the swept edge)
UNISON_DETUNE_ANCHORS = ((0, 0.10), (16, 0.36), (32, 0.54), (64, 0.76), (127, 1.0))


def unison_detune_norm(raw) -> float:
    """Blofeld Unisono Detune raw -> Iridium UnisonoDetune / OscNWaveformSpread (F7)."""
    return _anchor_norm(raw, UNISON_DETUNE_ANCHORS)


# L8: the IR reverb decays ~30 % faster than the Blofeld at norm(100)
# (slopes -11.4 vs -8.6 dB/s) -> ReverbTime = norm(raw) * 1.3, clamped to 1.0.
REVERB_TIME_FACTOR = 1.3


# Iridium oscillator Sync is a CONTINUOUS amount (device UI: 0..36 semitones, the
# qpat value is normalized 0..1), not a switch. The Blofeld only has on/off hard
# sync, so pick a moderate amount: 0.25 (~9 semitones) was tuned by ear on
# Don Solaris E016 ("P1 Sync", Iridium slot 215) - 1.0 was far too extreme.
SYNC_AMOUNT = 0.25

# ---- Arpeggiator: Blofeld SDATA 311..358 -> Iridium arp keys ----
# Design: docs/research/ARPEGGIATOR-DESIGN-2026-11-28.md; backlog: TODO.md §2 (Phase 1).
# P4 (stale v8 template enums, design §3.4): every arp ENUM key is written explicitly
# on EVERY conversion, even for arp-off sounds (template PlayerMode=0 reads 'Off' at
# runtime). Continuous keys keep the template value in Phase 1 (ArpGate, TODO §2).
# Blofeld Direction (317) -> Iridium ArpAlgo runtime enum; the Alt Up/Down
# boundary-note repeat is unresolved (Q5/ARP-M5): 2/4 (no repeat) chosen, 3/5 possible.
ARP_ALGO = {0: (0.0, "Up"), 1: (1.0, "Down"), 2: (2.0, "Up^Down"), 3: (4.0, "DownvUp")}
# Verified runtime ArpStepLength indices (design §3.1), keyed by clock length in
# beats (quarter note = 1); the full runtime list is ARP-M1/M3 (Q2).
ARP_STEP_LENGTH_VERIFIED = {0.5: (7.0, "1/8"), 0.25: (10.0, "1/16")}


def _clock_beats(label: str) -> float:
    """Blofeld clock label (blofeld_dump.ARP_CLOCKS) -> length in beats (quarter = 1)."""
    m = re.match(r"^(\d+(?:\.\d+)?)\s*bars?$", label)
    if m:
        return float(m.group(1)) * 4.0
    m = re.match(r"^1/(\d+)(T|\.)?$", label)
    if m:
        beats = 4.0 / int(m.group(1))
        if m.group(2) == "T":
            beats *= 2.0 / 3.0       # triplet
        elif m.group(2) == ".":
            beats *= 1.5             # dotted
        return beats
    return 0.25                      # unknown label -> assume 1/16


def arp_step_length(clock_label) -> tuple[float, str, list[str]]:
    """Clock label -> (ArpStepLength runtime index, display, unmapped notes)."""
    label = clock_label if isinstance(clock_label, str) else ""
    beats = _clock_beats(label) if label else 0.25
    for anchor, (idx, lab) in ARP_STEP_LENGTH_VERIFIED.items():
        if abs(beats - anchor) < 1e-9:
            return idx, lab, []
    anchor = min(ARP_STEP_LENGTH_VERIFIED, key=lambda a: abs(math.log(beats / a)))
    idx, lab = ARP_STEP_LENGTH_VERIFIED[anchor]
    note = (f"Arpeggiator Clock {label!r} -> ArpStepLength {lab} (nearest verified "
            f"anchor; full runtime table = ARP-M1/M3)")
    return idx, lab, [note]


def arp_overrides(p: dict, sdata) -> tuple[dict, list]:
    """Blofeld arpeggiator (SDATA 311..358) -> Iridium arp keys. Phase 1 (TODO.md §2).

    Returns (overrides, unmapped_notes). All arp enum keys are always written (P4).
    """
    ov: dict[str, tuple[float, str]] = {}
    notes: list[str] = []

    def setp(key, value, display=""):
        ov[key] = (float(value), display)

    def as_int(v, default=0):
        return int(v) if isinstance(v, (int, float)) else default

    mode = as_int(p.get("Arpeggiator Mode"))
    arp_on = mode != 0
    # Enable block (SDATA 311): off -> (ArpOn 0, Latch 0); on -> (1, 0);
    # One Shot -> on + note; Hold -> (1, 1). PlayerMode=1 'Arp' is ALWAYS written
    # (P4: the v8 template value 0 reads 'Off' under the runtime enum).
    setp("PlayerMode", 1.0, "Arp")
    if mode == 3:                       # Hold
        setp("ArpOn", 1.0, "Active")
        setp("Latch", 1.0, "On")
    elif arp_on:
        setp("ArpOn", 1.0, "Active")
        setp("Latch", 0.0, "Off")
        if mode == 2:                   # One Shot
            notes.append("Arpeggiator Mode One Shot -> continuous arp (single pass not "
                         "representable, ARP-M9)")
    else:
        setp("ArpOn", 0.0, "Off")
        setp("Latch", 0.0, "Off")

    # Direction (317) -> ArpAlgo
    algo = ARP_ALGO.get(as_int(p.get("Arpeggiator Direction")), ARP_ALGO[0])
    setp("ArpAlgo", algo[0], algo[1])
    # Octave (316) -> ArpOct, clamped to the 4-oct runtime maximum (Q8)
    oct_raw = as_int(p.get("Arpeggiator Octave"))
    setp("ArpOct", float(min(oct_raw, 3)), f"{min(oct_raw, 3) + 1} oct")
    if oct_raw > 3:
        notes.append(f"Arpeggiator Octave raw {oct_raw} ({oct_raw + 1} oct) clamped to 4 oct")
    # Sort Order (318) -> ArpSortOrder, identity 0..5 (label -> index)
    sort = p.get("Arpeggiator Sort Order", "as played")
    sort_idx = ARP_SORT.index(sort) if isinstance(sort, str) and sort in ARP_SORT else 0
    setp("ArpSortOrder", float(sort_idx), sort if isinstance(sort, str) else "as played")
    # Velocity (319) -> ArpVeloMode, identity 0..2; fixed velocities unmappable
    velo = p.get("Arpeggiator Velocity", "Each Note")
    velo_idx = ARP_VEL.index(velo) if isinstance(velo, str) and velo in ARP_VEL else 0
    if velo_idx >= 3:
        notes.append(f"Arpeggiator Velocity {velo!r} (fixed velocity) not representable "
                     f"-> Each Note")
        velo_idx = 0
    setp("ArpVeloMode", float(velo_idx), ARP_VEL[velo_idx])
    # Clock (314) -> ArpStepLength via the note-value bridge
    idx, lab, step_notes = arp_step_length(p.get("Arpeggiator Clock", "1/16"))
    setp("ArpStepLength", idx, lab)
    notes += step_notes
    # Pattern (312): only off -> '1' in Phase 1; ROM/user-pattern bridge = ARP-M6
    pat = as_int(p.get("Arpeggiator Pattern"))
    setp("ArpPattern", 0.0, "'1'")
    if pat:
        notes.append(f"Arpeggiator Pattern {pat} -> '1' (pattern bridge = ARP-M6)")
    # Ptn Reset (322) + Ptn Length (323) -> ArpReset (raw 1..15 = limits 2..16)
    reset = as_int(p.get("Arpeggiator Ptn Reset"))
    plen = as_int(p.get("Arpeggiator Ptn Length"))
    if not reset:
        setp("ArpReset", 0.0, "Off")
    elif plen == 0:
        setp("ArpReset", 0.0, "Off")
        notes.append("Arpeggiator Ptn Length 1 with Ptn Reset on -> ArpReset Off "
                     "(Iridium limit minimum is 2)")
    else:
        setp("ArpReset", float(plen), f"Limit {plen + 1}")
    # Timing Factor (320) -> ArpSwing stays neutral 0.5 (per-step swing not representable)
    setp("ArpSwing", 0.5, "0.5 (no shuffle)")
    tf = as_int(p.get("Arpeggiator Timing Factor"))
    if tf:
        notes.append(f"Arpeggiator Timing Factor {tf} not mapped (per-step swing not "
                     f"representable; ArpSwing stays neutral)")
    # Length (315) -> ArpGate: Phase 1 writes nothing (template value stays), note only
    if arp_on:
        notes.append(f"Arpeggiator Length raw {as_int(p.get('Arpeggiator Length'))} "
                     f"(gate/duty-cycle curve uncalibrated, ARP-M4)")
        notes.append(f"Arpeggiator Tempo raw {as_int(p.get('Arpeggiator Tempo'))} not "
                     f"converted (device-global TimeBpm side effect; TODO.md §5, ARP-M7/M8)")
    # 32 step bytes (327..358): one grouped note, only if non-default or arp on
    if sdata is not None and len(sdata) >= 359:
        steps = list(sdata[327:359])
    else:
        steps = [as_int(p.get(f"Arp Pattern Step/Glide/Accent {i}")) for i in range(1, 17)] \
              + [as_int(p.get(f"Arp Pattern Timing/Length {i}")) for i in range(1, 17)]
    if arp_on or any(b != 0 for b in steps):
        notes.append("Arp user pattern (32 step bytes) not convertible - no user patterns "
                     "on the Iridium (ROM best-fit bridge = ARP-M6)")
    return ov, notes


def blofeld_to_qpat_params(parsed: dict) -> tuple[dict, list]:
    """parsed: blofeld_dump.parse_sndd(). -> (overrides, unmapped)

    overrides: {qpat_key: (value_float, display_str)}
    """
    p = parsed["params"]
    sdata = parsed["sdata"]
    ov: dict[str, tuple[float, str]] = {}
    unmapped: list[str] = []

    def setp(key, value, display=""):
        ov[key] = (float(value), display)

    def mrow(slot: int, s_disp: str, ctrl_disp: str | None, d_disp: str, amt,
             ca: float | None = None) -> None:
        """One Iridium matrix row; ctrl_disp -> MatrixControlN (row 'Ctrl', e.g. Wheel
        for Blofeld LFOx*MW products, 2026-11-21).

        ca=None: normal row. ca=float: PRODUCT row (Blofeld Modifier A x B,
        2026-12-06): MatrixAmount stays neutral 0.5 (no constant term - the
        Blofeld product is silent when the controller rests) and ca carries
        the row amount in the ControlAmount.

        A/B 2026-12-02 (E001/200, E002/201, E086/285): the scalings the converter
        hardcoded at "full" were audibly too strong, and MatrixControlAmount is
        BIPOLAR-centered (0.5 = 0% display; factory Wheel-ctrl rows sit at
        0.54..0.73, the v15 default is 0.5).
        - Ctrl rows: ControlAmount 1.0 (+100%) -> 0.375 (-25% display, user ear).
          (0.7.1 wrote 0.25, which the device shows as -50%.)
        - WF{n} Warp rows (PWM/PW-Wave): the Iridium warp acts many times
          stronger than the Blofeld pulse-width modulation -> compress the
          bipolar amount around the 0.5 center by 0.25 (E001 LFO2->WF1 Warp:
          display 96% -> 24%).
        - Wheel as the row SOURCE: the M1 pitch-calibrated amount curve
          over-blows wheel rows ~4x (E001: Wheel->Cutoff raw 18 = -89% display,
          ear verdict -22%) -> quarter the deviation as well. Warp targets keep
          the warp scale (no double quartering).
        """
        setp(f"MatrixSrc{slot}", MATRIX_SRC[s_disp], s_disp)
        if ctrl_disp:
            setp(f"MatrixControl{slot}", MATRIX_SRC[ctrl_disp], f"Ctrl {ctrl_disp}")
            if ca is not None:
                setp(f"MatrixControlAmount{slot}", ca, "product depth")
            else:
                setp(f"MatrixControlAmount{slot}", MATRIX_CTRL_AMOUNT, "-25%")
        setp(f"MatrixDst{slot}", MATRIX_DST[d_disp], d_disp)
        if re.fullmatch(r"WF[123] Warp", d_disp):
            amt = 0.5 + WF_WARP_AMOUNT_SCALE * (amt - 0.5)
        elif s_disp == "Wheel" and ca is None:
            amt = 0.5 + WHEEL_SRC_AMOUNT_SCALE * (amt - 0.5)
        setp(f"MatrixAmount{slot}", 0.5 if ca is not None else amt)
        setp(f"MatrixOnOff{slot}", 1.0, "Active")

    def mrow_resolved(row: int, s_disp: str, ctrl_disp: str | None, product,
                      d_disp: str, raw_amt,
                      plain_amt: float | None = None) -> None:
        """Emit a matrix row for one _resolve_mod_source result: exact
        modifier product ('product': amount in the ControlAmount), LFO x
        {MW, Pressure} wheel product ('mw': A neutral, CA from the wheel
        scale) or a normal row (amt_bipolar)."""
        if product == "product":
            mrow(row, s_disp, ctrl_disp, d_disp, 0.5,
                 ca=modifier_product_ca(raw_amt))
        elif product == "mw":
            mrow(row, s_disp, ctrl_disp, d_disp, 0.5,
                 ca=modwheel_product_ca(raw_amt))
        else:
            if plain_amt is None:
                plain_amt = amt_bipolar(raw_amt)
            mrow(row, s_disp, ctrl_disp, d_disp, plain_amt)

    # --- oscillators ---
    shape_raw_idx = [8, 24, 40]     # SDATA indices OscN Shape
    oct_idx = [1, 17, 33]
    semi_idx = [2, 18, 34]
    osc_is_wavetable = {}
    oct_excess: dict[int, float] = {}  # semitones beyond the CoarsePitch enum (0..48)
    for n in (1, 2, 3):
        raw_shape = sdata[shape_raw_idx[n - 1]]
        # get the shape label from the parsed params
        shape_label = p[f"Osc {n} Shape"]
        if isinstance(shape_label, str) and shape_label in BLOFELD_SHAPE_TO_IRIDIUM:
            otype, wf = BLOFELD_SHAPE_TO_IRIDIUM[shape_label]
        elif raw_shape >= 5:
            otype, wf = "Wavetable", None
        else:
            otype, wf = "Off", None
        osc_is_wavetable[n] = (otype == "Wavetable")
        setp(f"Osc{n}Type", OSC_TYPE[otype], otype)
        if wf:
            setp(f"Osc{n}WaveformShape", WF_SHAPE[wf], wf)
        if otype == "Wavetable":
            # wavetable selection: Blofeld wavetable name -> Iridium OscN WavetableTable ID
            # (IDs v14 from own OS4 exports, e.g. MalletSyn -> 2 "Mallet Syn").
            # Without a bridge entry the template table (0 "Resonant") stays.
            tbl = BLOFELD_WAVETABLE_TO_IRIDIUM.get(shape_label if isinstance(shape_label, str) else "")
            if tbl is not None:
                setp(f"Osc{n}WavetableTable", tbl, shape_label)
            else:
                unmapped.append(f"Osc {n} Wavetable {shape_label!r} (no Iridium equivalent)")
            # on the Blofeld, "Pulsewidth" of a wavetable osc is the wave position
            setp(f"Osc{n}WavetablePosition", norm(p[f"Osc {n} Pulsewidth"]))
            setp(f"Osc{n}WavetableBrilliance", norm(p[f"Osc {n} Brilliance"]))
        else:
            # Blofeld manual: pulsewidth only acts on shape 'Pulse' (raw 0 = <1%,
            # raw 127 = 50%); on Saw/Triangle/Sine "this parameter has no function".
            # On the Iridium, WaveformPW is the warp and acts ALSO on Saw ->
            # keep it neutral 0.5 there, otherwise a saw becomes a square wave
            # (finding 2026-11-14: A001 PW raw 100 -> norm=0.7874 = square instead of saw).
            # The *0.5 for Pulse is because Blofeld raw 127 already means 50% duty.
            if shape_label == "Pulse":
                setp(f"Osc{n}WaveformPW", norm(p[f"Osc {n} Pulsewidth"]) * 0.5, "")
            else:
                setp(f"Osc{n}WaveformPW", 0.5, "neutral (Blofeld PW has no function)")
            # Kernels count (OS4 shows WaveformDesity as "Kernels"): the Blofeld has no
            # kernel parameter -> 0.0 = 1 wave, no copies. Template default 0.22 made
            # A001 OSC2 run as "Kernels 2.5" (finding 2026-11-14).
            setp(f"Osc{n}WaveformDesity", 0.0, "1 kernel (off)")
            # WaveformSpread: the Iridium Waveform osc is a 4-voice cluster and
            # Spread detunes those voices. The template values (0.25/0.356/0.38)
            # fattened EVERY converted osc into a cluster and drowned the
            # Blofeld's inter-oscillator beating (A001: 1.45/2.9 Hz at C4/C5,
            # measured 2026-11-26, docs/research/A001-LFO-2026-11-26.md).
            # The Blofeld only spreads voices in unison mode -> 0.0 otherwise.
            # Unisono Detune -> spread shares the F7 anchor curve (joint mapping)
            n_uni = unison_count(p.get("Allocation/Unisono", 0))
            if n_uni > 1:
                setp(f"Osc{n}WaveformSpread", unison_detune_norm(p.get("Unisono Detune", 0)),
                     f"unison {int(n_uni) + 1} voices")
            else:
                setp(f"Osc{n}WaveformSpread", 0.0,
                     "single voice per osc (Blofeld has no spread in poly/mono)")
        # CoarsePitch: Blofeld Octave (raw 64 = 8', steps of 12; raw > 64 = higher octave)
        # ATTENTION sign: raw 52 = -12 semi (16'), raw 76 = +12 semi (4')!
        # (old: 64 - raw gave +12 instead of -12 for Osc3 raw 52, one octave too high)
        oct_up = (sdata[oct_idx[n - 1]] - 64) / 12.0
        semi = sdata[semi_idx[n - 1]] - 64
        total_semi = 12.0 * oct_up + semi
        cp = 24.0 + total_semi
        # Iridium CoarsePitch enum is 0..48 = -24..+24 semi (param-info pid 1391,
        # verified live 2026-11-21); 2' (+24) is the max. Beyond that (e.g. A008
        # Osc1 1' = +36 semi) clamp and shift the excess via matrix Constant->OscN Pitch.
        if cp > 48.0:
            oct_excess[n] = cp - 48.0
            cp = 48.0
        elif cp < 0.0:
            oct_excess[n] = cp  # negative
            cp = 0.0
        setp(f"Osc{n}CoarsePitch", cp, f"{total_semi:+.0f} semi")
        # Detune is bipolar around raw 64 (Blofeld: +/-64 cent) -> center at 0.5 on the
        # Iridium, NOT norm(raw) (old: A008 Osc1 Detune 126 -> 0.992 ~ full range instead
        # of near-center). The Iridium cent-per-norm scale is a live-calibration TODO
        # (audio pitch sweep, see plan 2026-11-18); divisor 254 assumes +/-127 cent range.
        setp(f"Osc{n}FinePitch", fine_pitch_norm(p[f"Osc {n} Detune"]), "")
        setp(f"Osc{n}Vol", norm(p[f"Mixer Osc {n} Level"]), "")
        # Extra per-waveform semitone offsets. The template shipped Osc2 slot 2 and
        # Osc3 slot 1 as 0 (= -12 semitones) and the converter never touched them, so
        # those oscillators ran an octave low (verified live 2026-11-22: A020 Osc3
        # coarse +0 sounded -12; slots = 12 restored the octave, score 30 -> 63).
        # The Blofeld semitone is already part of CoarsePitch -> all slots neutral.
        for _slot in (1, 2, 3, 4):
            setp(f"Osc{n}WaveformSemitone{_slot}", 12.0, "+0")
        # Pan: the Blofeld has NO osc pan - 'Mixer Osc N Balance' is the F1/F2 share
        # (MAPPING-MASTER), not a stereo pan. Mapped wrongly, Pan 0.0 = hard left
        # on the Iridium (user finding 2026-11-15, stereo image, e.g. A043 Balance=0).
        # -> Pan always center; Balance goes to the unmapped log below.
        setp(f"Osc{n}Pan", 0.5, "center (Blofeld Balance is F1/F2 share, not pan)")
        for k in ("Bend Range", "Keytrack", "Limit WT"):
            unmapped.append(f"Osc {n} {k}")
        # FM/PWM Source+Amount are NOT unmapped here anymore: they are mapped as
        # matrix rows >= 21 in the hard-wired block below (2026-11-21, A007 @ 206);
        # only truly unmappable ones land in unmapped there.
        # 'Mixer Osc N Balance' is the F1/F2 share -> OscNDestination (see the
        # routing loop below; the earlier version left it unmapped).
        if otype != "Wavetable":
            unmapped.append(f"Osc {n} Brilliance")
    # Hard sync (P1-1, ANALYSIS-2026-11-15): Blofeld "Osc 2 Sync to O3" -> Osc2WaveformSync
    # (A071/A008 had sync=1 and landed unmapped -> "no sync on the Iridium").
    if p.get("Osc 2 Sync to O3"):
        setp("Osc2WaveformSync", SYNC_AMOUNT, f"Sync {SYNC_AMOUNT:.2f}")
    # --- Mixer-Noise -> freier Iridium-Osc als Noise-Quelle (2026-11-20) ---
    # Blofeld "Mixer Noise Level/Balance/Colour" hat keinen direkten qpat-Key; der
    # Iridium hat keinen eigenen Noise-Mixer-Eintrag, aber ein Osc KANN Noise sein
    # (OscNType=Waveform + WaveformShape White/Pink). Nur einen FREIEN Osc-Slot
    # verwenden (bevorzugt Osc3) - einen klingenden Osc nie ueberschreiben.
    # Colour: <=64 dunkler -> Pink, >64 -> White. Balance = F1/F2-Anteil (nicht Pan).
    noise_level = p.get("Mixer Noise Level", 0)
    noise_osc = None
    if noise_level:
        # frei = Osc aus (Shape off) ODER stumm (Mixer Osc N Level == 0)
        free = next((n for n in (3, 2, 1)
                     if ov.get(f"Osc{n}Type", (None,))[0] == OSC_TYPE["Off"]
                     or p.get(f"Mixer Osc {n} Level", 127) == 0), None)
        noise_osc = free
        if free is None:
            unmapped.append("Mixer Noise Level (all 3 oscillators in use - "
                            "no free Iridium osc slot)")
        else:
            colour = p.get("Mixer Noise Colour", 64)
            white = colour > 64
            setp(f"Osc{free}Type", OSC_TYPE["Waveform"], "Waveform (noise)")
            setp(f"Osc{free}WaveformShape", 5.0 if white else 4.0,
                 "White Noise" if white else "Pink Noise")
            setp(f"Osc{free}Vol", noise_level_norm(noise_level))
            setp(f"Osc{free}Pan", 0.5, "center (Balance is F1/F2 share, not pan)")
    # (Osc Pitch Source/Amount now mapped as matrix slot -> Pitch, see below)

    # --- glide / unisono ---
    setp("GlideOnOff", 1.0 if p.get("Glide") else 0.0, "On" if p.get("Glide") else "Off")
    # Glide Rate time-calibrated (log scale), not linear: norm() mapped too high (see above)
    _gr = p.get("Glide Rate", 0)
    setp("GlideRate", glide_rate_norm(_gr), f"~{blofeld_glide_seconds(_gr):.3f}s")
    # Blofeld Glide Mode -> Iridium GlideType (only Onset/Legato exist).
    # Portamento/fingered are representable; Glissando/fingered G need stepped
    # semitone glide, which the Iridium cannot do -> continuous approximation.
    glide_mode = p.get("Glide Mode")
    if isinstance(glide_mode, str) and glide_mode in GLIDE_MODE_TO_IRIDIUM:
        gtype = GLIDE_MODE_TO_IRIDIUM[glide_mode]
        setp("GlideType", gtype, "Legato" if gtype else "Onset")
        if glide_mode in ("Glissando", "fingered G"):
            unmapped.append(
                f"Glide Mode {glide_mode!r}: stepped glide approximated as continuous")
    else:
        setp("GlideType", 0.0, "Onset")
    # UnisonoCount is an enum (runtime param-info 3691: 0=Off, 1=2 voices ... 7=8),
    # not a norm. Blofeld Allocation/Unisono = 0uuu000a (spec 4.10): bits 4-6 are the
    # voice index (0=mono/off, 1=dual ... 5=6 voices) -> same enum, see unison_count().
    # Poly/Mono: Blofeld Allocation/Unisono = 0uuu000a (spec 4.10) -> bit 0 is the
    # allocation (1 = Mono). The Iridium HAS a mono mode after all
    # (PolyMonoMode 0=Poly, 1=Mono - verified live 2026-11-22, param-info 2870);
    # older notes claiming there is none are wrong. 40 of the first 100
    # AnalogVoltage sounds are mono basses/leads.
    alloc_raw = p.get("Allocation/Unisono", 0)
    mono = bool(int(alloc_raw) & 1) if isinstance(alloc_raw, (int, float)) else False
    setp("PolyMonoMode", 1.0 if mono else 0.0, "Mono" if mono else "Poly")
    setp("UnisonoCount", unison_count(p.get("Allocation/Unisono", 0)))
    setp("UnisonoDetune", unison_detune_norm(p.get("Unisono Detune", 0)))   # F7 anchors
    # The Blofeld has neither a unison pan spread nor a unison delay; the template
    # defaults (pan 0.5, delay 0.25) would delay the Iridium voices (A4).
    setp("UnisonoPan", 0.5, "center (Blofeld has no unison pan)")
    setp("UnisonoDelay", 0.0, "no delay (Blofeld has no unison delay)")
    # Aftertouch (user decision 2026-11-18, live-verified): the Iridium reacts to
    # CHANNEL AT, but the keyboard produces POLY AT in general -> the conversion
    # targets POLY AT: AfterTouchDoPoly=1.0 ('Poly AT'; runtime enum param-info 2876:
    # 0=Mono AT, 1=Poly AT) and matrix src "After Touch"=17 (param-info 2478).
    # Earlier setting was 0.0 'Mono AT' (P0-2, ANALYSIS-2026-11-15).
    setp("AfterTouchDoPoly", 1.0, "Poly AT")

    # --- mixer extras ---
    # key is called "RingModOsc1ToOsc2" in the template/device (not "RingmodOsc12"!)
    setp("RingModOsc1ToOsc2", norm(p.get("Mixer RingMod Level", 0)))
    # Mixer Noise wird unten behandelt (freier Osc als Noise-Quelle, 2026-11-20)

    # --- Filter ---
    f1_label = p["Filter 1 Type"]
    f2_label = p["Filter 2 Type"]
    m1 = BLOFELD_FILTER_TO_IRIDIUM.get(f1_label if isinstance(f1_label, str) else "", "24dB LP")
    f1_drive = p.get("Filter 1 Drive", 0)
    if m1 == "24dB LP" and isinstance(f1_drive, (int, float)) and f1_drive > 0:
        # user decision 2026-11-22: a driven Blofeld 24 dB ladder sounds much closer
        # to the Iridium's saturating 24 dB LP than to the clean one.
        m1 = "24dB sat. LP"
    # F2 routing depends on the Blofeld "Filter Routing" (finding HANDOVER 2026-11-14):
    # serial (1): chain F1 -> F2 -> Amp. Iridium: F2 moves into the DigiFormer
    #   (routing 'Filter > Former', filter2 stage 'Off', FilterLink 'Single' -
    #   'Linked' silenced B, e.g. A008 FilterLink 7.0).
    # parallel (0): F1 and F2 parallel. Iridium: F2 stays filter 2 (Active),
    #   Former = Bypass, routing 'Parallel'.
    seriell = p.get("Filter Routing") == 1
    m2 = BLOFELD_FILTER_TO_IRIDIUM.get(f2_label if isinstance(f2_label, str) else "")
    f2_bypass = m2 is None
    # Comb-first routing (user A/B finding 2026-12-02, E050 @ slot 249): the Blofeld
    # comb filters have NO real Filter12Type pendant - the comb models live in the
    # DigiFormer. When F1 is Comb+/Comb-, the comb therefore moves into the
    # DigiFormer placed BEFORE Filter 1 (routing 'Former > Filter'), and Filter 1
    # carries F2's type instead (F2 stage 'Off'). The old mapping (F1 -> '24dB BP'
    # approximation, DF unused) lost the comb character completely.
    comb_first = isinstance(f1_label, str) and f1_label in ("Comb+", "Comb-")
    if comb_first:
        # Blofeld F1 (the comb) = first chain stage, realized as DigiFormer
        setp("DigiFormerType", DIGIFORMER_TYPE[f1_label], f1_label)
        setp("DigiFormerAmount", blofeld_cutoff_norm(p["Filter 1 Cutoff"]))
        setp("DigiFormerColor", norm(p["Filter 1 Resonance"]))  # approx: reso -> color
        if m2:
            # Filter 1 stage = Blofeld F2
            setp("Filter12Type", FILTER12_TYPE[m2], m2)
            setp("FilterState", 0.0, "Active")
        else:
            setp("FilterState", 1.0, "Bypass")  # comb only, no F2
        setp("Filter2State", FILTER2_STATE["Off"], "Off")
        setp("FilterLink", FILTER_LINK["Single"], "Single")
        setp("FilterFormerRouting", FILTER_FORMER_ROUTING["Former > Filter"], "Former > Filter")
    else:
        if m1:
            setp("Filter12Type", FILTER12_TYPE[m1], m1)
            setp("FilterState", 0.0, "Active")
        else:
            setp("FilterState", 1.0, "Bypass")  # F1 Bypass (0=Active, 1=Bypass in v14)
        if seriell:
            if f2_bypass:
                # F2 Bypass: Former bypass AND Filter2State 'Off' - 'Bypass' alone leaked
                # the dry signal past F1 (filter "too open"); see FILTER2_STATE above
                setp("DigiFormerType", DIGIFORMER_TYPE["Bypass"], "Bypass")
                setp("DigiFormerAmount", 0.0)
            else:
                former = BLOFELD_FILTER2_TO_FORMER.get(f2_label if isinstance(f2_label, str) else "", "Nave LP24")
                setp("DigiFormerType", DIGIFORMER_TYPE[former], former)
                setp("DigiFormerAmount", blofeld_cutoff_norm(p["Filter 2 Cutoff"]))  # cutoff -> amount (Hz calibration)
                setp("DigiFormerColor", norm(p["Filter 2 Resonance"]))  # approx: reso -> color
            setp("Filter2State", FILTER2_STATE["Off"], "Off")
            setp("FilterLink", FILTER_LINK["Single"], "Single")
            setp("FilterFormerRouting", FILTER_FORMER_ROUTING["Filter > Former"], "Filter > Former")
        else:
            setp("FilterFormerRouting", FILTER_FORMER_ROUTING["Parallel"], "Parallel")
            setp("DigiFormerType", DIGIFORMER_TYPE["Bypass"], "Bypass")
            setp("DigiFormerAmount", 0.0)
            if f2_bypass:
                setp("Filter2State", FILTER2_STATE["Off"], "Off")
                setp("FilterLink", FILTER_LINK["Single"], "Single")
            else:
                setp("Filter2State", FILTER2_STATE["Active"], "Active")
                # The v8 template defaults to Boost (1.0), which ignores Cutoff 2 /
                # Resonance 2. Parallel therefore needs Independent so F2 is audible
                # at all (A2, profiling 2026-11-21).
                setp("FilterLink", FILTER_LINK["Independent"], "Independent")
    if m2:
        # v14/v15 have a separate Filter2Type; writing only Filter12Type (F1) left
        # F2 on the device default 12dB LP -> "type defekt" in the parallel test.
        setp("Filter2Type", FILTER12_TYPE[m2], m2)
    if comb_first:
        # The Filter1 stage holds Blofeld F2: its cutoff/reso/velo/env belong to F2.
        setp("Filter1CutOff", blofeld_cutoff_norm(p["Filter 2 Cutoff"]))
        setp("Filter1Reso", blofeld_reso_norm(p["Filter 2 Resonance"]))
    else:
        setp("Filter1CutOff", blofeld_cutoff_norm(p["Filter 1 Cutoff"]))
        setp("Filter1Reso", blofeld_reso_norm(p["Filter 1 Resonance"]))
    setp("Filter2CutOff", blofeld_cutoff_norm(p["Filter 2 Cutoff"]))
    setp("Filter2Reso", blofeld_reso_norm(p["Filter 2 Resonance"]))
    # Env amount stays norm(raw), NOT the bipolar 0.5+0.5*norm variant of 0.6.5:
    # the A/B score preferred bipolar (+8.0), but by ear the filter envelope then
    # opens far too much (user verdict 2026-11-26: 0.6.5 sounds worse). The score
    # rewards spectral brightness, the ear does not. Reverted in 0.6.7.
    if comb_first:
        setp("Filter1EnvAmount", norm(p["Filter 2 Env Amount"]))
        setp("Filter1VeloAmount", norm(p["Filter 2 Env Velocity"]))
    else:
        setp("Filter1EnvAmount", norm(p["Filter 1 Env Amount"]))
        setp("Filter1VeloAmount", norm(p["Filter 1 Env Velocity"]))
    setp("Filter2EnvAmount", norm(p["Filter 2 Env Amount"]))
    setp("Filter2VeloAmount", norm(p["Filter 2 Env Velocity"]))
    fe = "Filter Envelope"
    for bk, ik in (("Attack", "Filter1EnvAttack"), ("Decay", "Filter1EnvDecay"),
                   ("Sustain", "Filter1EnvSustain"), ("Release", "Filter1EnvRelease")):
        value = (envelope_time_norm(bk.lower(), p[f"{fe} {bk}"])
                 if bk in ("Attack", "Decay") else norm(p[f"{fe} {bk}"]))
        setp(ik, value, f"{p[f'{fe} {bk}']} raw")
        setp(ik.replace("Filter1", "Filter2"), value, f"{p[f'{fe} {bk}']} raw")
    # (filter routing/keytrack/mod mapped above; drive/curve/FM/pan unmapped)

    # --- amp ---
    setp("MainVolume", main_volume_norm(p.get("Amplifier Volume", 127)))  # L2 anchors
    setp("LayerVolume", 1.0)
    # KeyboardOctOffset: the Iridium sounds one octave BELOW the Blofeld at the
    # same MIDI note with offset 3 (neutral). +1 (enum 4) compensates — verified
    # live 2026-12-08, E010 @ slot 209: C3 on both, offset 3 = one octave too low,
    # offset 4 = match, offset 5 = one octave too high. Enum (param-info pid 3690):
    # 0=-3, 1=-2, 2=-1, 3=0, 4=+1, 5=+2, 6=+3.
    setp("KeyboardOctOffset", 4.0, "+1 oct (Blofeld/Iridium base-octave compensation)")
    amp_velo = p.get("Amplifier Velocity", 64)
    if not isinstance(amp_velo, (int, float)):
        amp_velo = 64
    # AmpVelo is unipolar 0..127 -> norm. ATTENTION bipolar trap: matrix amounts are
    # centered at 0.5 (0.5 = neutral) -> Vel->Volume needs 0.5 + 0.5*norm (64 -> 0.75),
    # which is why the matrix slot below does NOT use amt_bipolar()
    setp("AmpVeloAmount", norm(amp_velo))
    ae = "Amplifier Envelope"
    for bk, ik in (("Attack", "AmpEnvAttack"), ("Decay", "AmpEnvDecay"),
                   ("Sustain", "AmpEnvSustain"), ("Release", "AmpEnvRelease")):
        value = (envelope_time_norm(bk.lower(), p[f"{ae} {bk}"]) if bk in ("Attack", "Decay")
                 else amp_release_norm(p[f"{ae} {bk}"]) if bk == "Release"   # T3 anchors
                 else norm(p[f"{ae} {bk}"]))
        setp(ik, value, f"{p[f'{ae} {bk}']} raw")

    # --- env 3/4 -> FreeEnv1/2 ---
    for n, base in ((3, "FreeEnv1"), (4, "FreeEnv2")):
        for bk, ik in (("Attack", f"{base}Attack"), ("Decay", f"{base}Decay"),
                       ("Sustain", f"{base}Sustain"), ("Release", f"{base}Release")):
            value = (envelope_time_norm(bk.lower(), p[f"Envelope {n} {bk}"])
                     if bk in ("Attack", "Decay") else norm(p[f"Envelope {n} {bk}"]))
            setp(ik, value, f"{p[f'Envelope {n} {bk}']} raw")

    # --- envelope curves: Attack = Lin, Decay/Release = Exp (user decision 2026-12-08,
    # supersedes 2026-11-22 RC attack). Blofeld Envelope Mode 0 = linear attack;
    # RC attack sounded wrong on A/B (E010 @ 209). Decay/Release stay Exp — all-Lin
    # made releases audibly too long. Curve enum (factory qpats): 0=Exp, 1=RC, 2=Lin.
    for grp in ("AmpEnv", "Filter1", "Filter2", "FreeEnv1", "FreeEnv2", "FreeEnv3"):
        setp(f"{grp}AttackCurve", 2.0, "Lin")
        setp(f"{grp}DecayCurve", 0.0, "Exp")
        setp(f"{grp}ReleaseCurve", 0.0, "Exp")

    # --- LFO ---
    # ATTENTION key names: template/device know "Lfo1Speed" (lowercase), NOT "LFO1Speed"!
    # (wrong: LFO1Speed -> own key, device ignores it, LFO ran on template default
    # 0.5 -> audible tremolo, e.g. A022 slot 14 LFO2->Volume). Also: the Blofeld has
    # TWO separate sync switches per LFO (SysEx sound data section, SDATA
    # 163/175/187 vs 164/176/188) - conflating them made 103 bank LFOs run tempo-synced that are
    # not (user finding 2026-12-02, E005 @ slot 204: Sine 53, clocked off ->
    # Iridium Sync On):
    #   "LFO N Sync"    = ONE LFO for all voices (manual: "alle LFOs der Stimmen
    #                     verhalten sich wie ein einziger") -> LfoNGlobal
    #                     (0 = Poly per voice, 1 = Global; factory enum scan).
    #   "LFO N Clocked" = TEMPO sync; the speed raw is a clock index then
    #                     (SysEx doc 4.6, bars/cycle, e.g. raw 14 = 512 bars =
    #                     practically static) -> LfoNSync + SyncRatio.
    # Iridium: LfoN Sync + SyncRatio (beats/cycle, index) + Speed (free only).
    for n in (1, 2, 3):
        raw = sdata[161 + (n - 1) * 12]  # LFO N Speed (Clock-Index)
        clocked = p.get(f"LFO {n} Clocked", 0)   # tempo sync (SDATA 164/176/188)
        key_sync = p.get(f"LFO {n} Sync", 0)    # shared LFO for all voices (163/175/187)
        setp(f"Lfo{n}Sync", 1.0 if clocked else 0.0, "On" if clocked else "Off")
        setp(f"Lfo{n}Global", 1.0 if key_sync else 0.0,
             "Global" if key_sync else "Poly")
        if clocked:
            beats = blofeld_lfo_clock_beats(raw)
            idx = iridium_sync_ratio_index(beats)
            setp(f"Lfo{n}SyncRatio", float(idx), f"{beats:.2f} beats")
            setp(f"Lfo{n}Speed", norm(raw))      # clocked: free-speed axis unused (T8 open)
        else:
            setp(f"Lfo{n}Speed", lfo_speed_norm(raw))   # T6 Hz-bridge anchors
        shape = p.get(f"LFO {n} Shape")
        if isinstance(shape, str) and shape in BLO_LFO_SHAPE_TO_IRIDIUM:
            setp(f"Lfo{n}Shape", BLO_LFO_SHAPE_TO_IRIDIUM[shape], shape)
        setp(f"Lfo{n}Phase", norm(p.get(f"LFO {n} Start Phase", 64)))
        setp(f"Lfo{n}Delay", norm(p.get(f"LFO {n} Delay", 0)))
        # Blofeld Fade is bipolar -64..+63 (raw 64 = 0): positive fades the LFO
        # in, negative fades it out. The Iridium has separate LfoNAttack/Decay.
        # CRITICAL (measured 2026-11-22 on E090 @ slot 289): LfoNDecay = 0 kills
        # the LFO output completely - a mod matrix "LFO2 -> Pitch" row produced a
        # flat pitch (flux 0.37) with 0.0 and a real vibrato (flux 1.01) with 1.0.
        # 1.0 is also the value in every factory/template qpat. So Decay is a
        # level/fade-out amount where 1.0 = no fade-out; the old mapping wrote 0.0
        # for the neutral fade and silenced EVERY converted LFO.
        fade = p.get(f"LFO {n} Fade", 64)
        if not isinstance(fade, (int, float)):
            fade = 64
        if fade > 64:
            setp(f"Lfo{n}Attack", (fade - 64) / 63.0, f"Fade +{fade - 64} -> fade-in")
            setp(f"Lfo{n}Decay", 1.0, "no fade-out")
        elif fade < 64:
            # Fade-out: decoding the Iridium Decay scale is still open (A7).
            # Never write 0.0 - that silences the LFO; keep it fully open instead.
            setp(f"Lfo{n}Attack", 0.0, "no fade-in")
            setp(f"Lfo{n}Decay", 1.0, f"Fade -{64 - fade} not modelled (Decay 1.0)")
            unmapped.append(f"LFO {n} Fade -{64 - fade} (fade-out not modelled)")
        else:
            setp(f"Lfo{n}Attack", 0.0, "no fade")
            setp(f"Lfo{n}Decay", 1.0, "no fade")
        # Keytrack has no direct Iridium LFO pendant (matrix Keytrack -> LFO Speed
        # would be the approximation, B7).
        unmapped.append(f"LFO {n} Keytrack")

    # --- routing: Blofeld Osc->Mixer->F1->F2->Amp. The per-source Balance is the
    #     F1/F2 share and maps to the Iridium Osc Destination (2 = all filter,
    #     22 = all DigiFormer/F2; see osc_destination). The noise slot uses the
    #     Mixer Noise Balance instead of the osc balance. ---
    for n in (1, 2, 3):
        bal = (p.get("Mixer Noise Balance", 64) if n == noise_osc
               else p.get(f"Mixer Osc {n} Balance", 0))
        if comb_first:
            # comb-first chain: DF (Blofeld F1 comb) -> Filter1 (F2). Balance 0 =
            # all F1 -> enter at the Former (22); 127 = all F2 -> filter only (2).
            # Roles inverted vs. serial, where F1 sits at the filter end.
            setp(f"Osc{n}Destination", osc_destination(127 - bal),
                 f"Balance {bal} (F1 comb = DF before filter)")
        elif seriell:
            # serial: F1 -> Former (the Former acts as F2) -> destination splits
            setp(f"Osc{n}Destination", osc_destination(bal), f"Balance {bal} (F1/F2)")
        else:
            # parallel: both filters are real; destination stays "all into the
            # filter block", the F1/F2 share is set globally below.
            setp(f"Osc{n}Destination", OSC_DESTINATION["DF 0 Fil 100"], "all into filter")
    if not seriell and not comb_first:
        bals = []
        for n in (1, 2, 3):
            if p.get(f"Osc {n} Shape") != "off" and p.get(f"Mixer Osc {n} Level", 0) > 0:
                bals.append(p.get(f"Mixer Osc {n} Balance", 0))
        if noise_osc:
            bals.append(p.get("Mixer Noise Balance", 64))
        if bals and max(bals) - min(bals) <= 4:
            share = (sum(bals) / len(bals)) / 127.0
            setp("FilterLevel", 1.0 - share, f"Balance -> F1 share {1 - share:.2f}")
            setp("Filter2Level", share, f"Balance -> F2 share {share:.2f}")
        else:
            unmapped.append("Per-Osc F1/F2 Balance in parallel mode "
                            "(only global FilterLevel/Filter2Level)")
    # Filter keytrack: use filter_keytrack_norm (module-level, see there for details).
    # FIX 2026-12: norm(raw) was wrong — raw 64 mapped to 0.504 (+1.6% instead of 0%),
    # raw 96 (+100%) mapped to 0.756 (+102.4%).
    if comb_first:
        # the Filter1 stage holds Blofeld F2 -> F2's keytrack there; F1's (comb)
        # keytrack has no DigiFormer pendant
        setp("Filter1Keytrack", filter_keytrack_norm(p["Filter 2 Keytrack"]))
        setp("Filter2Keytrack", filter_keytrack_norm(p["Filter 2 Keytrack"]))
    else:
        for n in (1, 2):
            kt = p[f"Filter {n} Keytrack"]
            setp(f"Filter{n}Keytrack", filter_keytrack_norm(kt))

    # --- modulation/matrix: Blofeld 16 slots -> Iridium matrix slots ---
    slot = 0
    for m in range(1, 17):
        src = p[f"Modulation {m} Source"]
        dst = p[f"Modulation {m} Destination"]
        amt = p[f"Modulation {m} Amount"]
        if not isinstance(src, str) or src == "off":
            continue
        # Skip neutral amount (64 = bipolar center = no effect). Previously a
        # row was emitted whenever source != off, creating audible phantom
        # modulations (user finding 2026-12-08, E010 @ 209: Filter1 Mod LFO1
        # amt 64 produced an active LFO1->F1 Cutoff row on the Iridium).
        if not isinstance(amt, (int, float)) or amt == 64:
            continue
        slot += 1
        s_disp, ctrl_disp, product, approx = _resolve_mod_source(p, src)
        d_disp = BLOFELD_MOD_DST.get(dst)
        if d_disp is None and noise_osc and dst in ("NoiseLevel", "Noise Bal."):
            # Blofeld-Modulation auf den Noise-Mixer -> Iridium Osc-Mix/Pan des Noise-Osc
            # 'NoiseLevel' -> osc mix; 'Noise Bal.' is the F1/F2 share and has
            # no matrix destination (OscNDestination is not modulatable)
            d_disp = f"Osc{noise_osc} Mix" if dst == "NoiseLevel" else None
        if d_disp is None and isinstance(dst, str) and dst.endswith("PW/Wave"):
            # Blofeld "O1 PW/Wave": wavetable position for a wavetable osc, else WF warp (PW)
            try:
                on = int(dst[1])
            except (ValueError, IndexError):
                on = 0
            if 1 <= on <= 3:
                d_disp = f"WT{on} Position" if osc_is_wavetable.get(on) else f"WF{on} Warp"
        if d_disp == "Osc2 Pitch" and p.get("Osc 2 Sync to O3"):
            # Sync sounds (user finding 2026-11-22, Don Solaris E016 vs slot 215):
            # on the Blofeld the envelope sweeps the synced oscillator, which on the
            # Iridium is the WF2 Sync amount - routing it to Osc2 Pitch only detunes
            # the whole oscillator. Ear-matched: Mod FreeEnv1 -> WF2 Sync.
            d_disp = "WF2 Sync"
        if comb_first:
            # comb-first: Blofeld F1 IS the DigiFormer, F2 is the Filter1 stage
            # -> F1 modulations target the Former, F2 modulations the filter.
            d_disp = {"Filter1 Cutoff": "DF Amount", "Filter1 Reso": "DF Color",
                      "Filter1 Pan": "DF Pan",
                      "Filter2 Cutoff": "Filter1 Cutoff",
                      "Filter2 Reso": "Filter1 Reso",
                      "Filter2 Pan": "Filter1 Pan"}.get(d_disp, d_disp)
        elif seriell and not f2_bypass:
            # P1-2 (ANALYSIS-2026-11-15): in serial mode the audible F2 is the DigiFormer
            # (Filter2State 'Off') -> modulations to F2 must target the Former instead,
            # otherwise they go nowhere (A001 Velocity->F2 Cutoff etc.).
            d_disp = {"Filter2 Cutoff": "DF Amount", "Filter2 Reso": "DF Color",
                      "Filter2 Pan": "DF Pan"}.get(d_disp, d_disp)
        if s_disp and d_disp:
            mrow_resolved(slot, s_disp, ctrl_disp, product, d_disp, amt)
            if approx:
                unmapped.append(f"Approx: Modulation {m} ({src} -> {dst}): {approx.split(': ', 1)[-1]}")
        else:
            unmapped.append(f"Modulation {m} ({src} -> {dst})")
    # --- hard-wired modulations -> matrix slots >= 21 ---------------------------
    # Blofeld Mod 1-16 occupy rows 1-16; amp-velo/amp-mod/osc-pitch/DF-env use 17-20.
    # The Iridium has 40 matrix rows, so the hard-wired modulations (Filter N
    # Mod/FM/Pan Source, Osc N PWM/FM Source) go to 21+ — otherwise they collide
    # with the mod slots when all 16 are used, or get dropped (user finding
    # 2026-11-21, A007 @ slot 206: Osc2/3 PWM Amount was not represented at all).
    hw = 20
    for n in (1, 2):
        src = p[f"Filter {n} Mod Source"]
        amt_raw = p[f"Filter {n} Mod Amount"]
        if isinstance(src, str) and src != "off" \
                and isinstance(amt_raw, (int, float)) and amt_raw != 64:
            hw += 1
            s_disp, ctrl_disp, product, approx = _resolve_mod_source(p, src)
            if comb_first:
                # comb-first: F1 = DigiFormer, F2 = Filter1 stage
                d_disp = "DF Amount" if n == 1 else "Filter1 Cutoff"
            else:
                d_disp = "Filter1 Cutoff" if n == 1 else "Filter2 Cutoff"
                if n == 2 and seriell and not f2_bypass:
                    d_disp = "DF Amount"   # serial: F2 lives in the DigiFormer (P1-2)
            if s_disp:
                if s_disp == "Wheel":
                    # wheel source: the mrow wheel branch quarters it
                    mrow_resolved(hw, s_disp, ctrl_disp, product, d_disp,
                                  amt_raw)
                else:
                    # non-wheel sources: the Blofeld Filter N Mod cutoff range
                    # is ~10x smaller than the Iridium matrix cutoff range
                    # (user ear 2026-12-06, A001/A002 slots 300/301)
                    mrow_resolved(hw, s_disp, ctrl_disp, product, d_disp,
                                  amt_raw,
                                  plain_amt=0.5 + FILTER_MOD_AMOUNT_SCALE
                                  * (amt_bipolar(amt_raw) - 0.5))
                if approx:
                    unmapped.append(f"Approx: Filter {n} Mod: {approx.split(': ', 1)[-1]}")
            else:
                unmapped.append(f"Filter {n} Mod Source {src!r}")
    # Osc N PWM Source/Amount -> WF warp (pulse shapes) resp. WT position (wavetable).
    # A1 (profiling 2026-11-21): only pulse-like shapes have a pulse width on the
    # Blofeld. Mapping PWM to WF Warp on Saw/Triangle/Sine changed those waveforms
    # on the Iridium (3-6x stronger than the Blofeld PWM) -> deliberately ignore it.
    for n in (1, 2, 3):
        src = p.get(f"Osc {n} PWM Source")
        amt = p.get(f"Osc {n} PWM Amount", 0)
        if isinstance(src, str) and src != "off" \
                and isinstance(amt, (int, float)) and amt != 0:
            s_disp, ctrl_disp, product, _approx = _resolve_mod_source(p, src)
            shape = p.get(f"Osc {n} Shape")
            if osc_is_wavetable.get(n):
                d_disp = f"WT{n} Position"
            elif has_pulse_width(shape):
                d_disp = f"WF{n} Warp"
            else:
                d_disp = None
            if s_disp and d_disp and d_disp in MATRIX_DST:
                hw += 1
                mrow_resolved(hw, s_disp, ctrl_disp, product, d_disp, amt)
            elif d_disp is None:
                if shape != "off":
                    unmapped.append(
                        f"Ignored: Osc {n} PWM (shape {shape!r} has no pulse width)")
            else:
                unmapped.append(f"Osc {n} PWM Source {src!r} (no Iridium dst)")
        # Osc N FM: no FM dst on the Iridium -> approximate via OscN Pitch
        src = p.get(f"Osc {n} FM Source")
        amt = p.get(f"Osc {n} FM Amount", 0)
        if isinstance(src, str) and src != "off" \
                and isinstance(amt, (int, float)) and amt != 0:
            hw += 1
            s_disp, ctrl_disp, product, _approx = _resolve_mod_source(p, src)
            if s_disp:
                mrow_resolved(hw, s_disp, ctrl_disp, product, f"Osc{n} Pitch",
                              amt)
            else:
                unmapped.append(f"Osc {n} FM Source {src!r}")
    # Filter N FM / Pan Source (hard-wired) -> cutoff / pan (serial: DigiFormer)
    for n in (1, 2):
        for kind, d_base in (("FM", "Cutoff"), ("Pan", "Pan")):
            src = p.get(f"Filter {n} {kind} Source")
            amt = p.get(f"Filter {n} {kind} Amount", 0)
            neutral = 64 if kind == "Pan" else 0
            if isinstance(src, str) and src != "off" \
                    and isinstance(amt, (int, float)) and amt != neutral:
                hw += 1
                s_disp, ctrl_disp, product, _approx = _resolve_mod_source(p, src)
                if comb_first:
                    # comb-first: F1 = DigiFormer, F2 = Filter1 stage
                    if n == 1:
                        d_disp = "DF Amount" if d_base == "Cutoff" else "DF Pan"
                    else:
                        d_disp = f"Filter1 {d_base}"
                else:
                    d_disp = f"Filter{n} {d_base}"
                    if n == 2 and seriell and not f2_bypass:
                        d_disp = "DF Amount" if d_base == "Cutoff" else "DF Pan"
                if s_disp:
                    mrow_resolved(hw, s_disp, ctrl_disp, product, d_disp, amt,
                                  plain_amt=(bipolar_amount_full(amt)
                                             if kind == "Pan" else None))
                else:
                    unmapped.append(f"Filter {n} {kind} Source {src!r}")
    # Octave excess beyond CoarsePitch (enum max +24 semi): Constant -> OscN Pitch.
    # Amount scale live-calibrated (2026-11-21, private device-side tooling: INIT,
    # nur Osc1 Sine, Row Constant->Osc1 Pitch, note 60): 0.5 = 0 semi, 1.0 = +24 semi,
    # dazwischen nichtlinear -> inverse Interpolation der Kalibrierungstabelle.
    # NOTE: the runtime has only 40 matrix rows (MatrixSrc41 does not resolve),
    # so these rows live in the same >=21 block, after the hard-wired ones.
    for n in (1, 2, 3):
        ex = oct_excess.get(n, 0.0)
        if ex:
            hw += 1
            mrow(hw, "Constant", None, f"Osc{n} Pitch",
                 matrix_pitch_amount_for_semi(ex))
    # Blofeld amplifier velocity (level dynamics, unipolar) -> own matrix slot
    # Velocity -> Volume. Amount 0.5 + 0.5*norm(raw) instead of
    # amt_bipolar (0.5 would be neutral/ineffective), because velocity is unipolar:
    # raw 0 = no effect, raw 127 = full effect. Additionally AmpVeloAmount (above).
    if amp_velo > 0:
        slot += 1
        setp(f"MatrixSrc{slot}", MATRIX_SRC["Velocity"], "Velocity")
        setp(f"MatrixDst{slot}", MATRIX_DST["Volume"], "Volume")
        setp(f"MatrixAmount{slot}", 0.5 + 0.5 * norm(amp_velo))
        setp(f"MatrixOnOff{slot}", 1.0, "Active")
    # Blofeld "Amplifier Mod Source/Amount" -> matrix slot -> Volume
    # Skip neutral amount (64 = no effect) — otherwise phantom LFO->Volume rows
    # appear (user finding 2026-12-08, E010 @ 209: LFO3 amt 64 made an active row).
    amp_mod_src = p.get("Amplifier Mod Source")
    amp_mod_amt = p.get("Amplifier Mod Amount", 64)
    if isinstance(amp_mod_src, str) and amp_mod_src != "off" \
            and isinstance(amp_mod_amt, (int, float)) and amp_mod_amt != 64:
        s_disp, ctrl_disp, product, _approx = _resolve_mod_source(p, amp_mod_src)
        if s_disp:
            slot += 1
            mrow_resolved(slot, s_disp, ctrl_disp, product, "Volume",
                          amp_mod_amt)
        else:
            unmapped.append(f"Amplifier Mod Source {amp_mod_src!r}")
    # Blofeld "Osc Pitch Source/Amount" (global pitch mod) -> matrix slot -> Pitch
    # Skip neutral amount (64 = no effect) — same phantom-row bug as above.
    osc_pitch_src = p.get("Osc Pitch Source")
    osc_pitch_amt = p.get("Osc Pitch Amount", 64)
    if isinstance(osc_pitch_src, str) and osc_pitch_src != "off" \
            and isinstance(osc_pitch_amt, (int, float)) and osc_pitch_amt != 64:
        s_disp, ctrl_disp, product, _approx = _resolve_mod_source(p, osc_pitch_src)
        if s_disp:
            slot += 1
            mrow_resolved(slot, s_disp, ctrl_disp, product, "Pitch",
                          osc_pitch_amt)
        else:
            unmapped.append(f"Osc Pitch Source {osc_pitch_src!r}")
    # The DigiFormer (F2 replacement in serial mode, F1 comb in comb-first mode)
    # needs its own env matrix slot -- otherwise it stays statically closed
    # (finding 2026-11-14: A001 DF 199 Hz -> serial ~40 dB attenuation at C5 ->
    # Iridium -66 dBFS). The row must carry the env amount of the Blofeld filter
    # it REPRESENTS: the old code always used F1's amount, so a serial patch whose
    # F2 alone is env-driven stayed silent (E073 @ slot 272: F1 env 64 = neutral
    # -> row displayed 0%, "kein Sound"; F2 env raw 107 belongs there. Ear anchor
    # 2026-12-02: +43 Blofeld display -> +76% Iridium row = df_env_amount()).
    if (seriell and not f2_bypass) or comb_first:
        df_env_raw = p["Filter 1 Env Amount"] if comb_first else p["Filter 2 Env Amount"]
        slot += 1
        setp(f"MatrixSrc{slot}", MATRIX_SRC["Filter1 Env"], "Filter1 Env")
        setp(f"MatrixDst{slot}", MATRIX_DST["DF Amount"], "DF Amount")
        setp(f"MatrixAmount{slot}", df_env_amount(df_env_raw),
             f"{df_env_raw} raw (Blofeld filter {1 if comb_first else 2})")
        setp(f"MatrixOnOff{slot}", 1.0, "Active")

    # --- FX: 5-slot chain with signal-flow ordering (2026-12) ---
    # The Iridium has 5 freely assignable FX slots (FX1..FX5) in a serial chain:
    # Osc -> Filter -> DF -> Amp -> FX1 -> FX2 -> FX3 -> FX4 -> FX5.
    # Chain order follows signal flow: Drive -> Modulation -> Delay -> Reverb.
    # Filter Drive always gets FX1 (insert); all other effects shift to FX2..FX5.
    # Triple FX (Blofeld spec 5.6) expands to Drive + Chorus + S&H (DF Bit Crusher
    # when DF is free) instead of the old lossy "Triple FX -> Chorus" approximation.
    #
    # Blofeld effect parameters per SysEx spec 5.2-5.9 (param k of FX n =
    # parsed[f"Effect {n} Parameter {k}"]):
    #   Chorus: p1 Speed, p2 Depth | Flanger: p1/p2 + p5 Feedback | Phaser: + p5/p6 Center
    #   Overdrive: p2 Drive, p3 Post Gain | Delay: p4 Length, p5 Feedback, p6 Cutoff
    #   Clk.Delay: p5 Feedback, p6 Cutoff, p11 Length (0..29 = 1/96..10 bars)
    #   Triple FX: p1 Speed, p2 Depth, p3 Chorus Mix, p4 Sample&Hold, p5 Overdrive
    FX_MIX_KEY = {"Chorus": "ChorusDryWet", "Flanger": "FlangerDryWet",
                  "Phaser": "PhaserDryWet", "Delay": "DelayDryWet", "Drive": "DriveDryWet"}
    FX_PARAMS = {
        "Chorus": {"ChorusSpeed": 1, "ChorusDepth": 2},
        "Flanger": {"FlangerSpeed": 1, "FlangerDepth": 2, "FlangerFeedback": 5},
        "Phaser": {"PhaserSpeed": 1, "PhaserDepth": 2, "PhaserFeedback": 5, "PhaserFreq": 6},
        "Overdrive": {"DriveAmount": 2, "DriveGain": 3},
        "Delay": {"DelayFeed": 5, "DelayHiCut": 6},
        "Clk.Delay": {"DelayFeed": 5, "DelayHiCut": 6},
    }
    DRIVE_CURVE_TO_IRIDIUM = {"Tube": 1.0, "Pickup 1": 2.0, "Pickup 2": 2.0}

    # Collect all FX contributions, then allocate to slots by signal-flow priority.
    # Each contribution: dict with keys priority, source, iridium_type, blofeld_type,
    # fx_n, mix_raw, params (dict of qpat_key -> normalized value), drive_curve (opt).
    fx_contribs: list[dict] = []

    # --- Filter Drive -> always FX1 (insert, 2026-11-21 user finding A005) ---
    # Blofeld "Filter 1/2 Drive" has no Iridium filter pendant -> simulate as FX Drive.
    # Tube -> Tube, Pickup 1/2 -> PickUp, all clip-like curves -> PNP (approx).
    filter_drive = None
    drives = []
    for fn in (1, 2):
        dv = p.get(f"Filter {fn} Drive", 0)
        if not (isinstance(dv, (int, float)) and dv > 0):
            continue
        if fn == 1 and m1 == "24dB sat. LP":
            # F1 drive is already modelled by the saturating 24 dB ladder; an extra
            # FX Drive would distort twice (2026-11-22).
            continue
        drives.append((fn, dv, p.get(f"Filter {fn} Drive Curve", "")))
    if drives:
        fno, drive, curve = max(drives, key=lambda d: d[1])
        filter_drive = (fno, int(drive), curve if isinstance(curve, str) else "")

    # --- Blofeld FX1/FX2 -> contributions (Triple FX expands to 3 parts) ---
    for n in (1, 2):
        t = p.get(f"Effect {n} Type", "")
        t = t if isinstance(t, str) else ""
        if not t or t == "Bypass":
            continue
        mix_raw = p.get(f"Effect {n} Mix", 0)
        mix_raw = int(mix_raw) if isinstance(mix_raw, (int, float)) else 0

        if t == "Triple FX":
            # Spec 5.6: p1 Speed, p2 Depth, p3 Chorus Mix, p4 Sample&Hold, p5 Overdrive
            sh_raw = p.get(f"Effect {n} Parameter 4", 0)
            od_raw = p.get(f"Effect {n} Parameter 5", 0)
            ch_speed = p.get(f"Effect {n} Parameter 1", 0)
            ch_depth = p.get(f"Effect {n} Parameter 2", 0)
            ch_mix = p.get(f"Effect {n} Parameter 3", 0)

            # S&H -> DF Bit Crusher (only when DF is free / Bypass)
            if isinstance(sh_raw, (int, float)) and sh_raw > 0:
                df_type = ov.get("DigiFormerType", (DIGIFORMER_TYPE["Bypass"], ""))[0]
                if df_type == DIGIFORMER_TYPE["Bypass"]:
                    setp("DigiFormerType", DIGIFORMER_TYPE["Bit Crusher"],
                         f"Bit Crusher (Triple FX S&H {int(sh_raw)})")
                    # Bits = 0.0 -> display "11.000" (11 bits, no bit-depth reduction)
                    setp("DigiFormerAmount", 0.0, "Bits 11.000 (no bit reduction)")
                    # Rate = norm(S&H raw): sample-rate reduction amount
                    setp("DigiFormerColor", norm(int(sh_raw)),
                         f"Rate from S&H {int(sh_raw)}")
                else:
                    unmapped.append(f"Triple FX Sample&Hold {int(sh_raw)} (DF not free)")

            # Overdrive -> Drive contribution (insert-like within Triple FX)
            if isinstance(od_raw, (int, float)) and od_raw > 0:
                fx_contribs.append({
                    "priority": FX_SIGNAL_PRIORITY["Drive"],
                    "source": f"Triple FX (FX{n}) Overdrive",
                    "iridium_type": "Drive",
                    "blofeld_type": "Overdrive",
                    "fx_n": n,
                    "mix_raw": mix_raw,
                    "params": {"DriveAmount": norm(int(od_raw)), "DriveGain": 0.5},
                    "drive_curve": "",
                })

            # Chorus -> Chorus contribution
            if isinstance(ch_mix, (int, float)) and ch_mix > 0:
                fx_contribs.append({
                    "priority": FX_SIGNAL_PRIORITY["Chorus"],
                    "source": f"Triple FX (FX{n}) Chorus",
                    "iridium_type": "Chorus",
                    "blofeld_type": "Chorus",
                    "fx_n": n,
                    "mix_raw": int(ch_mix),
                    "params": {
                        "ChorusSpeed": norm(int(ch_speed)) if isinstance(ch_speed, (int, float)) else 0.0,
                        "ChorusDepth": norm(int(ch_depth)) if isinstance(ch_depth, (int, float)) else 0.0,
                    },
                    "drive_curve": "",
                })
        else:
            ir = BLOFELD_FX_TO_IRIDIUM.get(t, "Off")
            if ir == "Off":
                if mix_raw > 0:
                    unmapped.append(f"Effect {n} {t!r} (mix {mix_raw}) - no Iridium mapping")
                continue
            params: dict[str, float] = {}
            for ikey, pnum in FX_PARAMS.get(t, {}).items():
                params[ikey] = norm(p.get(f"Effect {n} Parameter {pnum}", 0))
            if ir == "Reverb":
                # No ReverbDryWet key; ReverbGain IS the dry/wet (A3, 2026-11-21).
                # Spec 5.9: p2 Shape -> Color, p3 Decay -> Time.
                params["ReverbColor"] = norm(p.get(f"Effect {n} Parameter 2", 0))
                # L8: IR reverb decays ~30% faster -> time anchor norm(raw) * 1.3
                params["ReverbTime"] = min(1.0, REVERB_TIME_FACTOR * norm(
                    p.get(f"Effect {n} Parameter 3", 0)))
            if t == "Clk.Delay":
                # Clock-synced delay: Length raw 0..29 -> sync index (approx)
                params["DelaySync"] = 1.0
                params["DelayLeftSync"] = min(1.0, p.get(f"Effect {n} Parameter 11", 0) / 29.0)
                params["DelayRightSync"] = min(1.0, p.get(f"Effect {n} Parameter 11", 0) / 29.0)
            fx_contribs.append({
                "priority": FX_SIGNAL_PRIORITY.get(ir, 99),
                "source": f"FX{n} {t}",
                "iridium_type": ir,
                "blofeld_type": t,
                "fx_n": n,
                "mix_raw": mix_raw,
                "params": params,
                "drive_curve": "",
            })

    # --- Allocate contributions to FX slots 1..5 in signal-flow order ---
    # Iridium FX params are shared per type, not per slot: two Chorus sources
    # (e.g. FX1=Chorus + FX2=Chorus) share ChorusSpeed/ChorusDryWet. Merge same-type
    # contributions before allocating: later fx_n wins for params (old behavior:
    # "FX2 params win on shared keys"), max mix wins for DryWet.
    slot_idx = 1
    used_types: set[str] = set()

    if filter_drive:
        fno, drive, curve = filter_drive
        setp("FX1Type", FX_TYPE["Drive"],
             f"Drive (Filter {fno} Drive {drive} simulation)")
        setp("DriveType", DRIVE_CURVE_TO_IRIDIUM.get(curve, 0.0), f"{curve} -> DriveType")
        setp("DriveAmount", norm(drive))
        setp("DriveGain", 0.5, "neutral")
        # Filter drive is an insert: full wet, Amount controls saturation (2026-11-21).
        setp("DriveDryWet", 1.0, "full wet (insert)")
        used_types.add("Drive")
        slot_idx = 2

    # Merge same-type contributions (shared param keys on the Iridium)
    merged: dict[str, dict] = {}
    for contrib in sorted(fx_contribs, key=lambda c: (c["priority"], c["fx_n"])):
        ir_type = contrib["iridium_type"]
        if ir_type in merged:
            # Later fx_n overwrites params; take max mix
            merged[ir_type]["params"].update(contrib["params"])
            merged[ir_type]["mix_raw"] = max(merged[ir_type]["mix_raw"], contrib["mix_raw"])
            merged[ir_type]["source"] += f" + {contrib['source']}"
        else:
            merged[ir_type] = dict(contrib)

    for ir_type, contrib in sorted(merged.items(),
                                   key=lambda kv: kv[1]["priority"]):
        if slot_idx > 5:
            unmapped.append(f"{contrib['source']} (no free FX slot, chain full)")
            continue
        used_types.add(ir_type)
        setp(f"FX{slot_idx}Type", FX_TYPE[ir_type], f"{ir_type} ({contrib['source']})")

        mix_raw = contrib["mix_raw"]
        mixkey = FX_MIX_KEY.get(ir_type)
        if mixkey:
            setp(mixkey, norm(mix_raw))
        elif ir_type == "Reverb":
            setp("ReverbGain", norm(mix_raw), f"Reverb mix {norm(mix_raw):.2f}")
        elif mix_raw > 0:
            unmapped.append(f"{contrib['source']} Mix for {ir_type} (no per-FX DryWet key)")

        for k, v in contrib["params"].items():
            setp(k, v)
        slot_idx += 1

    # Clear unused slots (template may carry stale v8 enum values)
    for i in range(slot_idx, 6):
        setp(f"FX{i}Type", FX_TYPE["Off"], "Off")

    # --- arp (Phase 1, TODO.md §2; design ARPEGGIATOR-DESIGN-2026-11-28.md) ---
    arp_ov, arp_notes = arp_overrides(p, sdata)
    ov.update(arp_ov)
    unmapped += arp_notes

    return ov, unmapped


def apply_to_template(template: dict, overrides: dict, name: str,
                      creator: str = "bloridium") -> dict:
    """Template (parse_qpat result) + overrides -> new params dict (all keys)."""
    params = {k: (v["value"], v["display"]) for k, v in template["params"].items()}
    params.update(overrides)
    # v8 template leak (P0-1, ANALYSIS-2026-11-15): matrix slots the mapping does NOT
    # overwrite keep their v8 enum values (e.g. Dst 71 'DF Amount', 145 'Reverb
    # Gain'), which point at wrong destinations in a v14 file -> neutralize them.
    for i in range(1, 41):
        if f"MatrixDst{i}" not in overrides:
            params[f"MatrixDst{i}"] = (0.0, "Off")
            params[f"MatrixOnOff{i}"] = (0.0, "Off")
    return {
        "name": name[:32], "creator": creator, "description": template.get("description", ""),
        "categories": template.get("categories", ["", "", "", ""]), "version": template.get("version", 14),
        "params": params,
    }
