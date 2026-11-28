# Parameter Survey Blofeld ↔ Iridium — Design (2026-11-28)

## Intent

One fresh, systematic measurement pass over **every parameter that can be
sensibly compared between Blofeld and Iridium via audio A/B**, recorded in a
single master table. The user explicitly chose the **full fresh pass**: all
parameters are re-measured under one protocol and one rig state, including the
already-calibrated ones.

Why: the existing calibrations grew piecemeal (A1–A12, 2026-11-14 … 11-27).
A complete pass (a) re-validates the 10 shipped calibrations in one dataset,
(b) closes the ~18 never-measured gaps (level, velocity, keytrack, resonance
curve, release, drive, FX parameters …), and (c) replaces the grown candidate
list in `CALIBRATE.md` §3 with a complete inventory that says, per parameter:
measured how, result, verdict, action.

## Goals

- **Master table** in `CALIBRATE.md`: every comparable parameter with
  Blofeld raw sweep → measured audio-domain quantity on **both** devices,
  deviation, verdict, action. Plus a "not comparable" section.
- **Fresh measurements** for all ~30 inventory rows under the
  `CALIBRATE.md` §1 method (INIT → isolate → sweep → measure → anchors):
  verified loads, readback-verified sets, one capture per condition with
  both devices.
- **Measurement journal** `docs/research/PARAM-SURVEY-2026-11-28.md` with
  raw data, curves and fits per parameter; raw captures as JSONL under
  `recordings/param_survey/`.

## Non-goals

- **Implementing** new anchor curves in `qpat_map.py`. Each parameter whose
  measurement demands a curve gets its own fix session afterwards
  (existing process: anchors + regression test + version bump). The survey
  delivers the data and the verdict.
- Bank-level A/B re-measurements (RF100, scores) — this campaign measures
  physical quantities, not similarity scores.
- Qualitative comparisons of enums (shapes, filter/FX types, drive curves).

## Anti-goals

- Measuring with unverified edit buffers — every applied condition is
  readback-verified (QUIR garbage right after `init-patch`, dead matrix rows).
- Using the similarity score as a verdict. The campaign measures Hz, s, dB,
  semitones, bandwidth (CALIBRATE.md §1.6 "Score vs ear").
- Silently changing global settings on either unit — rig changes are
  announced; anything beyond sound/edit-buffer state asks first.

## Constraints

- Rig (FINDINGS.md): Blofeld USB ch 5 (Single mode), Iridium Part 1 = ch 6
  only, audio In 3/4 + 5/6 @ 48 kHz, CC123 + CC7=127 hygiene before every take.
  **Default: everything over USB** (QUIR shell *and* notes/CC), exactly like the
  recent calibration runs A8–A11; the ground-loop floor ≈ −58 dBFS on In 5/6
  is measured at session start and every quantity is driven ≥ 18 dB above it.
  For floor-crossing quantities only (**quiet runs**): USB is unplugged *after*
  a readback-verified apply and notes travel via Launchpad DIN — the Launchpad
  must be connected for sessions containing quiet runs; its CoreMIDI port name
  is resolved by the session rig check (`scan_ports.py`).
- **DTD USB leak (known OS 4.1.0b2 bug):** after many QUIR shell commands the
  Iridium exhausts its USB transfer descriptors ("No free DTD!") and must be
  power-cycled. This is a *scheduled* part of the campaign, not an incident:
  each session budgets 1–2 restarts, rows are chunked so a restart falls
  between conditions, the runner resumes from its JSONL log, and after every
  restart the current row's INIT + base values + condition are re-applied
  and readback-verified before recording continues (patch state after a
  power cycle is not trusted).
- Method is fixed: `CALIBRATE.md` §1. Existing harness: `scripts/_measure.py`
  (`load_sndd_actual`, `capture`, descriptors), `scripts/profile_todo_measure.py`
  (`with_overrides`, `overrides_for`, `IridiumState`, `apply_fx`, estimators),
  `calib_*` / `profile_*` runners.
