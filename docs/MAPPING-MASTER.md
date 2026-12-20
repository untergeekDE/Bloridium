# Master table: Blofeld parameters -> Iridium qpat (mapping status)

Created: 2026-11-09. Based on: `bloridium/blofeld_dump.py` (SDATA table, spec 3.1) + `bloridium/qpat_map.py`.
Reference sound: A043 "SH Power" (176 qpat overrides / 60 unmapped Blofeld parameters of 290, 2026-11-22;
after v0.7.0 arp Phase 1: 199 overrides / 18 unmapped, 2026-12-01).

**2026-12-01 (v0.7.0):** arpeggiator Phase 1 mapped (`qpat_map.arp_overrides`, TODO.md §2, design
`docs/research/ARPEGGIATOR-DESIGN-2026-11-28.md`). **P4:** all arp enum keys are written on every
conversion, even arp-off — v8 template values are stale under the runtime enum (PlayerMode 0 = 'Off').

**2026-11-18 rebuild (live-verified decisions + enum scans; device exports qpat v14):**
- Aftertouch: **Poly AT** — `AfterTouchDoPoly=1.0` (user, live). Matrix src "After Touch"=**17.0**.
  Enum values = OS 4.1.0b2 **runtime** values (param-info, 2026-11-18); qpat file values are read
  1:1 (controlled load test) — see `docs/refs/runtime_enums_2026-11-18.md`.
- `Osc 2 Sync to O3` -> `Osc2WaveformSync=1.0`; serial F2 mods -> DF Amount(95)/DF Color(96);
  FX mix key by mapped type + FX params (spec 5.2-5.9); detune centered at 0.5;
  Amp Mod / Osc Pitch Mod -> matrix slots; new v14 dsts: AmpEnv Attack=109, LFO1-3 Speed=145-147.
- Still open (live clarification, see `docs/research/superpowers/plans/2026-11-18-converter-rebuild-polyat.md`):
  amt_bipolar divisor, LFO free-speed Hz (measured mismatch, `docs/research/LFO-2026-11-21.md`),
  AE Decay/Sustain/Release + FE Release and F1/F2 Drive/Pan destinations.
  qpat version is settled: files are written as **v14** for OS 4.
- 2026-11-21 Init-Profiling (`docs/research/PROFILING-INIT-2026-11-21.md`): **FinePitch calibrated** ->
  `0.5 + (raw-64)/127` (Blofeld +/-101 cent, Iridium 203 cent per norm unit). Detune is now direct.

**PC/Favorites mapping on the Iridium (which sound on which MIDI PC): see `docs/IRIDIUM-FAVORITES-MAP.md`**
(mido PC = display "MIDI" - 2; the example set is from 2026-11-09 — current slot lists live
in `DEFAULT_MAP` in `scripts/sim_sweep_pcs.py`).

Legend: ✅ direct (1:1) · 🟡 approximation · ⚠️ mapped with known deviation · ❌ unmapped

