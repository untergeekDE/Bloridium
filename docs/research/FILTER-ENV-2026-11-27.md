# Filter Env Amount / sustained cutoff (A10 + A001, 2026-11-26/27)

> **CORRECTION (user panel knowledge, 2026-11-27):** the conclusions below
> ("Filter1EnvAmount does not carry the sustain") were measured on OUR
> converted patches and are PREMATURE. Architecture facts from the user:
> - there IS a dedicated Filter 1 Env Amount knob;
> - in patch 300 (A001) **the filter env is routed via the mod matrix to
>   the Digital Former** (our serial-mode row: `Src FilterEnv -> Dst 104
>   'DF Amount'`, amount amt_bipolar(100) = 0.642) — that is why the env
>   affects the DF, not Filter 1;
> - re-pointing the routing to Filter 1 makes the parameter influence
>   Filter 1;
> - in a pure init sound (Osc1 only) FilterEnv1Amount affects the cutoff —
>   one of the few hard-wired paths of the Iridium.
> Open questions being probed (scripts/probe_matrix_dst.py): (a) whether
> our written `Dst 109 'Filter1 Cutoff'` (from older export enums, the
> v14 enum warning applies) is still the right numeric value on
> SOM2/4.1.0b2 — A9's inert cutoff rows point at a renumbered enum;
> (b) whether the hard-wired env amount carries the sustain when NO
> matrix row captures the env source (A10's flat IR curve is confounded:
> per-condition sets were not readback-verified and may have been
> swallowed).

Question: A001's converted Iridium sound shows a brightness wobble at the
LFO rate that is NOT the cutoff-mod row (A9: inert), and the user's ear
verdict ("LFO about half seems right") needed a root cause. Suspect: the
static filter position, set by base cutoff + Filter 1 Env Amount x sustain
- the env-amount scale was never calibrated ("clean scale test", open in
TODO_MEASURE since 2026-11-22; the 0.6.5 bipolar variant was ear-reverted
in 0.6.7).

## A10 (INIT framework, scripts/calib_filter_env.py)

Init A066, Osc1 Saw, F1 LP24, cutoff raw 64 (440 Hz), resonance 0,
FE sustain 127 (full), FX off, no LFO. Sustained centroid (skip 1.5 s).

| FE Env Amount raw | BF centroid | IR centroid (converter norm) | IR centroid (direct sweep) |
|---:|---:|---:|---:|
| 64 | 495 Hz | 400 Hz | 412 Hz (0.50) |
| 74 | 596 | 335 | 352 (0.55) |
| 80 | 877 | 334 | 340 (0.60) |
| 88 | 1693 | 335 | 337 (0.65) |
| 96 | 2589 | 335 | 335 (0.70) |
| 100 | 2595 | 335 | 335 (0.75) |
| 103 | 2595 | 334 | 328 (0.80) |
| 112 | 2595 | 337 | 331 (0.85) |
| 120 | 2595 | 331 | 333 (0.90) |
| 127 | 2594 | 324 | 340 (1.00) |

- The **Blofeld** env amount opens the filter dramatically: +10 raw steps
  are clearly audible, from raw 96 on the filter is open (centroid ~2.6
  kHz). Rough scale (sustain 127, base 440 Hz): 64 -> 0 semi, 74 -> +5.4,
  80 -> +12, 88 -> +23, 96 -> ~+40 (saturated).
- The **Iridium `Filter1EnvAmount` (pid 2102) does not move the sustained
  cutoff AT ALL** - flat 324-412 Hz across the full 0.5-1.0 range, both via
  the converter mapping and set directly. Filter1EnvSustain (1.0) was
  written and verified.
- Panel check (user, 2026-11-26): the Filter 1 Env Amount KNOB audibly
  changes the sound on slot 300 - presumably the attack/decay transient,
  NOT the sustained position (all sustained measurements say otherwise).

## A001 cross-check (slot 300, note 60, DF active)

| IR Filter1EnvAmount | BF sustained centroid | IR sustained centroid |
|---:|---:|---:|
| 0.500 | 2593 Hz | 1037 Hz |
| 0.600 | 2593 | 1095 |
| 0.700 | 2593 | 1055 |
| 0.787 (shipped) | 2593 | 1013 |
| 0.900 | 2593 | 1048 |
| 1.000 | 2593 | 1098 |

- The env amount has no consistent effect on A001 either.
- **The core A001 defect: the Blofeld sustains with a fully open filter
  (2593 Hz = the saw's natural centroid), the converted Iridium sits at
  ~1040 Hz - the filter stays half-closed.** This is the main reason the
  converted A001 sounds too dark/too "wobbling" and the LFO movement
  dominates: the static position is wrong, and the wrong static position
  is also what the vibrato/filter movement interacts with.
- Down-sweep anomaly: below 0.5 the centroid *rises* again (0.3 -> 1160,
  0.0 -> 1176) - the parameter's negative range behaves inversely /
  differently (not understood, out of scope for now).

## Consequence -> A11 (TODO_MEASURE)

The Blofeld's sustained filter position is `base + env_amount x sustain`;
the Iridium's Filter1EnvAmount does not carry the sustain. The conversion
must therefore **fold the env sustain contribution into the static
`Filter1CutOff`** (and keep Filter1EnvAmount for the transient):

1. Calibrate the Blofeld shift curve `shift_semi(raw)` at a second base
   cutoff (e.g. raw 50) to confirm the shift is in semitones, not Hz.
2. Calibrate how the sustain level scales the shift (sustain raw sweep).
3. Define the release behaviour: folding sustain into the base cutoff
   changes what happens after note-off (IR release would fall toward the
   folded cutoff, the Blofeld toward the true base). Needs a measurement
   of the BF release cutoff trajectory.
4. Then implement: `Filter1CutOff = hz_bridge(base_hz * 2^(shift/12))`
   with `shift = shift_semi(raw) * sustain_norm` (sign: negative env
   amounts close; the negative range anomaly on the IR is then moot).

This supersedes the old "bipolar vs norm" debate (0.6.5/0.6.7): the ear
verdict "0.6.5 opens too much" concerned the transient, while the actual
sustained position was never modelled at all.

Data: `recordings/filter_env_calib.jsonl`, A001 sweep in this file.