- Hardware-agnostic: generic MIDI/audio interfaces, no firmware-private paths
  beyond what the existing scripts already use.

## Approaches considered

| Approach | What | Trade-off |
|---|---|---|
| **A — full fresh pass (chosen)** | Re-measure all inventory rows under one protocol/rig state | ~2–3× hardware time vs. B; redundancy for 10 recently calibrated params accepted for one consistent dataset |
| B — gaps + spot-check | Measure only never-measured rows, keep existing anchors | Half the time, but a mixed-date dataset and no re-validation; rejected by the user ("von vorn an") |
| C — inventory only | Table with statuses, no measurements | Rejected — the user wants measurements |

The user picked A explicitly.

## Inventory (the survey table rows)

Legend "prior": ✅ calibrated · 📏 measured but open detail · ❓ never measured.
Sweeps always include the neutral value (zero check) and both extremes.

### Group F — Frequency / pitch (quantity: Hz, semitones, cents, bandwidth)

| # | Parameter (Blofeld → Iridium) | Quantity | Estimator / runner | Sweep (raw) | Prior |
|---|---|---|---|---|---|
| F1 | Osc Octave/Semitone (1/2, 17/18, 33/34 → OscNCoarsePitch) | fundamental (semitones) | `fft_peak_hz`, init-sine sweep | −12/−7/−1/0/+1/+7/+12 semi | partial (semitone-leak fix, A020) |
| F2 | Osc Detune (3/19/35 → OscNFinePitch) | cents via heterodyne | `inst_pitch_semi` | 32/48/56/64/72/80/96 | ✅ 11-21 |
| F3 | F1/F2 Cutoff parallel (78/98 → FilterN CutOff) | Hz (spectral peak / self-osc) | Hz bridge (calib 200–205 style) | 32/48/64/80/96/112 | ✅ 11-14 |
| F4 | F2 Cutoff serial (98 → DigiFormerAmount, per Former model) | Hz | as F3, per model (Nave/PPG LP24 …) | as F3 × 2 models | 📏 A12: no global scalar |
| F5 | Filter Resonance (80/100 → FilterNReso / DigiFormerColor) | dB peak at f₀ vs flat | band-ratio around f₀ | 0/32/64/80/96/104/112/120/127 | 🟡 threshold only (cos 0.06–0.44) |
| F6 | Filter Keytrack (86/106 → FilterNKeytrack) | ΔHz per octave (notes 48/60/72) | f₀ per note | 0/32/64/96/127 | ❓ (Test E cos 0.86/0.89) |
| F7 | Unisono Detune (59 → UnisonoDetune) | spectral width around f₀ | `spectral_width` (≥3 s takes) | 0/16/32/64/96/127 | 📏 IR compressed at low values |
| F8 | Unisono Count (58 → UnisonoCount) | readback + width at Detune 127 | readback (authoritative) | 0/2/4/8 voices | ❓ readback only |

### Group T — Times (quantity: seconds, Hz for LFO rate)