## Oscillators (Osc 1-3) (SDATA 0-56)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 1 | Osc 1 Octave | OscNCoarsePitch | 🟡 approximation | reconstructed from raw SDATA values (64 = center) |
| 2 | Osc 1 Semitone | OscNCoarsePitch | 🟡 approximation | reconstructed from raw SDATA values (64 = center) |
| 3 | Osc 1 Detune | OscNFinePitch | ✅ direct | centered `0.5+(raw-64)/127` (live-calibrated 2026-11-21: Blofeld ±101 cent, Iridium 203 cent/norm) |
| 4 | Osc 1 Bend Range | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 5 | Osc 1 Keytrack | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 6 | Osc 1 FM Source | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 7 | Osc 1 FM Amount | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 8 | Osc 1 Shape | OscNType + OscNWaveformShape | 🟡 approximation | VA shapes direct; wavetables -> Type + WavetableTable (bridge, e.g. MalletSyn=2) + WavetablePosition (from pulsewidth) + Brilliance; Spectrum unmapped |
| 9 | Osc 1 Pulsewidth | OscNWaveformPW | ✅ direct | Waveform mode -> WaveformPW; wavetable mode -> WavetablePosition (Blofeld 'PW/Wave') |
| 10 | Osc 1 PWM Source | Matrix-Slot -> WFn Warp / WTn Position | 🟡 conditional | hard-wired slot >= 21; waveform pulse shapes -> WF Warp, wavetable -> WT Position; Saw/Triangle/Sine deliberately ignored (A1) |
| 11 | Osc 1 PWM Amount | MatrixAmount | 🟡 conditional | amt_bipolar; only for pulse-like shapes |
| 14 | Osc 1 Limit WT | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 16 | Osc 1 Brilliance | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 17 | Osc 2 Octave | OscNCoarsePitch | 🟡 approximation | reconstructed from raw SDATA values (64 = center) |
| 18 | Osc 2 Semitone | OscNCoarsePitch | 🟡 approximation | reconstructed from raw SDATA values (64 = center) |
| 19 | Osc 2 Detune | OscNFinePitch | ✅ direct | centered `0.5+(raw-64)/127` (live-calibrated 2026-11-21: Blofeld ±101 cent, Iridium 203 cent/norm) |
| 20 | Osc 2 Bend Range | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 21 | Osc 2 Keytrack | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 22 | Osc 2 FM Source | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 23 | Osc 2 FM Amount | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 24 | Osc 2 Shape | OscNType + OscNWaveformShape | 🟡 approximation | VA shapes direct; wavetables -> Type + WavetableTable (bridge, e.g. MalletSyn=2) + WavetablePosition (from pulsewidth) + Brilliance; Spectrum unmapped |
| 25 | Osc 2 Pulsewidth | OscNWaveformPW | ✅ direct | Waveform mode -> WaveformPW; wavetable mode -> WavetablePosition (Blofeld 'PW/Wave') |
| 26 | Osc 2 PWM Source | Matrix-Slot -> WFn Warp / WTn Position | 🟡 conditional | hard-wired slot >= 21; pulse-like shapes only (A1) |
| 27 | Osc 2 PWM Amount | MatrixAmount | 🟡 conditional | amt_bipolar; only for pulse-like shapes |
| 30 | Osc 2 Limit WT | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 32 | Osc 2 Brilliance | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 33 | Osc 3 Octave | OscNCoarsePitch | 🟡 approximation | reconstructed from raw SDATA values (64 = center) |
| 34 | Osc 3 Semitone | OscNCoarsePitch | 🟡 approximation | reconstructed from raw SDATA values (64 = center) |
| 35 | Osc 3 Detune | OscNFinePitch | ✅ direct | centered `0.5+(raw-64)/127` (live-calibrated 2026-11-21: Blofeld ±101 cent, Iridium 203 cent/norm) |
| 36 | Osc 3 Bend Range | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 37 | Osc 3 Keytrack | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 38 | Osc 3 FM Source | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 39 | Osc 3 FM Amount | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 40 | Osc 3 Shape | OscNType + OscNWaveformShape | 🟡 approximation | VA shapes direct; wavetables -> Type + WavetableTable (bridge, e.g. MalletSyn=2) + WavetablePosition (from pulsewidth) + Brilliance; Spectrum unmapped |
| 41 | Osc 3 Pulsewidth | OscNWaveformPW | ✅ direct | Waveform mode -> WaveformPW; wavetable mode -> WavetablePosition (Blofeld 'PW/Wave') |
| 42 | Osc 3 PWM Source | Matrix-Slot -> WF3 Warp / WT3 Position | 🟡 conditional | hard-wired slot >= 21; pulse-like shapes only (A1) |
| 43 | Osc 3 PWM Amount | MatrixAmount | 🟡 conditional | amt_bipolar; only for pulse-like shapes |
| 46 | Osc 3 Limit WT | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 48 | Osc 3 Brilliance | - | ❌ unmapped | FM/PWM live in Kernels/mod matrix on the Iridium, no 1:1 |
| 49 | Osc 2 Sync to O3 | Osc2WaveformSync | 🟡 approximation | 1.0 = Sync on (A071/A008) |
| 50 | Osc Pitch Source | Matrix-Slot -> Pitch | 🟡 approximation | 2026-11-18: extra matrix slot (e.g. A008 LFO1*MW -> Wheel) |
| 51 | Osc Pitch Amount | MatrixAmount | 🟡 approximation | amt_bipolar |
| 53 | Glide | GlideOnOff | ✅ direct | on/off |
| 56 | Glide Mode | GlideType | 🟡 approximation | Portamento/fingered P -> Onset/Legato; Glissando/fingered G approximate continuous (no stepped glide), note in `unmapped` |

