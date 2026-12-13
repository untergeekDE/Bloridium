# CALIBRATE.md — Measurement-Based Calibration of Blofeld → Iridium Mappings

One-parameter-at-a-time hardware calibration: how we turn converter mappings
from assumptions into measured curves. Every table below lives (or should live)
as anchor points in `bloridium/qpat_map.py`; the raw measurement data and
analysis are documented in `docs/research/<TOPIC>-<date>.md`.

**Rule of thumb:** a mapping may ship only with (a) a measured calibration,
(b) a manual-documented identity (e.g. both sides linear in the same unit), or
(c) an explicit `TODO` comment naming the calibration task. `norm(raw)` on a
parameter whose device scale is logarithmic/exponential is a bug, not a
shortcut.

---

## 1. Method: INIT → isolate → sweep → measure → anchors

### 1.1 Isolate (both devices start from a known INIT state)

- **Blofeld**: the init sound is `dumps/banks/A/A066.bin` ("Init"). The test
  program is built **offline** as SDATA byte overrides
  (`profile_todo_measure.with_overrides`) — single sine oscillator, FX
  bypassed, *all* of the init sound's own modulation paths switched off
  (matrix rows, Osc Pitch Source, F1/F2 Mod, Amp Mod, PWM/FM sources). Only
  the parameter under test varies.
- **Iridium**: QUIR `init-patch` resets the edit buffer to factory init. The
  values under test are then applied as **exactly the shipped converter
  output** (`overrides_for(sdata)` = `qpat_map.blofeld_to_qpat_params`), never
  hand-picked values — the calibration must measure the converter, not an
  idealized setting.

### 1.2 Verified load (never trust a silent set)

- **Blofeld**: `M.load_sndd_actual()` (scripts/_measure.py) sends the SNDD to
  the edit buffer and reads it back; the *actual* (device-normalized) SDATA is
  used for the conversion, not the intended one.
- **Iridium**: after `init-patch`, wait ≥ 1 s, then apply the base values with
  **readback verification and retry**. Right after `init-patch` the QUIR shell
  answers get/set-param with memory garbage (measured 2026-11-26) — an
  unverified base apply silently kills any row that is never re-sent.
- Per condition: verify the parameter/row under test by readback before
  recording; verify FX bypass (`apply_fx({"kind": "dry"})`).

### 1.3 One capture, both devices

`M.capture()` plays the same note on both synths and records all Scarlett
channels at once (Blofeld in 3/4, Iridium in 5/6). Any difference in the two
audio tracks is attributable to the mapping under test. Preconditions:

- Iridium audio via DIN (USB plugged in only for the QUIR shell; ground loop).
- CC123=0 + CC7=127 on all channels before every take.
- Blofeld in **single** mode (Shift+Sound/Multi — a channel scan cannot detect
  multi mode; checked on the device, see `check_blofeld_mode.py`).
- Part 1 only (ch 6) on the Iridium.

### 1.4 Sweep and measure

Vary one raw value across the musically relevant range (include the neutral
value as a zero check and the extremes). Measure the **audio-domain quantity**
— Hz, seconds, dB, semitones — with an estimator suited to the signal:

| Quantity | Estimator | Where |
|---|---|---|
| Instantaneous pitch (sine) | complex heterodyne + unwrapped phase | `calib_lfo_pitch.inst_pitch_semi` |
| Fundamental (sanity check) | FFT peak / autocorrelation | `fft_peak_hz`, `diag_lfo.pitch_hz` |
| Tremolo depth/rate | RMS envelope + synchronous demodulation | `profile_lfo_measure.mod_freq/depth_profile` |
| Glide time | 10–90 % transition of the pitch glide | `profile_glide_sweep` |
| Attack/decay times | 10–90 % attack, −20 dB decay (Lin curve) | `calib_envelope*` |
| Filter cutoff | Hz at self-oscillation / spectrum peak | calib 200–205 |

Every capture gets a **fundamental sanity check** (FFT peak must sit at the
expected pitch — a wrong patch in a buffer shows up here immediately). Rows
whose audible character legitimately shifts f0 (FX wet tails, deep vibrato)
disable the gate (`f0_expected: 0`) and rely on readback verification instead.

### 1.5 Anchors, not factors

Fit the result as an **anchor table** raw → device value and interpolate
logarithmically where the device is log-scaled (time, Hz). Implement in
`qpat_map.py` next to the mapping function, add/adjust a regression test that
freezes the anchors, document the measurement in
`docs/research/<TOPIC>-<date>.md`, bump the version, note it in
`FIXES_HISTORY.md`.