| # | Parameter | Quantity | Estimator / runner | Sweep (raw) | Prior |
|---|---|---|---|---|---|
| T1 | AmpEnv Attack (211 → AmpEnvAttack) | 10–90 % time | `calib_envelope*` | 0/32/64/96/127 | ✅ anchors 11-22 |
| T2 | AmpEnv Decay (213 → AmpEnvDecay) | −20 dB time | as T1 | 0/32/64/96/127 | ✅ anchors 11-22 |
| T3 | AmpEnv Release (217 → AmpEnvRelease) | −60 dB after **known** note-off | `record_release` + scripted note-off time (not detection) | 0/32/64/96/127 | ❓ still linear |
| T4 | FilterEnv Attack/Decay/Release (199/201/205 → Filter1/2Env*) | cutoff trajectory (Hz), same thresholds | Hz tracking on centroid | as T1–T3 | ❓ never separated |
| T5 | Glide Rate (57 → GlideRate) | 10–90 % glide C3→C5 | `profile_glide_sweep` | 40/50/64/70/85/100 | ✅ anchors 11-21 |
| T6 | LFO Speed (161/173/185 → LfoNSpeed) | Hz from RMS envelope (`mod_freq`) | `profile_lfo_measure` | 20/30/40/50/60/70/80 | 📏 curves exist, converter linear |
| T7 | LFO Fade (167/179/191 → LfoNAttack/Decay) | half-time of depth ramp | depth-profile over time | 16/40/64/80/96/112 | 📗 semantics unresolved |
| T8 | Clocked LFO (Sync 163/175/187 → LfoNSync/SyncRatio) | LFO periods per beat @ 120 BPM default | as T6, tempo documented | all clock indices | ❓ (16/100 bank-E sounds) |
| T9 | FX Delay time (146–159 p4/p11) | echo spacing (autocorrelation of tail) | tail autocorrelation | 4–5 lengths | ❗ not converted at all (A3) |

### Group L — Levels (quantity: dB)

| # | Parameter | Quantity | Estimator / runner | Sweep (raw) | Prior |
|---|---|---|---|---|---|
| L1 | Mixer Osc Level 1–3 (61/63/65 → OscNVol) | dB RMS vs reference osc | `rms_db` | 0/32/64/96/127 | ❓ norm assumed |
| L2 | Amplifier Volume (121 → MainVolume) | dB RMS | `rms_db` | 0/32/64/96/127 | ❓ norm assumed; CC7-exception row (see rig probe) |
| L3 | RingMod Level/Balance (71/72 → RingmodOsc12) | dB at f₂−f₁/f₂+f₁ sidebands | FFT band ratio | 0/32/64/96/127 | ❓ |
| L4 | Filter Drive (81/101 → FX Drive) | THD + dB gain at f₀ | THD estimator (new, sine) | 0/32/64/96/127 (+ curves qualitatively) | ❓; measured in a context where the converter actually writes FX Drive: **12 dB LP + drive** or **F2 drive** — the `24dB sat. LP` route skips FX1 Drive by design (`qpat_map.py:1089`) and the sat-LP alternative itself is a mapping-strategy question, out of scope |
| L5 | AmpVelo (122 → matrix Vel→Volume) | dB vs velocity | velocity sweep 20/40/60/80/100/127 | ×3 gains | ❓ unipolar trap unverified |
| L6 | Filter Env Velocity (88/108 → FilterNVeloAmount) | cutoff shift vs velocity | velocity sweep × cutoff | as L5 | ❓ (cos 0.36–0.81) |
| L7 | FX Chorus Rate/Depth/Mix (130–143 → Chorus*) | rate: Hz (AM demod); depth: mod dB; mix: wet/dry dB | `mod_freq`/`modulation_depth`/tail | rate ×4, depth ×4, mix ×4 | ❓ (mix only via A3 reverb analogue) |
| L8 | Reverb Mix/Decay (145/146–159 → ReverbGain/ReverbTime) | tail dB @+1 s / decay slope | A3 tail method | mix ×4, decay ×4 | mix ✅ (A3), decay ❓ |
| L9* | Flanger/Phaser Rate/Depth/Mix (stretch) | as L7 | same estimators as L7 | rate/depth/mix ×3 each | ❓ — *session 4 only if time permits; same runner as L7* |
| L10* | FX Delay Feedback (stretch) | dB decay per repeat | tail level per echo | feedback ×4 | ❓ — *as L9* |

### Group M — Modulation depths (quantity: semitones, dB, Hz)