## Mixer (SDATA 57-72)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 57 | Glide Rate | GlideRate | 🟡 approximation | equal-time via measured anchors (Block 5): raw 50/64/70 -> 0.32/0.59/0.79, >=85 clamps to 1.0; Blofeld max ~5 s vs Iridium ~1.6 s |
| 58 | Allocation/Unisono | UnisonoCount + UnisonoDetune + neutral Pan/Delay | 🟡 approximation | bitfield `0uuu000a` (spec 4.10): count = bits **4–6** (fixed 2026-11-21, A4); Pan 0.5 / Delay 0.0 because the Blofeld has neither |
| 59 | Unisono Detune | UnisonoDetune + OscNWaveformSpread | 🟡 approximation | F7 anchor curve 2026-12-01 (0→0,10 · 16→0,36 · 32→0,54 · 64→0,76 · 127→1,0) — low-detune boost |
| 61 | Mixer Osc 1 Level | OscNVol | ✅ direct | norm raw/127 |
| 62 | Mixer Osc 1 Balance | OscNDestination (serial) / FilterLevel+Filter2Level (parallel) | 🟡 approximation | F1/F2 share: seriell 2…22 (`OscNDestination`), parallel global über die Filter-Level; per-Osc-Anteil in Parallel-Schaltung nicht darstellbar. Pan bleibt center. **Test E 2026-11-21:** L/R-Bild bleibt zentriert |
| 63 | Mixer Osc 2 Level | OscNVol | ✅ direct | norm raw/127 |
| 64 | Mixer Osc 2 Balance | OscNDestination (serial) / FilterLevel+Filter2Level (parallel) | 🟡 approximation | wie 62: seriell Destination-Split, parallel globale Filter-Level; Pan bleibt center |
| 65 | Mixer Osc 3 Level | OscNVol | ✅ direct | norm raw/127 |
| 66 | Mixer Osc 3 Balance | OscNDestination (serial) / FilterLevel+Filter2Level (parallel) | 🟡 approximation | wie 62: seriell Destination-Split, parallel globale Filter-Level; Pan bleibt center |
| 67 | Mixer Noise Level | - | ❌ unmapped | no direct qpat key (Particle/Resonator noise) |
| 68 | Mixer Noise Balance | Osc<free>Destination (serial) / Filter-Level (parallel) | 🟡 approximation | Noise läuft über einen freien Osc; Balance ist der F1/F2-Anteil, **kein Pan** (Test E: beidseitig zentriert) |
| 69 | Mixer Noise Colour | - | ❌ unmapped | no direct qpat key (Particle/Resonator noise) |
| 71 | Mixer RingMod Level | RingmodOsc12 | ✅ direct | only O1->O2; O1->O3 (CC75) unmapped |
| 72 | Mixer RingMod Balance | RingmodOsc12 | ✅ direct | only O1->O2; O1->O3 (CC75) unmapped |