### 1.6 Expensive lessons (pitfalls)

- **Edit buffer must be INIT before layering diffs.** A run with the user's
  last selection ("Prophet Brass", slot 200) in the buffer produced ~8 semi of
  fake depth at ~400 Hz (2026-11-26).
- **QUIR shell flakiness:** memory-dump garbage right after `init-patch`;
  "No free DTD!" (USB transfer descriptors exhausted) after many commands →
  power-cycle, scripts resume from their logs. After a freeze, short
  power-cycles often leave the USB shell dead — a 10–15 s full discharge
  recovers it (twice confirmed); an enumerated-but-silent Iridium needs one
  more power-cycle.
- **Dead rows:** a swallowed set-param leaves a matrix row inert while the
  readback of *other* params looks fine — verify the row under test, not just
  anything.
- **Estimator windows:** the heterodyne lowpass must be far below the LFO
  period but long enough to crush the 2nd harmonic (24 ms window let 2×f₀
  ripple fake a "523 Hz rate"; 60 ms is correct for LFOs ≤ ~3 Hz). At extreme
  modulation depths (> ±15 semi) the heterodyne loses lock — keep sweeps in
  the musical range or use slower LFO rates.
- **Score vs ear:** `spec_mad_db` rewards spectral brightness; the 0.6.5
  env-amount (+8.0 score) sounded worse and was reverted in 0.6.7. Calibration
  is the honest third way: measure the physical quantity instead of trusting
  either.
- **Iridium scales are rarely linear** in time/frequency — never map with
  `norm()` where the device is log-scaled (cutoff, glide, envelope times,
  LFO speed were all wrong before calibration).
- **Seed protocols must match the row protocol to the byte** (2026-12-01,
  session 4/L8): a seed table measured under a different isolation base or FX
  byte is not an anchor — retract it and judge fresh data alone.
- **Floor-vs-floor artifacts:** when a tail window sits at the interface floor
  (reverb off, dead capture), level differences read ~0 dB and masquerade as
  loud tails — estimators must guard with an absolute floor (−85 dB) and
  return nan.

---

## 2. Master table — the parameter survey (2026-11-28 → 2026-12-01)

**Shipped in 0.7.0 (2026-12-01, fix queue TODO_MEASURE.md §0 items 1-7):** the anchor
proposals of rows T6, L2, T3, F5, F7, M1 and L8 are implemented as anchor curves in
`bloridium/qpat_map.py` (`lfo_speed_norm`, `main_volume_norm`, `amp_release_norm`,
`blofeld_reso_norm`, `unison_detune_norm`, `amt_bipolar`, `REVERB_TIME_FACTOR`) and
frozen by `tests/test_survey_anchors.py`. Rows M2/M3/M5/M7 keep their documented
ceilings (IR-side saturation / range limits); M8 pan and L4 drive need the hardware
follow-ups before any convert change. Follow-up release 0.7.1 (2026-12-02, A/B
findings E001/E050/E086, not survey rows): matrix Ctrl rows 25 %, WF-Warp row
amounts 24 %, comb-first routing for F1 Comb+/Comb-, noise level sqrt lift
(`noise_level_norm`) — see `FIXES_HISTORY.md` § 0.7.1.

One row per survey row, measured per §1 by the `param_survey` campaign
(spec: `docs/research/superpowers/specs/2026-11-28-param-survey-design.md`,
journal with per-session evidence and curves:
`docs/research/PARAM-SURVEY-2026-11-28.md`, whose "Consolidated row reference"
section carries the raw→IR anchor proposals a fix session needs).

Verdict legend: ✅ confirmed (within band) · 📏 curve (mapping works but needs
an anchor curve) · ⚠️ open (estimator or setup limitation — no verdict yet) ·
❗ broken (mapping defect found) · — not measured. Verdict bands: pitch ±10
cents · times ratio 0.75–1.33 · levels ±1.5 dB (per-device median-normalized)
· mod→pitch ±10 % · mod→cutoff ±2 dB · rate ±10 %. Provenance:
`imported (source, date)` · `spot-check` · `extend` · `fresh` — the spec's
reuse-first classes; tainted older data (T1/T2/T7/F7) was re-measured fresh.

### 2.1 Shipped calibrations the survey confirmed

