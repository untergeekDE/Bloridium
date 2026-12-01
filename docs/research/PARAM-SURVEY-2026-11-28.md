# Parameter Survey Blofeld ↔ Iridium — Measurement Journal (2026-11-28)

Campaign per spec `docs/research/superpowers/specs/2026-11-28-param-survey-design.md`
(reuse-first revision) and plan
`docs/research/superpowers/plans/2026-11-28-param-survey.md`.
Raw data: `recordings/param_survey/*.jsonl` (local, not in the repo);
this journal holds the curated results, curves and verdicts.

Method: `CALIBRATE.md` §1 — INIT isolation, verified loads, readback-verified
sets, one capture per condition on both devices, physical quantities only
(no score, no ear verdicts in the table). Verdict bands: pitch ±10 cents
(strict), times ratio 0.75–1.33, levels ±1.5 dB, mod→pitch ±10 %,
mod→cutoff ±2 dB, rate ±10 %; post-hoc re-appliable.

Reuse-first provenance: `imported (source, date)` · `spot-check` ·
`extend (source)` · `fresh`. Tainted re-measured rows: T1/T2 (0.6.3 curve
switch post-dates the 0.6.2 Lin anchors), T7 (pre-0.6.6 dead-LFO artifact
suspicion), F7 (0.6.8 spread fix changes this mapping).

## Session 0 — rig probe (2026-11-28)

`recordings/param_survey/probe.json` (raw), run with `--probe --single-mode`
after a rig incident, see below.

| Check | Result | Consequence |
|---|---|---|
| CC7 vs `MainVolume` collision | **no** (set 0.3, CC7=127 → still 0.3000) | L2 runs with normal CC hygiene; `_skip_ir_cc7` stays inactive |
| Noise floor Iridium In 5/6 | **−96.15 dBFS** | USB ground loop gone after the restart (was ≈ −58 dBFS) — quiet runs probably unnecessary; `needs_quiet` still guards at runtime |
| Noise floor Blofeld In 3/4 | −93.84 dBFS | clean |
| f0 on INIT programs (C4, note 60) | Blofeld 261.67 Hz · Iridium 261.67 Hz (−0.3 cent) | both alive and in tune |
| Launchpad DIN port | not connected | only needed if `needs_quiet` triggers anyway |
| Blofeld Single mode | confirmed on the device | rig precondition met |

**Rig incident (first real DTD-protocol occurrence):** before the probe the
Iridium received *nothing* over USB — QUIR shell silent (0 bytes), notes
silent (−82 dBFS peak) — while the ports were still enumerated. The user
power-cycled the device; afterwards the shell answered (drain: 2816 bytes of
buffered output) and the noise floor dropped from ≈ −58 to −96 dBFS.
Lesson: an enumerated-but-silent Iridium after a DTD restart needs one more
power-cycle; the ground-loop floor is not a constant — re-measure it at the
start of every session (2 s of silence) and do not trust a stale probe value
for level verdicts.

## Session 1## Session 1 — pitch & filter rows (2026-11-28)`recordings/param_survey/session1.jsonl` (170 planned conditions; seeds + fresh
measurements after two runner fixes: verify tolerance 5e-3 for the 3-decimal
QUIR readback; pitch-row sanity via `f0_of`). Two rig incidents, see §Session 0
(enumerated-but-silent Iridium; both were the readback-tolerance bug, not DTD).