## Filter 1/2 + Routing (SDATA 73-117)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 77 | Filter 1 Type | Filter12Type | 🟡 approximation | Enum table v14; Notch/Comb -> BP approximation |
| 78 | Filter 1 Cutoff | Filter1CutOff | ✅ direct | norm; device: no CC (only qpat/CC0 via .mimap) |
| 80 | Filter 1 Resonance | Filter1Reso | 🟡 approximation | F5 anchor curve 2026-12-01 (0→0,263 · 32→0,50 · 64→0,717, Plateau 0,72 ab ~80); self-osc ≥113 → 1.0 kept |
| 81 | Filter 1 Drive | FX1 Drive (DriveAmount/Gain/DryWet) | 🟡 approximation | insert drive: `DriveDryWet=1.0`, `DriveAmount=norm(drive)`, curve -> DriveType. 2026-12: always FX1, other FX shift to FX2+ (no longer replaces FX1) |
| 82 | Filter 1 Drive Curve | DriveType | 🟡 approximation | Tube/Pickup/PNP; other Blofeld curves -> PNP |
| 86 | Filter 1 Keytrack | Filter1Keytrack | ✅ direct | norm(raw); **Test E (2 Noten, 2026-11-21): cos 0,86, teilweise** — bei 0 % weicht die Wirkung ab |
| 87 | Filter 1 Env Amount | FilterNEnvAmount | ✅ direct | norm |
| 88 | Filter 1 Env Velocity | FilterNVeloAmount | ⚠️ deviation | norm; **Test E (2 Anschläge): cos 0,36** — Kennlinie/Sustain-Abhängigkeit prüfen |
| 89 | Filter 1 Mod Source | Matrix-Slot -> Filter1 Cutoff | 🟡 approximation | direct filter mod as extra matrix slot (dst 100) |
| 90 | Filter 1 Mod Amount | MatrixAmount | 🟡 approximation | amt_bipolar |
| 91 | Filter 1 FM Source | - | ❌ unmapped | Drive -> FX Drive possible, Pan -> DigiFormer PAN (CC78) |
| 92 | Filter 1 FM Amount | - | ❌ unmapped | Drive -> FX Drive possible, Pan -> DigiFormer PAN (CC78) |
| 93 | Filter 1 Pan | - | ❌ unmapped | Drive -> FX Drive possible, Pan -> DigiFormer PAN (CC78) |
| 94 | Filter 1 Pan Source | - | ❌ unmapped | Global/System/etc. |
| 95 | Filter 1 Pan Amount | Matrix-Slot -> Filter1 Pan | ✅ direct | Matrixzeile jetzt ab Amount 0, Betrag `0,5+(raw−64)/127`; **Test E: 0 % cos 0,998, 100 % cos 0,997** |
| 97 | Filter 2 Type | Filter2Type (parallel) / DigiFormerType (serial) | 🟡 approximation | parallel: own `Filter2Type` like `Filter12Type`; serial: Former model (Nave/PPG/Largo/SVF) |
| 98 | Filter 2 Cutoff | Filter2CutOff (parallel) / DigiFormerAmount (serial) | 🟡 approximation | cutoff -> Hz calibration; serial via Former |
| 100 | Filter 2 Resonance | Filter2Reso (parallel) / DigiFormerColor (serial) | 🟡 approximation | calibrated raw/113; serial: reso -> Former Color |
| 101 | Filter 2 Drive | FX1 Drive (DriveAmount/Gain/DryWet) | 🟡 approximation | as F1: insert, full wet; max drive of F1/F2 wins. 2026-12: always FX1, other FX shift |
| 102 | Filter 2 Drive Curve | DriveType | 🟡 approximation | as F1 |
| 106 | Filter 2 Keytrack | Filter2Keytrack | ✅ direct | norm(raw) wie F1; measured cos 0.89 (teilweise) |
| 107 | Filter 2 Env Amount | FilterNEnvAmount | ✅ direct | norm; measured 0.92–1.0 |
| 108 | Filter 2 Env Velocity | FilterNVeloAmount | ✅ direct | norm; measured 0.75–0.81 (teilweise) |
| 109 | Filter 2 Mod Source | Matrix-Slot -> DF Amount (serial) / Filter2 Cutoff (parallel) | 🟡 approximation | serial: F2 lives in the DigiFormer -> dst 95 (P1-2, 2026-11-18) |
| 110 | Filter 2 Mod Amount | MatrixAmount | 🟡 approximation | amt_bipolar |
| 111 | Filter 2 FM Source | - | ❌ unmapped |  |
| 112 | Filter 2 FM Amount | - | ❌ unmapped |  |
| 113 | Filter 2 Pan | - | ❌ unmapped |  |
| 114 | Filter 2 Pan Source | - | ❌ unmapped | Global/System/etc. |
| 115 | Filter 2 Pan Amount | - | ❌ unmapped | Global/System/etc. |
| 117 | Filter Routing | FilterLink + Filter2State + FilterFormerRouting | 🟡 approximation | parallel (0): `FilterLink=Independent`, F2 Active, Former Bypass; serial (1): F2 -> DigiFormer, `FilterLink=Single`, F2 State Off; F2 Bypass -> Off (bleed fix) |

## Effects (FX1/FX2 type/mix) (SDATA 118-127)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 121 | Amplifier Volume | MainVolume | 🟡 approximation | L2 anchor curve 2026-12-01 (IR scale ~2× compressive): 32→0,338 · 64→0,463 · 96→0,562 · 127→0,649 |
| 122 | Amplifier Velocity | Matrix-Slot Velocity->Volume (AmpVeloAmount=0) | 🟡 approximation | AmpVelo barely works on the device; Vel->Volume in matrix. **Test E: bei Amount 0 ist der Iridium 2,5× anschlagempfindlicher** (I 6,1 / B 2,4, cos 0,97) |
| 123 | Amplifier Mod Source | Matrix-Slot -> Volume | 🟡 approximation | 2026-11-18: extra matrix slot (A008 AmpEnv, others LFO3) |
| 124 | Amplifier Mod Amount | MatrixAmount | 🟡 approximation | amt_bipolar |