| Row | Parameter BF → IR | Qty | Verdict | Worst deviation | Provenance | Action |
|---|---|---|---|---|---|---|
| F1 | Osc Octave/Semitone → `OscNCoarsePitch` | pitch | ✅ | 1.65 cent / 14 pts | imported (semitone_slots 2026-11-22) + fresh | none |
| F2 | Osc Detune → `OscNFinePitch` | pitch | ✅ | 1.19 cent / 18 pts (±203 cent/unit) | imported (PROFILING-INIT 2026-11-21) + spot-check | none |
| T5 | Glide Rate → `GlideRate` | time | ✅ | equal-time anchors match exactly (0.155/0.592/1.013/2.117 s) | imported (GLIDE-2026-11-21) + spot-check | none |
| M4 | Filter Env Amount → `FilterNEnvAmount` | mod_pitch (Hz) | ✅ | sustain cutoff ceiling 2927 vs 2976 Hz (1.7 %) | fresh (A10 unverified applies → deliberately unseeded) | none; A11 sustain-folding stays a converter fix (FILTER-ENV-2026-11-27) |

### 2.2 Curve verdicts — anchor proposals exist (journal § consolidated reference)

| Row | Parameter BF → IR | Qty | Worst deviation @region | Provenance | Anchor/action |
|---|---|---|---|---|---|
| F3 | F1/F2 Cutoff parallel → `FilterNCutOff` | pitch | raw 32 exact; raw 48 +48 cent (bf rings above the semitone-step claim); method-limited ≥ raw 80 (ring below note on both) | imported (calib 200–205, 2026-11-14) + spot | low-end bf anchor; two-peak (ring vs note) estimator extends range |
| F5 | Resonance → `FilterNReso` | level | +6.0 dB @32 (IR compresses low end); ≤0.5 dB ≥64 | imported (self-osc threshold 113) + fresh | low-end boost anchor (norm(raw/80) class) |
| F7 | Unisono Detune → `UnisonoDetune`(+Spread) | mod_pitch | 31 % @16, 20 % @32, 46 % @64, 15 % @127 | fresh (0.6.8 joint mapping) | low-detune boost anchor |
| T3 | AmpEnv Release → `AmpEnvRelease` | time | ratio 0.43 @32 (take-spread-limited: takes 0.298/0.046 s); 64 → 0.55; raw ≥96 open | fresh | release anchor curve (still `norm()`); verify raw 32 in the fix session |
| T6 | LFO Speed → `LfoNSpeed` | rate | IR 2–4× too slow (raw 40: 2.63 vs 1.09 Hz) | imported (LFO-2026-11-21-A7) + fresh | implement the Hz bridge — anchors in the journal (A7 curves) |
| L1 | Mixer Osc Levels → `OscNVol` | level | 1.7 dB @96 (normalized) | fresh | none urgent |
| L2 | Amplifier Volume → `MainVolume` | level | 7.8 dB @32 — IR scale ~2× compressive | fresh | anchor curve |
| L3 | RingMod → `RingmodOsc12` | level | 6.0 dB @0 — IR slope ~half | fresh | anchor curve |
| M1 | Matrix→Pitch → Constant→`Osc1 Pitch` | mod_pitch | ratio 0.05 @77 — `amt_bipolar` (÷254) compresses 3–10×; bf top tracker-capped at 75 semi | imported (MATRIX_PITCH_CAL 2026-11-21, IR axis) + fresh | divisor/anchor calibration |
| M2 | LFO→Pitch depth → matrix | mod_pitch | ≤ raw 112 stands (43 cents @112); 120/127 tracker-limited (25 cents) | imported (LFO-PITCH-CALIB 2026-11-26, A8) + fresh incl. IR 0.80–1.00 | anchor ≤112; top documented estimator-open |
| M3 | LFO→Cutoff depth → matrix | mod_cutoff | bf 43.5 dB @127 vs IR 9.6–13.8 dB falling at 0.80–1.00 (top open) | imported (LFO-CUTOFF-CALIB 2026-11-26, A9) + fresh | anchor ≤0.75; top end open |
| M5 | PWM → `WF2 Warp` | mod_cutoff | warp depth 5.5× (raw 0) to 9× (raw 127) weaker at the extremes; V-bottom flag is sub-dB noise | fresh (A1 pre-QUIR-fix → deliberately unseeded) | warp-amount anchor; 0.7.1 ships the A/B ear verdict (row amount 24 %, FIXES_HISTORY) — depth ceiling stays open |
| M6 | Pulsewidth → `OscNWaveformPW` | level | 12.3 dB mid-range even/odd deviation; endpoints match (square ↔ evens vanish); 0.25≡0.75 mirror = physics | fresh | byte-aligned mapping stands; timbre deviation documented |
| M7 | AmpMod → matrix→`Volume` | level | mid positions agree; IR saturates ~10.4 dB, bf reaches 69 dB @127 | fresh | tremolo anchor curve |
| L8 | ReverbMix → `ReverbGain` | level | 2.4 dB @32 — mix mapping good; decay slope IR −11.4 vs bf −8.6 dB/s (IR ~30 % faster) | fresh (A3 seeds retracted: protocol mismatch) | mix stands; `ReverbTime` anchor curve |

