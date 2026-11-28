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