## Effect parameters (SDATA 128-159)

**2026-12: 5-slot FX chain.** The Iridium has 5 freely assignable FX slots (FX1–FX5) in a
serial chain (`Osc → Filter → DF → Amp → FX1 → FX2 → FX3 → FX4 → FX5`). The converter now
allocates slots by **signal-flow order**: Drive → Modulation (Chorus/Flanger/Phaser) → Delay →
Reverb. Filter Drive always gets FX1 (insert); all other effects shift to FX2–FX5. Same-type
contributions merge (Iridium FX params are shared per type, not per slot). Unused slots are
explicitly cleared to Off.

**Triple FX expansion** (spec 5.6): instead of the old lossy `Triple FX → Chorus` approximation,
Triple FX now expands to up to 3 targets:
- p5 Overdrive → FX slot: Drive (`DriveAmount=norm(p5)`)
- p1/p2/p3 Chorus → FX slot: Chorus (`ChorusSpeed/Depth/DryWet`)
- p4 Sample&Hold → **DF Bit Crusher** (`DigiFormerType=5.0`, Bits=`DigiFormerAmount=0.0` =
  display "11.000", Rate=`DigiFormerColor=norm(p4)`) — only when DF is free (Bypass);
  otherwise → unmapped.

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 128 | Effect 1 Type | FX slot by signal-flow prio | 🟡 approximation | 2026-12: 5-slot chain allocator; Triple FX expands to Drive+Chorus+S&H (DF Bit Crusher); watch enum shift (v8/v14/v15, enum scan) |
| 129 | Effect 1 Mix | DryWet key of the MAPPED type | ✅ direct | 2026-11-18: by type not slot (Chorus->ChorusDryWet, Delay->DelayDryWet, Phaser/Flanger/Drive likewise; **Reverb -> ReverbGain**, A3 2026-11-21) |
| 130-143 | Effect 1 Parameter 1-14 | per-FX keys | 🟡 approximation | 2026-11-18 per spec 5.2-5.9: Chorus Speed/Depth (p1/p2), Flanger +Feedback p5, Phaser +p5/p6 Center, Overdrive Drive p2/PostGain p3 -> DriveAmount/DriveGain, Clk.Delay Feedback p5/Cutoff p6/Length p11 -> DelayFeed/DelayHiCut/DelaySync+Sync, Reverb Shape/Decay -> ReverbColor/ReverbTime (Time ×1,3, L8 2026-12-01: IR decay ~30 % faster). Triple FX (spec 5.6): p1/p2/p3->Chorus, p4->DF Bit Crusher Rate, p5->DriveAmount |
| 144 | Effect 2 Type | FX slot by signal-flow prio | 🟡 approximation | as FX1 |
| 145 | Effect 2 Mix | DryWet key of the MAPPED type | ✅ direct | as 129 |
| 146-159 | Effect 2 Parameter 1-14 | per-FX keys | 🟡 approximation | as 130-143 (Delay: Length p4 free time not mapped; Reverb Shape/Decay -> ReverbColor/ReverbTime) |