| # | Parameter | Quantity | Estimator / runner | Sweep (raw) | Prior |
|---|---|---|---|---|---|
| M1 | Matrix→Pitch amount (51 → Constant→Osc1Pitch) | semitones via heterodyne | `calib_lfo_pitch` style, constant src | 64..127 (6 pts) | ✅ MATRIX_PITCH_CAL 11-21 |
| M2 | LFO→Pitch depth (direct + matrix) | cents via heterodyne | `calib_lfo_pitch` | 64/72/80/88/96/104/112/120/127 | ✅ ≤ 88; ❓ > 88 (8 sounds) |
| M3 | LFO→F1/F2 Cutoff depth | centroid mod depth (dB) | `calib_lfo_cutoff` | 64..127 (6 pts) | ✅ ≤ 103; ❓ A9b (20 sounds) |
| M4 | Filter Env Amount (87/107 → FilterNEnvAmount) | **peak** cutoff shift (transient) **and sustained** cutoff position, separately | Hz tracking; A11 result folded in | 64..127 (6 pts) × sustain 1.0/0.5 | 🟡 A10/A11: sustain not carried |
| M5 | PWM Amount (10/27/43 → WF Warp) | spectral change + mod depth | pulse test patch, `modulation_depth` | 0/32/64/96/127 | 📗 converter bug (amt≠0 vs ≠64) + weak warp |
| M6 | Pulsewidth static (9/25/41 → OscNWaveformPW / WT Position) | spectrum vs PW (harmonic ratios) | FFT harmonic ratio, pulse osc | 0/32/64/96/127 | 🟡 "direct", never measured |
| M7 | Amp Mod amount (124 → matrix→Volume) | tremolo depth dB | `modulation_depth` on RMS | 64..127 (4 pts) | ❓ |
| M8 | Filter Pan amount (95 → matrix→F1 Pan) | stereo balance dB | `pan_desc` | 0/64/127 | ✅ Test E cos 0.998 |

**33 core rows** (F1–F8, T1–T9, L1–L8, M1–M8) plus two optional stretch rows
(L9/L10, only if session 4 has time). F4 is the serial-routing variant of F3
and runs in the same session with the same estimator.

### Not comparable (documented, not measured)

- Enums, only qualitative: osc shapes/wavetables, filter types, FX types,
  drive curves, envelope modes, glide modes.
- Architecture-specific, deliberately unconverted: oscillator FM, modifiers,
  arpeggiator/pattern, LFO shape (unmapped), Control W–Z, osc keytrack/bend
  range, noise colour.
- Routing (parallel/serial) — structural, covered by the F3/F4 split.

## Protocol (per parameter)

1. **INIT isolation** (CALIBRATE.md §1.1): Blofeld init sound A066 with SDATA
   byte overrides, single sine, FX bypassed, all init modulation paths off;
   Iridium `init-patch` + **exactly the shipped converter output** for the
   base values (`overrides_for`), then the one parameter under test swept via
   readback-verified set-param.
   **Two value axes per row** (project precedent: `GLIDE_IRR_ANCHORS`,
   `ENVELOPE_TIME_ANCHORS` were built this way): the Blofeld **raw axis**
   (5–7 points) *and* the Iridium **device-scale axis** (norm 0–1, 4–6 points)
   are both swept, so a 📏 verdict arrives with the anchor data a fix session
   needs (an IR sweep at converted values only could confirm the mapping but
   not propose corrected values — the A9b lesson). Exception: rows with a
   manual-documented linear identity (CALIBRATE.md rule of thumb (b)) get a
   3-point IR spot-check instead of the full axis.
   **Sub-slot coverage:** bundled rows measure a representative slot plus the
   slots with known divergence history — pitch/detune: Osc 1 + Osc 3 (Osc 3
   was the semitone-leak slot, 0.6.1); levels: Osc 1 + Osc 2; LFOs: LFO 1 +
   LFO 2 (E090); filters: F1 and F2 are separate rows already (F3/F4/F5).
   Not every slot × every value — per-slot sweeps only where a leak has
   actually happened or the code paths differ.
