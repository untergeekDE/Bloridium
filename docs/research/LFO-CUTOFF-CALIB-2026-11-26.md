# A9 — LFO->F1 Cutoff depth: Blofeld vs Iridium (2026-11-26)

Init A066, Osc1 Saw, F1 LP24 @ 440 Hz (raw 64), resonance 0,
keytrack/env neutral, FX off, LFO1 Sine raw 40 (BF ~2.6 Hz,
IR ~1.1 Hz), note 60. depth = centroid p2p dB (5/95 percentiles),
lock = synchronous depth at the dominant rate.

## direct

| raw | BF lock dB | BF rate | BF p2p | IR lock dB | IR rate | IR p2p |
|---:|---:|---:|---:|---:|---:|---:|
| 64 | 0.03 | 2.38 | 0.56 | 0.49 | 0.98 | 2.56 |
| 74 | 0.06 | 2.38 | 0.53 | 0.38 | 0.98 | 2.50 |
| 80 | 0.02 | 2.38 | 0.26 | 0.04 | 0.98 | 0.49 |
| 88 | 0.07 | 2.38 | 0.57 | 0.28 | 0.98 | 2.56 |
| 96 | 0.43 | 2.38 | 0.76 | 0.29 | 0.98 | 2.51 |
| 103 | 1.48 | 2.38 | 1.74 | 0.32 | 0.98 | 2.50 |
| 112 | 11.50 | 2.38 | 13.95 | 0.22 | 0.98 | 1.15 |
| 120 | 38.59 | 2.38 | 21.99 | 0.06 | 0.98 | 2.65 |
| 127 | 42.27 | 2.38 | 26.45 | 0.54 | 0.98 | 1.15 |

## matrix

| raw | BF lock dB | BF rate | BF p2p | IR lock dB | IR rate | IR p2p |
|---:|---:|---:|---:|---:|---:|---:|
| 64 | 0.08 | 2.38 | 0.59 | 0.72 | 0.98 | 4.92 |
| 74 | 0.02 | 2.38 | 0.52 | 0.86 | 0.98 | 4.65 |
| 80 | 0.03 | 2.38 | 0.55 | 0.45 | 0.98 | 4.53 |
| 88 | 0.12 | 2.38 | 0.57 | 0.66 | 0.98 | 4.82 |
| 96 | 0.37 | 2.38 | 0.60 | 0.54 | 0.98 | 2.87 |
| 103 | 1.45 | 2.38 | 2.01 | 1.00 | 0.98 | 4.91 |
| 112 | 11.58 | 2.38 | 13.86 | 0.48 | 0.98 | 4.68 |
| 120 | 34.56 | 2.38 | 22.45 | 0.47 | 0.98 | 4.52 |
| 127 | 42.27 | 2.38 | 26.48 | 0.11 | 0.98 | 5.10 |


## Analysis

- **Lock-in at the reference-vibrato rate** (row 2, LFO1 -> Pitch raw 74)
  separates the LFO movement from slow drift; the p2p columns are dominated
  by ~0.4 Hz drift on the Iridium (first round without the reference row
  was unusable: flat "depth" 2.5-5 dB at every amount including neutral).
- **Both paths identical** (direct row 21 / matrix row 1) on both devices.
- **Blofeld**: cutoff mod is inert up to raw ~96 (lock 0.02-0.43 dB), mild at
  raw 103 (1.5 dB), strong from raw 112 (11.5 dB) to 127 (42 dB). The
  nonlinearity is the filter edge hitting the fundamental: while the
  negative half-cycle stays above f0 the brightness barely moves.
- **Iridium**: the LFO -> Filter1 Cutoff rows are INERT at every amount
  0.5-0.748 in the INIT context (lock 0.04-1.0 dB, no amount trend).
- **Conclusion for the shipped mapping**: for the musically relevant range
  (raw <= 103, which covers A001) both devices agree (inert) -> no dosing
  change. For deep amounts (raw >= 112, ~20/200 bank sounds, e.g. A090,
  E044, E059, E068) the Iridium undershoots badly (11-42 dB BF vs ~0.3 dB
  IR) -> A9b: IR-side amount sweep > 0.75 needed to build a correction
  curve. Postponed until the A11 static-cutoff work clarifies whether the
  IR cutoff modulation works at all outside the INIT context.