## LFO 1-3 (SDATA 160-194)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 160 | LFO 1 Shape | - | ❌ unmapped |  |
| 161 | LFO 1 Speed | LfoN Speed/Sync/SyncRatio | 🟡 approximation | Key is called Lfo1Speed (not LFO1Speed!); Sync=1 -> clock index (4.6, bars) -> SyncRatio (beats); free Speed: T6 anchor curve 2026-12-01 (norm() was 2–4× too slow in Hz) |
| 163 | LFO 1 Sync | Lfo1Sync | ✅ direct | on -> SyncRatio from clock index; else free |
| 164 | LFO 1 Clocked | - | ❌ unmapped | Global/System/etc. |
| 165 | LFO 1 Start Phase | - | ❌ unmapped | Global/System/etc. |
| 166 | LFO 1 Delay | - | ❌ unmapped |  |
| 167 | LFO 1 Fade | Lfo1Attack / Lfo1Decay | 🟡 approximation | bipolar: raw>64 -> Attack=(raw-64)/63, raw<64 -> Decay=(64-raw)/64, 64 -> both 0 |
| 170 | LFO 1 Keytrack | - | ❌ unmapped |  |
| 172 | LFO 2 Shape | - | ❌ unmapped |  |
| 173 | LFO 2 Speed | LFO NSpeed | ✅ direct | Clock-Index norm |
| 175 | LFO 2 Sync | - | ❌ unmapped |  |
| 176 | LFO 2 Clocked | - | ❌ unmapped | Global/System/etc. |
| 177 | LFO 2 Start Phase | - | ❌ unmapped | Global/System/etc. |
| 178 | LFO 2 Delay | - | ❌ unmapped |  |
| 179 | LFO 2 Fade | Lfo2Attack / Lfo2Decay | 🟡 approximation | as 167 |
| 182 | LFO 2 Keytrack | - | ❌ unmapped |  |
| 184 | LFO 3 Shape | - | ❌ unmapped |  |
| 185 | LFO 3 Speed | LFO NSpeed | ✅ direct | Clock-Index norm |
| 187 | LFO 3 Sync | - | ❌ unmapped |  |
| 188 | LFO 3 Clocked | - | ❌ unmapped | Global/System/etc. |
| 189 | LFO 3 Start Phase | - | ❌ unmapped | Global/System/etc. |
| 190 | LFO 3 Delay | - | ❌ unmapped |  |
| 191 | LFO 3 Fade | Lfo3Attack / Lfo3Decay | 🟡 approximation | as 167 |
| 194 | LFO 3 Keytrack | - | ❌ unmapped |  |

## Envelopes (Filter/Amp/Env3/Env4) (SDATA 195-244)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 196 | Filter Envelope Mode | - | ❌ unmapped | Global/System/etc. |
| 199 | Filter Envelope Attack | Filter1Env* + Filter2Env* | ⚠️ deviation | Blofeld: ONE filter env for F1+F2; Iridium: separate F1/F2 envs -> both set |
| 200 | Filter Envelope Attack Level | - | ❌ unmapped | Global/System/etc. |
| 201 | Filter Envelope Decay | Filter1Env* + Filter2Env* | ⚠️ deviation | Blofeld: ONE filter env for F1+F2; Iridium: separate F1/F2 envs -> both set |
| 202 | Filter Envelope Sustain | Filter1Env* + Filter2Env* | ⚠️ deviation | Blofeld: ONE filter env for F1+F2; Iridium: separate F1/F2 envs -> both set |
| 203 | Filter Envelope Decay 2 | - | ❌ unmapped | Global/System/etc. |
| 204 | Filter Envelope Sustain 2 | - | ❌ unmapped | Global/System/etc. |
| 205 | Filter Envelope Release | Filter1Env* + Filter2Env* | ⚠️ deviation | Blofeld: ONE filter env for F1+F2; Iridium: separate F1/F2 envs -> both set |
| 208 | Amplifier Envelope Mode | - | ❌ unmapped | Global/System/etc. |
| 211 | Amplifier Envelope Attack | AmpEnv* | ✅ direct | norm |
| 212 | Amplifier Envelope Attack Level | - | ❌ unmapped | Global/System/etc. |
| 213 | Amplifier Envelope Decay | AmpEnv* | ✅ direct | norm |
| 214 | Amplifier Envelope Sustain | AmpEnv* | ✅ direct | norm |
| 215 | Amplifier Envelope Decay 2 | - | ❌ unmapped | Global/System/etc. |
| 216 | Amplifier Envelope Sustain 2 | - | ❌ unmapped | Global/System/etc. |
| 217 | Amplifier Envelope Release | AmpEnvRelease | 🟡 approximation | T3 anchor curve 2026-12-01 (0→0,29 · 32→0,31 · 64→0,50; ≥64 extrapoliert) — IR was ~2× too fast |
| 220 | Envelope 3 Mode | - | ❌ unmapped | Global/System/etc. |
| 223 | Envelope 3 Attack | FreeEnv1/2* | ✅ direct | norm |
| 224 | Envelope 3 Attack Level | - | ❌ unmapped | Global/System/etc. |
| 225 | Envelope 3 Decay | FreeEnv1/2* | ✅ direct | norm |
| 226 | Envelope 3 Sustain | FreeEnv1/2* | ✅ direct | norm |
| 227 | Envelope 3 Decay 2 | - | ❌ unmapped | Global/System/etc. |
| 228 | Envelope 3 Sustain 2 | - | ❌ unmapped | Global/System/etc. |
| 229 | Envelope 3 Release | FreeEnv1/2* | ✅ direct | norm |
| 232 | Envelope 4 Mode | - | ❌ unmapped | Global/System/etc. |
| 235 | Envelope 4 Attack | FreeEnv1/2* | ✅ direct | norm |
| 236 | Envelope 4 Attack Level | - | ❌ unmapped | Global/System/etc. |
| 237 | Envelope 4 Decay | FreeEnv1/2* | ✅ direct | norm |
| 238 | Envelope 4 Sustain | FreeEnv1/2* | ✅ direct | norm |
| 239 | Envelope 4 Decay 2 | - | ❌ unmapped | Global/System/etc. |
| 240 | Envelope 4 Sustain 2 | - | ❌ unmapped | Global/System/etc. |
| 241 | Envelope 4 Release | FreeEnv1/2* | ✅ direct | norm |