2. **Verification**: Blofeld `load_sndd_actual` (device-normalized SDATA is
   the truth), Iridium ≥1 s after `init-patch`, per-condition readback of the
   parameter under test, FX dry confirmed.
3. **One capture, both devices** per condition; ≥2 takes for noisy quantities
   (unisono width, tail levels); fundamental sanity check on every capture.
4. **Sweep** as listed; neutral value as zero check; extremes included.
5. **Record** JSONL per row under `recordings/param_survey/` with resume
   support (skip conditions already in the log).
6. **Verdict per row**: ✅ confirmed (identity/anchors hold) · 📏 curve needed
   (systematic deviation → anchor table proposal) · ❗ broken (mapping wrong
   or inert) · n/a (inert on both). No score, no ear verdict in the table —
   physical quantities only.

### Verdict bands (what ✅ means, numerically)

✅ requires **every** sweep point within band plus monotonicity where the
quantity is monotone; a systematic monotone deviation beyond band at any
point → 📏 (with the affected region noted); non-monotone or inert where the
other device reacts → ❗.

| Quantity | ✅ band | Notes |
|---|---|---|
| pitch, cutoff, keytrack (Hz) | ±10 cents or ±5 % Hz, whichever is looser | heterodyne/FFT estimators are ~1-cent precise; 10 cents is inaudible |
| times (attack/decay/release/glide) | ratio 0.75–1.33 per point | pre-calibration errors were 2–6×, so this band still catches everything real |
| levels (dB) | ±1.5 dB | above the measured noise floor |
| mod depth → pitch | ±10 % relative | |
| mod depth → cutoff | ±2 dB | |
| LFO rate (Hz) | ±10 % | |

Bands are **post-hoc re-appliable** to the recorded curves, so they can be
tightened or loosened later without re-measuring. Re-validation of the 10
shipped calibrations means "prior anchor values confirmed within band by the
fresh curves"; a prior anchor outside the band is flagged as drift or method
change, not silently replaced.

### Session-start rig checks (read-only)

Ports discovered (`scan_ports.py`, incl. the Launchpad DIN name), Blofeld in
Single mode, Iridium Global > MIDI on, both devices at A440 / no transpose
(play one note, measure f₀), tempo default 120 BPM documented, USB noise
floor on In 5/6 measured. Plus one empirical probe that decides a protocol
rule:

- **CC7 vs `MainVolume` probe:** set `MainVolume` via the shell, send CC7,
  read `MainVolume` back. If CC7 writes the same parameter, row L2 runs with a
  **sanctioned hygiene exception** — CC7 sent once at row start, every
  condition applied and readback-verified immediately before its take, no
  CC7 re-send in between (the default hygiene would otherwise silently reset
  the L2 condition and fake an "Iridium inert" ❗ verdict).

### Quiet runs (USB unplugged, notes via DIN)

Only for quantities whose range necessarily crosses the −58 dBFS floor:
T9 delay tails at low feedback, L3 sidebands at low level, L4 THD points
whose harmonics fall below the floor, L8 reverb mix-0 and decay-tail points.
Procedure: apply + readback-verify the condition with USB connected, unplug,
take ≥ 2 takes, replug. Points that stay below the floor even in quiet runs
are marked "below floor, n/a" instead of getting a false verdict.

## Sessions (grouped to minimize rig reconfiguration)

| Session | Rows | Estimator focus |
|---|---|---|
| 1 — Pitch & filters | F1–F8 | FFT/heterodyne/Hz bridge, self-osc, spectral width |
| 2 — Times | T1–T9 | envelope thresholds, glide, LFO rate/fade, tail autocorrelation |
| 3 — Levels & velocity | L1–L6 | RMS/THD, velocity sweeps |
| 4 — Mod depths & FX | M1–M8, L7–L8, L9*/L10* (stretch) | heterodyne depth, centroid depth, AM demod, reverb tail |