### 2.3 Open rows — estimator or setup limitations (no mapping verdict yet)

| Row | Parameter BF → IR | Limitation | Provenance | Next step |
|---|---|---|---|---|
| F4 | F2 Cutoff serial → `DigiFormerAmount` | bf serial chain did not engage in the isolation (peak = input sine everywhere) | fresh | fix serial isolation context (F2 enable/type/routing bytes), re-measure |
| F6 | Filter Keytrack → `FilterNKeytrack` | centroid regime; raw ≥96 diverges −65 %, raw 0 identical | fresh | re-measure at cutoff ≈ 2×f0 (measurable regime) |
| T1/T2/T4 | AmpEnv Attack/Decay, FilterEnv times | estimator implausible (T1 non-monotone; T2 all-nan bf; T4 irr ~4.6 s constant) | fresh (T1/T2 tainted re-measure) | offline npz debugging, then re-measure |
| T7 | LFO Fade → `LfoNAttack/LfoNDecay` | 0.300 s constant = first-window artifact | fresh (tainted re-measure) | offline npz debugging |
| T8 | Clocked LFO → `LfoNSync/SyncRatio` | rates measured but non-monotone @106 — INVALID: the setup wrote SDATA 163 (Sync/shared-LFO), not 164 (Clocked); the Blofeld never ran clocked (byte split, 0.7.4 / FIXES_HISTORY). CONFIRM session 2026-12-06 (`confirm_073_074.py` part c, SDATA 164): raw 108 → bf 2.659 Hz = Tabellensoll (0.75 Beats @120) ✓, Iridium Ratio 21 läuft identisch ✓ Struktur bestätigt; raw 96 → bf 0.638 Hz ≠ Soll 1.0 Hz (Tabelle/Tempo offen) | fresh | re-measure with the fixed setup (SDATA 164) + keep_raw; Gerätetempo BEIDER Geräte dokumentieren (Iridium ≈120 BPM laut Ratio-Referenz) |
| T9 | Delay time (FX2 p4) | bf "constant 0.054 s" = fundamental-period artifact (session 4: echo_spacing on a held tone returns f0's period) | fresh | re-measure with short notes (discrete bursts) or the step-edge estimator |
| L5 | AmpVelo → Vel→Volume | velocity artifact suspected on both devices | fresh | re-measure keep_raw + randomized velocity order |
| L6 | FilterVelo → `FilterNVeloAmount` | param shows no effect in the isolation context | fresh | re-check the param context |
| L7 | ChorusSpeed → `ChorusSpeed` | AM-rate estimator ceiling ~16 Hz (both devices); mid-band matches (16.5 vs 15.0 Hz @0.5) | fresh | norm() plausible in band; spectral-sideband estimator for the top |
| M8 | Pan → matrix→`Filter1 Pan` | polarity question: bf +21.6 dB lean at NEUTRAL amount, direction apparently inverted vs IR, asymmetric swing (+73/−42) | fresh (Test E is a cos — no position data importable) | known-pan factory-patch follow-up BEFORE any convert change (candidates: convert sign, L/R wiring 3/4, pan-mod neutral ≠ 64) |

### 2.4 Not measured

| Row | Parameter | Status |
|---|---|---|
| L9 | FlangerSpeed → `FlangerSpeed` | stretch row, deferred (`--include-stretch`) |
| L10 | Delay Feed → `DelayFeed` | stretch row, deferred; estimator (`_est_echo_decay`, step-edge) is built and synthetic-tested |

### 2.5 Not comparable (documented, not measured)

- **Enums, only qualitative:** osc shapes/wavetables, filter types, FX types,
  drive curves, envelope modes, glide modes.
- **Architecture-specific, deliberately unconverted:** oscillator FM,
  modifiers, arpeggiator/pattern (own design:
  `docs/research/ARPEGGIATOR-DESIGN-2026-11-28.md`), LFO shape, Control W–Z,
  osc keytrack/bend range, noise colour.
- **Routing (parallel/serial):** structural, covered by the F3/F4 split.

### 2.6 Former §3 candidates → survey rows (dissolved 2026-12-01)

| Old candidate | Now |
|---|---|
| 1 `LfoNSpeed` Hz bridge | T6 measured — anchor data exists, implementation pending (top fix priority) |
| 2 Clocked LFOs | T8 open |
| 3 LFO fade semantics | T7 open |
| 4 Filter Env Amount scale | M4 confirmed; the A11 sustain-folding remains a converter fix (FILTER-ENV-2026-11-27) |
| 5 Envelope release times | T3 curve — anchor proposal exists |
| 6 Filter keytrack | F6 open (regime problem) |
| 7 PWM amount / pulsewidth | M5 (warp 5.5–9× weaker) + M6 (timbre deviation) |
| 8 AmpVelo | L5 open |
| 9 Unisono detune/count | F7 curve / F8 borderline-OK (count readback authoritative) |
| 10 LFO→Pitch depth, large region | M2 — stands ≤112, top tracker-limited |
| 11 LFO→Cutoff depth, deep region | M3 — anchor ≤0.75, top open (the A9b unblock delivered) |
| 12 Sustained filter position (A11) | converter fix candidate (not a survey row); scale confirmed by M4 |
| 13 Drive/FM amounts | L4 broken — see §2.7 |

### 2.6b CONFIRM-073-074 queue (Session 2026-12-06, `confirm_073_074.py`)

Empirische Bestätigung der 0.7.3/0.7.4-Änderungen am Init-Sound + Upload-Check:
`docs/research/CONFIRM-073-074-2026-12-06.md` (Kernbefund: Slots 200/201 hielten
den pre-0.7.3-Build — Import nachtragen; Konverter/SD-Paket waren korrekt).
Neue Kalibrier-/Fix-Queue-Einträge aus der Session:

| # | Thema | Befund (Anker) | Aktion |
|---|---|---|---|
| Q1 | T6 Zusatzanker | raw 36 → Iridium +11 % zu schnell (1.851 vs bf 1.666 Hz); raw 20/40 exakt. **2026-12-06 re-anchored (ab_slots_followup):** (35, 0.334), (50, 0.481), (58, 0.555), (60, 0.574) — raw 50 bf 5.29 Hz (E002, alt −11 %), raw 58 bf 9.63 Hz (A001, alt −16 %); Achse log-linear ~8.1 ln-Hz/Unit | Anker drin (0.7.8); Region raw 20-35 und >60 per Sweep verifizieren |
| Q2 | Wheel-Skalierung pro Ziel | Ziel `Pitch`: Viertelung ~20× zu schwach (raw 90: bf +149 vs irr +7 cent); voll ≈ 83–89 % + IR-Clamp ±20 Halbton vs bf ±62.5. Ziel Cutoff: **einheitlich 1/4 bestätigt** (0.7.7, Ohr-Urteil E001; 0.7.6s 1/16 war unhörbar — Wahrnehmung folgt dem Oberton-Verlust: bf −2.4 dB vs irr −0.2 dB bei 1/16). **Filter-N-Mod Nicht-Wheel: 0.105** (0.7.8, Nutzer-Anker A001 raw 103 → +8 % Display) | Nur Pitch offen: Wheel→Pitch-Init-Sweep, dann Skalierung pro Zielklasse |
| Q3 | Ctrl-Zeilen-Form (LFO×MW) | **Gelöst in 0.7.6:** Amount=0.5 (Konstantterm weg — bf ist bei Wheel 0 stumm), Tiefe im CA via `modwheel_product_ca` (Skal 1.0: raw 82 → CA 0.4488, Bracket 0.44–0.455 aus CA-Sweep am vollen Sound; neutrale Raws → CA exakt 0.5 = Phantom-Vibrato tot, E003: 1.25 → 0.15 semi bei Wheel 127). **Live-Check 2026-12-06:** physisches Wheel gated die Ctrl-Zeile korrekt (0.21 semi @ 4.7 Hz bei Anschlag) | Ohr-Frage offen: Nutzer meldete „kein Vibrato" — Messung zeigt bf-Niveau (0.21–0.34 semi vs bf 0.31); Entscheidung bf-Match vs deutlicher |
| Q4 | Produkt-CA-Kurve | `MODIFIER_PRODUCT_CTRL_GAIN=6` ist ein Punkt-Anker (raw 77 → CA 0.57 am Pitch-Ziel); CA-Antwort steil nichtlinear (0.512→0.079×, 0.625→8.6×) | CA-vs-Raw-Sweep je Zielklasse (Pitch/Mix), E048-Charakter am Mix-Ziel per Ohr verifizieren |
| Q5 | LFO-Quell-Tiefe am Ziel `Pitch` | LFO→Pitch amt 77: irr ~12× schwächer als die Constant→Osc1Pitch-Kalibrierung nahelegt (amp ratio 0.073–0.084, alle Raws) | eigene M2-Erweiterung: LFO-Quellamplitude am Ziel Pitch kalibrieren |
| Q6 | Clock-Tabelle Region raw ~96 | bf 0.638 Hz statt Soll 1.0 Hz (2 Beats @120) — BLO_LFO_BARS-Zuordnung oder Gerätetempo | T8-Neumessung mit dokumentiertem Tempo beider Geräte |
| Q7 | Methodik (ab_e001_e003) | Blofeld-Patch-Load **resettet die Controller** (Mod Wheel auf 0) — Wheel erst NACH dem SNDD-Load senden; 50-ms-Zentroid-Snapshots sind bei freilaufenden LFOs/Warp zu verrauscht → robuste Sustain-Estimatoren (Median-Fenster + bandbegrenzte Trajektorien-FFT), QUIR-Shell braucht nach ~120 set-params Settle-Zeit vor dem ersten find-pid; **Zentroid-Trajektorien produzieren Beat-Artefakte** (A001: Detune-Beat lasst die LFO-Rate als 1.29 Hz erscheinen — die Vibrato-Sonde via LFO×MW-Zeile ist der saubere Ratenmesser); Parser-Label „N bars" = CLOCKED-Anzeige (raw≠Label) | Beides in `scripts/ab_e001_e003.py` / `_report.py` / `ab_slots_followup.py` verewigt; bei künftigen Sessions übernehmen |
| Q8 | Random (Blofeld) vs S&H (Iridium) | Nutzer-Erfahrung: S&H braucht deutlich höhere Rate für den Blofeld-Random-Charakter; A002-Messung: Raten passen ungefähr (bf Random ~1.6 Hz @ raw 35 vs irr S&H ~1.9 Hz), Charakter ist der Unterschied (geglätteter Random-Walk vs harte Stufen) | Dedicated Probe: bf Random→Cutoff bei raw ~40-60 vs irr S&H, Modulationsspektrum vergleichen → ggf. Shape-Ersatz (S&H + Glättung via zweite Zeile) oder Ratenfaktor |
| 14 FX parameter scales | L7/L8 (+L9/L10 deferred): chorus speed plausible in band; reverb mix good, `ReverbTime` needs an anchor |

### 2.7 Broken mappings (measured defects, fix-session queue)

| Row | Defect | Fix direction |
|---|---|---|
| L4 | Filter Drive → `DriveAmount`: IR THD constant −28.5 dB for every value 0.25–1.0 — the verified param does not scale the distortion (on/off only) on OS 4.1.0b2 | investigate what `DriveAmount` actually drives; candidate: per-Former-model amount (A12: no global scalar) |
| M8 | Pan: polarity/neutral question — **no convert change before the known-pan follow-up** | follow-up first (see §2.3) |

---

## 3. Tooling quick reference

| Task | Script / helper |
|---|---|
| Survey runner: probe, seed, run `--row X` (resumable), report | `scripts/param_survey.py` (campaign 2026-11-28 → 2026-12-01; sessions 1–4) |
| Blofeld SNDD → edit buffer + verified readback | `scripts/_measure.py: load_sndd_actual` |
| Simultaneous capture, CC hygiene | `scripts/_measure.py: capture` |
| SDATA byte overrides / converted overrides | `scripts/profile_todo_measure.py: with_overrides, overrides_for` |
| Iridium init + verified apply + FX dry | `IridiumState`, `apply_fx`, `base_values` (same file) |
| LFO speed/fade measurement (A7) | `scripts/profile_lfo_measure.py` |
| LFO→Pitch depth calibration (A8) | `scripts/calib_lfo_pitch.py` |
| Envelope time calibration | `scripts/calib_envelope*.py` |
| Glide calibration | `scripts/profile_glide_sweep.py` |
| Init profiling / single-param sweeps | `scripts/profile_init_sweep.py` |
| LFO diagnosis (is the LFO alive?) | `scripts/diag_lfo.py` |
| Full-bank A/B measurement | `scripts/measure_rf100.py` (see README.md) |