## Modifier (SDATA 245-260)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 245 | Modifier 1 Source A | - | ❌ unmapped |  |
| 246 | Modifier 1 Source B | - | ❌ unmapped |  |
| 247 | Modifier 1 Operation | - | ❌ unmapped |  |
| 248 | Modifier 1 Constant | - | ❌ unmapped |  |
| 249 | Modifier 2 Source A | - | ❌ unmapped |  |
| 250 | Modifier 2 Source B | - | ❌ unmapped |  |
| 251 | Modifier 2 Operation | - | ❌ unmapped |  |
| 252 | Modifier 2 Constant | - | ❌ unmapped |  |
| 253 | Modifier 3 Source A | - | ❌ unmapped |  |
| 254 | Modifier 3 Source B | - | ❌ unmapped |  |
| 255 | Modifier 3 Operation | - | ❌ unmapped |  |
| 256 | Modifier 3 Constant | - | ❌ unmapped |  |
| 257 | Modifier 4 Source A | - | ❌ unmapped |  |
| 258 | Modifier 4 Source B | - | ❌ unmapped |  |
| 259 | Modifier 4 Operation | - | ❌ unmapped |  |
| 260 | Modifier 4 Constant | - | ❌ unmapped |  |

## Modulation (16 slots) (SDATA 261-308)

Matrix amounts:  anchor curve (M1, 2026-12-01: 64→0,5 · 77→0,512 · 90→0,614 · 103→0,882 · 116/127→1,0; lower side mirrored) — the old linear /254 compressed 3–10×.

2026-11-18 notes for all rows: src "After Touch" = **17.0** (Poly AT decision, see header); in serial
routing dst "F2 Cutoff"/"F2 Reson." are remapped to **DF Amount (95)** / **DF Color (96)** (P1-2);
new dsts mapped: "AE Attack" -> AmpEnv Attack (109), "LFO1-3Speed" -> LFO1-3 Speed (145-147).
Still unmapped dsts (need live `param-info 2480` for v14 enum values): AE Decay/Sustain/Release,
FE Release, F1/F2 Drive/Pan/FM, RMod Level/Bal., NoiseLevel/Bal., O1-3 FM/Balance, M1-4 Amount;
srcs without equivalent: Control W-Z, Unisono V., Modifier 1-4, Sustain/Foot/Breath.

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 261 | Modulation 1 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 262 | Modulation 1 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 263 | Modulation 1 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 264 | Modulation 2 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 265 | Modulation 2 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 266 | Modulation 2 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 267 | Modulation 3 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 268 | Modulation 3 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 269 | Modulation 3 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 270 | Modulation 4 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 271 | Modulation 4 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 272 | Modulation 4 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 273 | Modulation 5 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 274 | Modulation 5 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 275 | Modulation 5 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 276 | Modulation 6 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 277 | Modulation 6 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 278 | Modulation 6 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 279 | Modulation 7 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 280 | Modulation 7 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 281 | Modulation 7 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 282 | Modulation 8 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 283 | Modulation 8 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 284 | Modulation 8 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 285 | Modulation 9 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 286 | Modulation 9 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 287 | Modulation 9 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 288 | Modulation 10 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 289 | Modulation 10 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 290 | Modulation 10 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 291 | Modulation 11 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 292 | Modulation 11 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 293 | Modulation 11 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 294 | Modulation 12 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 295 | Modulation 12 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 296 | Modulation 12 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 297 | Modulation 13 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 298 | Modulation 13 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 299 | Modulation 13 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 300 | Modulation 14 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 301 | Modulation 14 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 302 | Modulation 14 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 303 | Modulation 15 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 304 | Modulation 15 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 305 | Modulation 15 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 306 | Modulation 16 Source | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 307 | Modulation 16 Destination | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |
| 308 | Modulation 16 Amount | Matrix-Slots (Src/Dst/Amount/OnOff) | 🟡 approximation | Press combos -> After Touch; amount bipolar centered at 0.5; 'On PW/Wave' -> WTn Position (wavetable osc) or WFn Warp (waveform) |