| Row | Verdict | Evidence (bf vs irr, fresh take 1 unless noted) | Action |
|---|---|---|---|
| F1 Coarse | ✅ **confirmed** | 14 points, worst **1.65 cent**; e.g. raw 52: 131.0/131.0 Hz; raw 76: 523.0/523.0 Hz | none |
| F2 Detune | ✅ **confirmed** | 18 points (incl. 4 seeds), worst **1.19 cent**; spot points re-validated the 2026-11-21 calibration | none |
| F3 Cutoff parallel | 📏 curve (method-limited) | raw 32: 69.5/69.5 Hz **exact**; raw 48: 179.5/175.0 (bf rings +48 cent above the manual's semitone-step claim — new anchor data); above raw ~80 the self-osc ring drops below the input peak on BOTH devices (FFT peak = note) and the raw-64 IR ring is marginal (seed 440 vs fresh 261.5) | anchor-curve proposal for the BF ring deviation at the low end; ring method reliable only raw 32–80 |
| F4 Cutoff serial | ⚠️ setup-broken (no converter verdict) | BF serial chain did not engage F2 in the isolation context (peak = input sine at every condition; IR DigiFormer data exists as anchors) | fix the isolation's serial context (F2 enable/type/routing bytes), re-measure; A12 on real sounds says the serial mapping basically works |
| F5 Resonance | 📏 **curve** | bf 24.3→36.6 dB vs irr 23.9→36.1; **+6.2 dB at raw 32** (IR compresses at the low end), ≤0.5 dB above raw 64; ≥ raw 120 the Blofeld self-oscillates (sanity correctly refused — threshold ~113 confirmed) | anchor curve: boost the IR norm in the raw 0–64 region (e.g. norm(raw/80) instead of /113) |
| F6 Keytrack | 📏 curve (setup-sensitive) | raw 0 (fixed cutoff): both track identically (n72 centroid 8604/8538 Hz — cutoff sits between fundamental and harmonics there); raw ≥ 96: large divergence (n48: bf 4265 vs irr 1469, −65 %) — reference point/curve of FilterNKeytrack differs | focused re-measure with cutoff ≈ 2×f0 (measurable regime), then anchor curve |
| F7 Unisono Detune (0.6.8: Detune+Spread) | 📏 **curve** | 5 voices, widths: raw 16: 1.39 vs 0.43 Hz (**31 %**), raw 32: 2.70 vs 0.54 (**20 %**), raw 64: 5.36 vs 2.47 (46 %), raw 127: 10.61 vs 9.04 (85 %) — the 2026-11-21 compression finding, now quantified under the joint 0.6.8 mapping | anchor curve for low-detune boost; IR device curve logged as anchors (0.10→1.00) |
| F8 Unisono Count | ✅/📏 borderline | count itself readback-verified (authoritative); width at detune 127: 7.51/7.77 (2 v), 8.30/9.15 (4 v, +10.2 %), 6.45/9.01 (8 v) — same ballpark, the width metric cannot separate counts (known) | count mapping stands; no audio action |

Runner/estimator lessons (folded into the fixes, see commits):
- Blofeld SHAPES: **0 = off** (silence!), 2 = Saw, 4 = Sine — isolation must
  never use 0.
- Filter 2 Type 0 = off → serial chain silent; serial isolation needs F2 type ≥ 1.
- FFT-peak cutoff measurement saturates on the input note once the self-osc
  ring drops below it — a two-peak estimator (ring vs note) would extend F3.
- Monotonicity verdicts need a 2 %-of-span deadband (0.02 dB noise dips are
  not sign flips).


## Session 2 — time rows (2026-11-28)

`recordings/param_survey/session2.jsonl`. Three runs: (1) sustain-0 programs
died before the capture window; (2) fast DTD exhaustion; (3) full row-wise pass
after the pre-roll/note-off fixes. Honest mixed outcome — the anchor-dense
rows carry real curves; four estimator designs need raw-audio debugging
(keep_raw was NOT saved this session — that decision is reverted for all
remaining/follow-up measurements).

| Row | Verdict | Evidence | Action |
|---|---|---|---|
| T1 Attack / T2 Decay / T4 FilterEnv | ⚠️ estimator-open | measures implausible (T1 non-monotone 3.34→2.98 s; T2 all-nan bf) — the pk−20 dB window estimator does not fit the sustain-plateau program shape | save npy, debug offline, re-measure |
| T3 Release | 📏 **curve** (partial) | raw 32/64: bf 0.298/0.836 s vs irr 0.127/0.460 s — **IR release ~2× too fast** (ratio 0.43); raw 0 sub-frame (nan), raw 96/127 −60 dB target unreached in 4.5 s | anchor curve (release still norm() in the converter); lengthen tail for raw ≥ 96 |
| T5 Glide | ✅ **confirmed** (seed-based) | equal-time anchors match EXACTLY (bf=irr: 0.155/0.592/1.013/2.117 s at raw 50/64/70/85); fresh spot points underestimate (C5-onset anchor needs plateau logic) | none; t1-plateau fix for future fresh runs |
| T6 LFO Speed | 📏 **curve** (seed-based = complete A7 curve) | raw 20-80: bf 0.45-30.65 Hz vs irr 0.11-16.32 Hz — IR **2-4× too slow** (the known finding, now the anchor table) | implement the Hz bridge (fix session) |
| T7 LFO Fade | ⚠️ estimator-open | 0.300 s constant = the estimator returns the first window, not a 50 % crossing | debug offline with saved audio |
| T8 Clocked LFO | ⚠️ estimator-open (partial data) | non-monotone at raw 106; rates measured but unstable | re-check with keep_raw |
| T9 Delay time | ⚠️ setup-open | bf echo spacing CONSTANT 0.054 s across raw 32-127 — byte 149 (p4 free time) does not change the BF delay; either wrong param slot or clocked-sync default | investigate the BF delay param layout |

Session-2 rig/estimator lessons:
- M.capture's 0.35 s pre-roll hides envelope peaks for fast stages —
  envelope rows need pre ≈ 0.05 (the v5 onset-protocol lesson, now in the
  runner).
- audio.record start latency (0.1-0.3 s) shifts threaded note-offs —
  known-instant anchors must be combined with plateau detection
  (`_plateau_noteoff_idx`).
- QUIR readback is 3-decimal; verify tolerance 5e-3.
- After a DTD freeze, short power-cycles often leave the USB shell dead;
  a 10-15 s full discharge recovers it (twice confirmed).
- Without saved raw audio, estimator debugging means re-measuring. All
  remaining rows get keep_raw.

## Session 3 — level & velocity rows (2026-11-28)

`recordings/param_survey/session3.jsonl` (94 conditions after two fixes: L1 byte
63 = Osc 2 Level — the SDATA layout interleaves level/balance, 62 is O1 Balance;
RingmodOsc1ToOsc2 is the real pid name — 'RingmodOsc12' was a MAPPING-MASTER
shorthand that find-pid does not know). Level verdicts are computed on
per-device MEDIAN-NORMALIZED curves: the rig has a **~9 dB input-gain offset**
between the Blofeld (Scarlett In 3/4) and Iridium (In 5/6) channels — measured
directly on an identical program (−24.6 vs −33.6 dBFS). Absolute dB across
devices is meaningless; depth measures are gain-independent and stay absolute.

| Row | Verdict | Evidence (normalized where noted) | Action |
|---|---|---|---|
| L1 Osc levels | 📏 curve (marginal) | after normalization worst **1.7 dB** at raw 96 — the norm() level mapping is close | none urgent |
| L2 MainVolume | 📏 **curve** | normalized: raw 32 −6 dB (bf) vs −12 dB (irr), raw 127 +6 vs +12 — the IR MainVolume scale is ~**2× compressive** vs norm() | anchor curve |
| L3 RingMod | 📏 **curve** | depth slope: raw 127 +12 dB (bf) vs +6 dB (irr) — the IR ringmod amount grows at **half** the Blofeld slope | anchor curve |
| L4 Drive | ❗ amount-scale broken | bf THD −92→−17→−14 dB (raw 0→32→127, healthy); **irr THD constant −28.5 dB for every DriveAmount 0.25–1.0** — the verified param does not scale the distortion (on/off only) | mapping fix: check what DriveAmount actually drives on OS 4.1.0b2 |
| L5 AmpVelo | ⚠️ artifact-suspect | velocity curves per gain measured, but raw 0 shows v20 loudest/v127 −60 dB on BOTH devices — capture artifact suspected (velocity-order/tail) | re-measure with keep_raw + randomized velocity order |
| L6 FilterVelo | ⚠️ artifact-suspect | centroids vary with VELOCITY (1325→681 Hz bf) but are IDENTICAL across the FilterNVeloAmount sweep on both devices — the param shows no effect in this isolation context | re-check param context; keep_raw follow-up |

Session-3 rig lessons:
- SDATA mixer bytes are level/balance INTERLEAVED (61 O1-Lvl, 62 O1-Bal,
  63 O2-Lvl, 64 O2-Bal, 65 O3-Lvl, 66 O3-Bal).
- qpid names must come from the qpat template/refs, never from doc shorthand
  ('RingmodOsc12' vs the real RingModOsc1ToOsc2).
- Input-gain offset ~9 dB between the two devices' audio paths — level rows
  normalize per device; future rigs should match input gains first.

## Session 4 — mod matrix & FX rows (2026-12-01)

`recordings/param_survey/session4.jsonl` — **186 records: 165 fresh + 21 imported
seeds** (M1 7, M2 8, M3 6; the 4 A3/L8 seeds were retracted mid-session, below).
First launch failed instantly (`unknown port 'Iridium Keyboard (MIDI 2.0) MIDI 2.0'`
— the Iridium was not on MIDI); after user USB reconnect + powercycle the loop ran
**M1–M8, L7, L8 to completion with ZERO unverified applies** (no DTD all evening —
possibly thanks to the fresh powercycle). L9/L10 (stretch) were deferred, not
measured. Every condition measures BOTH devices — Blofeld at the raw sweep value,
Iridium at `convert(raw)` — so each bf-axis record already carries the matched
pair; the judge pairs per condition, and the irr-axis conditions add the
device-scale anchors.

| Row | Verdict | Evidence | Action |
|---|---|---|---|
| M1 Constant→O1 Pitch | 📏 **curve** | bf −0.01→14 semi (raw 64→103), pinned at 75 semi from raw 116 (tracker ceiling); irr −13.8→+24 semi (0→1.0, the doc asymmetry). At matched convert positions the IR is ~3–10× shallower — the amt_bipolar ÷254 divisor compresses | anchor curve (MATRIX_PITCH_CAL stands); divisor calibration |
| M2 LFO1→Pitch | ⚠️ broken@112 = tracker limit | bf depth peaks 43.0 cents @112 then falls to 25 @120/127 — the A8-predicted tracker under-read at extreme vibrato; irr 30→38 cents (0.80→1.00, monotone) | anchor table ≤112; raw 120/127 stay estimator-open (documented) |
| M3 LFO1→F1 Cutoff | 📏 **curve**, top open | bf lock-in 0.03→20.8→43.5 dB (64→112→127, dip @120); irr 14.5→12.0→10.9 dB DECREASING at 0.80→1.00 (IR-side saturation or estimator limit at extreme cutoff sweeps) | cutoff-mod anchor ≤0.75; top end estimator-open |
| M4 Filter1EnvAmount | ✅ **confirmed** | bf cutoff 413→2927 Hz (saturates ≥103), irr 372→2976 Hz — ceiling match within 1.7 %; the A10 confound is resolved by fresh verified applies | none; note irr@0.25 = 6255 Hz outlier (harmonic-lock artifact, outside judged range) |
| M5 PWM→WF2 Warp | 📏 **curve** (flag = V-bottom noise) | both axes the expected bipolar V (neutral at center); the judge flip @32 comes from sub-dB noise at the flat bottom (irr 0.47 vs 0.60 dB). Real finding: IR warp depth **5.5× (raw 0) to 9× (raw 127) weaker** | warp-amount anchor curve; quantifies TODO_MEASURE 2026-11-21 |
| M6 Pulse PW | 📏 curve | endpoints match (raw 127 = 50 % duty ↔ PW 0.50: even harmonics vanish, −80/−85 dB both); mid-range even/odd deviates up to 12.3 dB (bf 25 % duty 1.8 dB vs IR PW 0.25 = 7.1 dB) — the IR Square+PW is not timbre-identical to the Blofeld pulse. irr 0.25 ≡ 0.75 mirror = even-harmonic physics ✓ | byte-aligned mapping stands; timbre deviation documented |
| M7 AmpMod→Volume | 📏 **curve** | both V-shaped; mid positions agree (bf@112 9.9 dB ↔ irr 7.8–10 dB); the IR Volume-mod saturates at ~10.4 dB while bf reaches 69 dB @127 (near full tremolo); worst 67.9 dB (normalized) at the top | tremolo anchor curve; amt_bipolar compresses + IR range saturates |
| M8 Pan (Constant→Filter1 Pan) | ❗ broken@64 = polarity question | IR textbook bipolar (−66/0/+66 dB @0.25/0.50/0.75); bf reads +73 (raw 0), **+21.6 @raw 64 (lean at neutral!)**, −42 @127 — apparent direction inversion + asymmetric swing | polarity follow-up with a known-pan factory patch BEFORE touching the convert (candidates: convert sign, L/R wiring 3/4, Blofeld pan-mod neutral ≠ 64) |
| L7 ChorusSpeed | ⚠️ broken@127 = estimator ceiling | AM-rate estimator tracks both devices to ~16 Hz (bf@64 16.5 ↔ irr@0.50 15.0 — good match), under-reads beyond on BOTH (bf 12.2/10.7 @96/127; irr 1.9 @0.75) | norm() mapping plausible in the reliable band; spectral-sideband estimator follow-up for the top |
| L8 ReverbMix→ReverbGain | 📏 **curve, worst 2.4 dB** | after 3 fixes + seed retraction (below): bf −45.9/−37.9/−33.6/−33.5 dB (mix 32/64/96/127, monotone, saturating); matched pairs within 2.4 dB — **the mix mapping is good**. Decay slopes: bf ≈ −8.6 vs irr ≈ −11.4 dB/s at ReverbTime=norm(100) — **IR reverb decays ~30 % faster** | mix mapping stands; ReverbTime anchor curve |

Session-4 rig lessons:

- **Seed protocols must match to the byte.** L8's first fresh sweep read dry-floor
  values everywhere despite readback-verified applies: the FX2 reverb TIME byte is
  148, and the A3 protocol (tor_ group) ran it at **100**, the row had 64 — the
  tail decayed before `_est_reverb_tail`'s +1.0 s window. Symptom signature:
  "all fresh values ≈ floor/gain-0 level, takes inconsistent".
- **FX rows need `f0_expected: 0`.** The wet Blofeld reverb biases the f0 tracker
  +61 cents at high mix (shimmer in the tail); the sanity gate RETRY-looped
  bf≥64 until the row stalled (L7/L9 had the flag, L8 lacked it). Rule: every
  row whose audible character legitimately shifts f0 (FX, vibrato) disables the
  f0 gate and relies on readback verification instead.
- **Floor-vs-floor artifacts:** with the reverb off (gain 0) or on a dead capture,
  `held` and `tail` both sit at the interface floor and their difference reads
  ~0 dB — "no reverb" masquerading as a loud tail (−1.27, −6.65 observed).
  `_est_reverb_tail` now returns nan when the tail-window mean is below −85 dB.
- **Two dead captures occurred** (both devices at floor for one take). The runner
  has no dead-capture guard; the estimator floor-guard now converts them to nan
  instead of garbage. Candidate runner improvement: post-capture floor check.
- **Seed retraction (L8):** after the time fix the fresh bf tails still read
  −45.9 vs the A3 seed's −27.9 @mix 32 — A3 ran a hand-built saw + open-filter
  program (SOUND+OPEN), not the INIT isolation base. Per the spec's same-protocol
  admission rule the 4 A3 seeds were retracted; the row judges the fresh curve
  alone. The A3 data remains valid AS A3's protocol.
- The tracker stack saturates on extreme modulations: static-pitch ceiling at
  ±75 semi (M1), vibrato under-read at raw >112 (M2), cutoff-lock ambiguity at
  the extremes (M3, irr@0.25 outlier in M4) — every extreme region gets an
  explicit estimator-open note instead of a number.