Each session: rig check (ports, Single mode, Global>MIDI on, noise floor) →
rows in table order → log written incrementally → session summary appended to
the journal. Estimated 2.5–3.5 h per session; sessions are independent and
resumable, so they can run on different days. Each session includes a
**planned mid-session Iridium restart checkpoint** (DTD USB leak) with full
re-verification of the measurement state afterwards.

## Deliverables

1. `docs/research/PARAM-SURVEY-2026-11-28.md` — per-row setup, raw values,
   both-device curves, fits, verdicts.
2. `CALIBRATE.md` — §2 becomes the complete master table (all 33 rows with
   status + source); §3 candidate list is dissolved into it; new "not
   comparable" section.
3. `recordings/param_survey/*.jsonl` — raw captures, resumable.
4. `TODO_MEASURE.md` / `FIXES_HISTORY.md` updated with the survey outcome.

## Left to the builder (plan level)

- Runner structure: one `scripts/param_survey.py` with row groups (pattern:
  `profile_todo_measure.run_group`) vs. extending the existing `calib_*`
  scripts; JSONL schema with resume.
- New estimators in detail: THD (sine + harmonics), chorus rate (AM
  demodulation window vs rate), release windowing around the **known**
  note-off time, ringmod sideband ratio.
- Velocity-sweep plumbing (capture already takes `vel`; loop it).
- Exact sweep value adjustments when a range proves inert (musical range rule,
  CALIBRATE.md §1.6).
- Order of rows within a session.

## Calls made here (correct if wrong)

- **FX scope**: only the 2–3 core parameters per mapped FX type
  (chorus/flanger/phaser: rate/depth/mix; drive: amount/gain; delay:
  time/feedback; reverb: mix/decay) — not all 14 slots per type.
- **Clocked LFO** is measured against the default 120 BPM tempo, documented as
  such (a tempo-sync rig with a shared clock is out of scope).
- **Release** uses the scripted note-off time as the reference instant (the
  old blocker was *detecting* note-off; the runner knows when it sent it).
- Master table lives in `CALIBRATE.md` (it is the calibration inventory per
  CLAUDE.md); the journal is a research doc as usual.
- Language English, per repo rule.

## Builder-check resolutions (2026-11-28)

A fresh subagent reviewed this design for plannability. Six points came back;
all are resolved in this document (none required a user decision):

1. **IR-side value axis** — resolved: two-axis sweep per row (Blofeld raw +
   Iridium device scale), identity rows trimmed to a 3-point spot-check
   (protocol step 1). Grounded in the anchor precedent (`GLIDE_IRR_ANCHORS`,
   `ENVELOPE_TIME_ANCHORS`) and the A9b lesson.
2. **Bundled rows / sub-slot coverage** — resolved: representative slot +
   known-divergent slots (Osc 3 semitone leak, LFO 2/E090); no blanket
   per-slot expansion (protocol step 1).
3. **Rig plumbing & noise floor** — resolved: USB for everything by default
   (as in A8–A11), quiet runs (USB unplugged, DIN notes) only for
   floor-crossing quantities, "below floor, n/a" as the honest fallback
   (constraints + quiet-runs section).
4. **Verdict bands** — resolved: numeric bands per quantity, post-hoc
   re-appliable to recorded curves (verdict-bands section). Flagged to the
   user as vetoable — these drive fix-session prioritization.
5. **FX scope & drive context** — resolved: flanger/phaser + delay feedback
   are explicit stretch rows (L9/L10), chorus/reverb/delay-time/drive carry
   the core completeness claim; L4 measures in a context where the converter
   writes FX Drive (12 dB LP + drive or F2), verified against
   `qpat_map.py:1089`.
6. **CC7 vs `MainVolume` collision** — resolved: empirical probe at session
   start; if they collide, L2 gets a sanctioned hygiene exception (rig-check
   section). This would otherwise fake an "Iridium inert" verdict on L2.