## Arpeggiator / pattern (SDATA 309-382)

| SDATA | Blofeld parameter | Iridium qpat target | Status | Deviation / Notes |
|---|---|---|---|---|
| 311 | Arpeggiator Mode | ArpOn + PlayerMode + Latch | 🟡 approximation | off→(0,1,0); on→(1,1,0); One Shot→on + note; Hold→(1,1,1). PlayerMode=1 written on EVERY conversion (P4). v0.7.0 Phase 1; device semantics TODO ARP-M2/M9 |
| 312 | Arpeggiator Pattern | ArpPattern | 🟡 approximation | off→'1' (0); any pattern → '1' + note (no user patterns on the Iridium; ROM best-fit bridge = ARP-M6, Phase 2) |
| 314 | Arpeggiator Clock | ArpStepLength | 🟡 approximation | note-value bridge: verified 1/8→7, 1/16→10 exact; others nearest verified anchor + note; clamps (1/96, multi-bar) + note; full runtime table = ARP-M1/M3 |
| 315 | Arpeggiator Length | ArpGate | ❌ unmapped | Phase 1 leaves the template value + note when arp on; gate/duty-cycle bridge needs ARP-M4 + Length value table (Q1) |
| 316 | Arpeggiator Octave | ArpOct | ⚠️ deviation | identity clamped min(raw,3); raw 4..9 (5..10 oct) → 4 oct + note (upper bound Q8) |
| 317 | Arpeggiator Direction | ArpAlgo | 🟡 approximation | Up/Down/Alt Up/Alt Down → 0/1/2/4; boundary-repeat 2/4 vs 3/5 = ARP-M5 |
| 318 | Arpeggiator Sort Order | ArpSortOrder | ✅ direct | identity 0..5 (labels match 1:1, spec §4.14) |
| 319 | Arpeggiator Velocity | ArpVeloMode | ⚠️ deviation | Each/First/Last Note identity 0..2; fix 32/64/100/127 → Each Note + note (runtime values Q7) |
| 320 | Arpeggiator Timing Factor | ArpSwing | ❌ unmapped | ArpSwing fixed 0.5 neutral; note when raw ≠ 0 (per-step swing not representable) |
| 322 | Arpeggiator Ptn Reset | ArpReset | 🟡 approximation | with 323: reset off→0; on→raw 1..15 (limits 2..16); Ptn Length 1 → 0 + note (Iridium limit min 2); notes-vs-steps Q11/ARP-M6b |
| 323 | Arpeggiator Ptn Length | ArpReset | 🟡 approximation | see 322 |
| 326 | Arpeggiator Tempo | TimeBpm | ❌ unmapped | not converted: device-global side effect (policy TODO.md §5; scale Q3 = ARP-M7, load side effect Q4 = ARP-M8) |
| 327-342 | Arp Pattern Step/Glide/Accent 1-16 | - | ❌ unmapped | 32 step bytes → ONE grouped note when arp on or non-default; bitfield decode (Q6) + ROM bridge (ARP-M6) are Phase 2 |
| 343-358 | Arp Pattern Timing/Length 1-16 | - | ❌ unmapped | see 327-342 |
| 379 | Category | - | ❌ unmapped | Global/System/etc. |

## Statistics

- ✅ direct: 41
- 🟡 approximation: 76
- ⚠️ deviation: 8
- ❌ unmapped: 165
- **total: 290 Blofeld parameters**

