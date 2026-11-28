# Arpeggiator Conversion Design — Blofeld SNDD → Iridium .qpat (2026-11-28)

**Design note — DOCUMENT ONLY.** No implementation, no code changes, no hardware touched.
The measurement campaign (`docs/research/PARAM-SURVEY-2026-11-28.md`) was running while this
was written; everything below was derived from documentation, source code and .qpat files.
This file is deliberately left uncommitted for review.

Scope: how the Blofeld arpeggiator (SDATA 311–358 of the SNDD sound dump) should be converted
into Iridium arpeggiator parameters in `bloridium/qpat_map.py` (`blofeld_to_qpat_params()`,
called `overrides_for(sdata)` by the measurement tooling, `scripts/profile_todo_measure.py:96`).

---

## 0. Executive summary

1. **The Blofeld arpeggiator is stored PER SOUND, inside the SND dump the converter already
   parses.** SDATA indices 311–358 (30 documented bytes) belong to the 383-byte sound data
   (SysEx spec §3.1); `bloridium/blofeld_dump.py` already parses all of them into
   `parsed["params"]`. No Multi data or manual step is needed — the arp is fully portable
   *as data*.
2. **The Iridium arp is patch-scope, too** — the qpat template carries all arp keys
   (`ArpOn`, `PlayerMode`, `ArpAlgo`, …), so the conversion fits the existing
   template-override architecture. Tempo/clock (`TimeBpm`, `TimeSync`) are device-global
   parameters that are *serialized into* the .qpat; writing them from a sound dump is a
   global-state side effect and needs a policy decision (§6.8, Q3/Q4).
3. **Today nothing is converted**: `qpat_map.py` line 1113–1114 dumps every arp parameter
   into `unmapped` (`unmapped += [k for k in p if k.startswith("Arp")]`).
4. **Headline problem 1 — stale v8 template enums.** The production template
   (`docs/refs/qpat/template_waveform.qpat`, v8) carries arp values in the *old* enum layout,
   and the OS 4.1.0b2 loader interprets qpat values as the *current runtime* enum
   (`docs/refs/runtime_enums_2026-11-18.md`). Concretely: template `PlayerMode=0` was "Arp"
   in v8 but is **"Off"** at runtime; template `ArpStepLength=4` was "1/16" in v8 but 1/16 is
   **10** at runtime. Same trap class as the `RingmodOsc12` lesson: the arp section must
   write *every* arp key explicitly on every conversion, even for arp-off sounds.
5. **Headline problem 2 — no user patterns on the Iridium.** The Blofeld's 16-step
   programmable user pattern (step source/glide/accent + timing/length bitfields, 32 bytes)
   has **no equivalent in the Iridium arp**, which offers only 31 fixed ROM rhythm/accent
   patterns. Per-step data is unmappable in arp mode (best case: a measured best-fit ROM
   pattern bridge; the step *sequencer* would change the paradigm to fixed pitches).
6. **Headline problem 3 — three enum/curve unknowns block full fidelity:**
   the runtime `ArpStepLength` list (only 1/8=7, 1/16=10 verified), the Blofeld `Length`
   value table (0..43, undocumented; needed for the gate/duty-cycle bridge to `ArpGate`),
   and the `TimeBpm` scale (×456 vs ×380 — two competing hypotheses from file evidence).
   Each gets a concrete measurement task (§7).
7. What *does* map cleanly: on/off (`ArpOn`), direction (`ArpAlgo`), octave range
   (clamped 1–4), sort order (identity 0–5), velocity mode (identity 0–2), step rate
   (note-value identity via a bridge table), pattern reset/length (→ `ArpReset`), and
   Hold (→ `Latch`). All other keys degrade honestly into `unmapped.append(...)`.

---

## 1. Sources and verification method

| Source | Used for |
|---|---|
| `docs/manuals/blofeld_sysex_v1_04.txt` §3.1 (lines 592–641), §4.13–4.15 | authoritative SDATA indices, ranges, enums |
| `docs/manual-text/blofeld.txt` p. 76–86 (lines 2531–2861), p. 32 menu overview (987–1016) | arp behavior: modes, patterns, clock/tempo, gate, step editor |
| `bloridium/blofeld_dump.py` (lines 62–70, 198–214, 233–262) | what the parser actually delivers today |
| `bloridium/qpat_map.py` (lines 464–1116), `bloridium/qpat.py`, `bloridium/workflow.py` (131–147) | mapping style, plug point, template/version policy |
| `dumps/00000-.qpat` (v15, fresh device export, 3430 params) + `docs/refs/qpat_params_v15.md` | Iridium key names and runtime values — **every key named here was verified by loading this file** |
| `dumps/export-001/*.qpat` (v11–v15), `dumps/export-003/*` (v8), `dumps/export-005/*` (v9), `dumps/00202-SH Power.qpat` | enum evidence across OS versions (enum shifts!) |
| `docs/refs/qpat_params_v8.md` (lines 20–29, 389, 957, 1249) | v8-era observed values |
| `docs/refs/runtime_enums_2026-11-18.md` | runtime-equals-file-enum finding (OS 4.1.0b2) |
| `docs/manual-text/iridium_os3.txt` p. 174–179 (lines 5648–5801), p. 193 (6290), p. 202–203 (6558–6599) | Iridium arp parameters and semantics |
| `docs/manual-text/iridium_os4_som2.txt` p. 20, 24 (lines 494–501, 578–593) | Multi arp routing, Mono/Poly arp, Arp/Seq MIDI out |
| `CALIBRATE.md` | calibration classes and measurement method |
| `docs/MAPPING-MASTER.md` (lines 297–358: all arp rows ❌) | target documentation format |
| `docs/midi-maps/blofeld_cc_usage_A001-A128.csv` | prevalence in bank A (prioritization) |

The design follows the CALIBRATE.md rule: a mapping may ship only with (a) a measured
calibration, (b) a manual-documented identity, or (c) an explicit TODO naming the
measurement task.

---

## 2. Blofeld inventory — per-sound, inside the SND dump

### 2.1 Is the arp per sound? — YES

Evidence:

- SysEx spec §3.1 lists the arpeggiator inside **SDATA** (sound data, indices 311–358) of the
  383-byte SNDD message — the exact buffer `blofeld_dump.parse_sndd()` decodes
  (`bloridium/blofeld_dump.py` SDATA table covers 0..382 and includes the arp block).
- Blofeld manual p. 76: "…bietet der Blofeld einen umfangreich zu programmierenden
  Arpeggiator **für jedes einzelne Soundprogramm**" (per sound program).
- In Multi mode each part plays its own sound, so each part arps with its own sound's
  settings — no separate Multi arp storage is involved on the Blofeld side.

Consequence: **the arpeggiator is fully convertible from the data the converter already
has.** No Multi dump, no manual step.

### 2.2 Parameter table (SysEx spec §3.1; all indices verified in the doc)

| SDATA | Parameter | Raw range | Value meanings (spec/manual) | In parser today |
|---|---|---|---|---|
| 311 | Arpeggiator Mode | 0..3 | 0 off · 1 on · 2 One Shot · 3 Hold | raw int |
| 312 | Arpeggiator Pattern | 0..16 | 0 off · 1 User · 2..16 = ROM 1..15 | raw int |
| 313 | reserved | – | – | – |
| 314 | Arpeggiator Clock | 0..42 (§4.13) | 43 note values `1/96 … 64 bars` (`ARP_CLOCKS`) | label string |
| 315 | Arpeggiator Length | 0..43 | `1/96 … legato` — **value table not documented** (see Q1) | raw int |
| 316 | Arpeggiator Octave | 0..9 | 1..10 octaves | raw int |
| 317 | Arpeggiator Direction | 0..3 | 0 Up · 1 Down · 2 Alt Up · 3 Alt Down | raw int |
| 318 | Arpeggiator Sort Order | 0..5 (§4.14) | 0 as played · 1 reversed · 2 Key Lo>Hi · 3 Key Hi>Lo · 4 Vel Lo>Hi · 5 Vel Hi>Lo | label string |
| 319 | Arpeggiator Velocity | 0..6 (§4.15) | 0 Each Note · 1 First Note · 2 Last Note · 3 fix 32 · 4 fix 64 · 5 fix 100 · 6 fix 127 | label string |
| 320 | Arpeggiator Timing Factor | 0..127 | 0 = no shuffle effect; 1..127 strengthen the per-step Timing shift | raw int |
| 321 | reserved | – | – | – |
| 322 | Arpeggiator Ptn Reset | 0..1 | off/on — restart the note list with the pattern cycle | raw int |
| 323 | Arpeggiator Ptn Length | 0..15 | 1..16 pattern steps (effective even with Pattern=off) | raw int |
| 324, 325 | reserved | – | – | – |
| 326 | Arpeggiator Tempo | 0..127 | 40..300 BPM; **curve unverified** (Q-tempo). Ineffective when the Blofeld receives MIDI clock (global setting) | raw int |
| 327–342 | Arp Pattern Step/Glide/Accent 1..16 | 0..127, bitfield `0sssgaaa` | `sss=(v>>4)&7`: 0 normal · 1 pause · 2 previous · 3 first · 4 last · 5 first+last · 6 chord · 7 random; `g=(v>>3)&1` glide; `aaa=v&7`: 0 silent · >0 accent −96..+96 (**encoding a hypothesis**, Q6) | raw byte, undecoded |
| 343–358 | Arp Pattern Timing/Length 1..16 | 0..127, bitfield `0lll0ttt` | `lll=(v>>4)&7`: 0 legato · >0 −3..+3; `ttt=v&7`: 0 random · >0 −3..+3 (**layouts hypotheses**, Q6) | raw byte, undecoded |

Not in the sound dump (verified absent from spec §3.1 and the parser):

- **Overlap** (on/off, arp page 4/6 per the manual, p. 81): a UI sound parameter per the
  manual text, but **no SDATA index is documented for it**. Candidates are the reserved
  indices 313/321/324/325 (Q9). Until a byte-level survey identifies it, Overlap cannot be
  converted.
- **Clock source / MIDI-clock receive** — a Blofeld *Global* menu setting (manual p. 77:
  with incoming MIDI clock appropriately configured, the Tempo parameter is ineffective).
  Global settings are outside the SNDD dump by design.
- Multi-scope arp settings — none exist on the Blofeld (the arp travels with the sound).

### 2.3 Parser status today — documented requirements (NO code change made)

`blofeld_dump.py` already parses all 30 documented arp bytes into `parsed["params"]`
(names as in §2.2; the step bytes appear as `Arp Pattern Step/Glide/Accent 1..16` and
`Arp Pattern Timing/Length 1..16` raw ints). Gaps the implementation will need (design
requirements for a later change):

- **R1** — `Arpeggiator Length` (315) has **no value table**; the raw 0..43 carries no
  meaning in `params`. A `ARP_LENGTHS` table (43 note values + `Legato`, hypothesis Q1)
  is required before the gate mapping can ship.
- **R2** — `Arpeggiator Mode`, `Arpeggiator Direction`, `Arpeggiator Ptn Reset` are raw
  ints without enum labels (harmless for mapping, but labels would make `unmapped`
  diagnostics readable).
- **R3** — the step bitfields (327–342, 343–358) are **not decoded**; the mapping needs
  `sss/g/aaa` and `lll/ttt` decoders (layouts per §2.2, verified in Q6).
- **R4** — `Arpeggiator Tempo` (326) is not converted raw→BPM; the 40..300 scale curve is
  unverified (Q-tempo).
- **R5** — convenience: nothing today exposes "arp enabled" (Mode != 0) as a single flag;
  the mapping section derives it from Mode directly.

Current converter behavior: `qpat_map.py` lines 1113–1114 put *every* arp param into
`unmapped` and write no overrides — Iridium keys keep their (stale, §3.4) template values.

### 2.4 Prevalence (bank A, `blofeld_cc_usage_A001-A128.csv`)

Arpeggiator Mode is non-default in 7/128 sounds (5.5%); Tempo in 38/128 (29.7%);
Octave 27/128; Clock/Length 50/128 each; Timing Factor 15/128. The arp is a minority
feature — but a visible one (category "Arp" exists in the Blofeld category list, spec §4.16
index 1).

---

## 3. Iridium inventory — template-verified keys

All keys below were verified to exist in `dumps/00000-.qpat` (v15 fresh device export,
3430 params) by loading it with `bloridium.qpat.load()`; names cross-checked against
`docs/refs/qpat_params_v15.md`. **No name in this document is invented.**

### 3.1 Patch-scope arp parameters (Autoplay → Arp page; manual p. 174–178)

| qpat key | Type / range (runtime evidence) | Meaning (manual) |
|---|---|---|
| `ArpOn` | enum: 0 `Off` · 1 `Active` (v14/v15 displays; v8/v9 showed `Running`) | arp/seq enabled for this patch (run state) |
| `PlayerMode` | **runtime v14/v15: 0 `Off` · 1 `Arp` · 2 `Sequencer`** (manual p. 193: also Param Seq, Pad Trigger → 3, 4 presumed, unverified) | which autoplay player the patch uses |
| `Latch` | enum: 0 `Off` · 1 `On` | latch: "all played notes are held until their key is pushed again" (p. 174) |
| `ArpAlgo` | enum 0..6: 0 `Up` · 1 Down (inferred) · 2 `Up ^ Down` · 3 `Up - Down` · 4 `Down v Up` · 5 Down-Up (inferred) · 6 `Random` (0/2/3/4/6 verified in v8/v14/v15 files) | playback direction, interacts with Octaves/SortOrder (p. 175–177) |
| `ArpOct` | enum 0..3: 0 `1 oct` · 1 `2 oct` · 2 `3 oct` · 3 `4 oct` (upper bound Q8) | octave range of the note list |
| `ArpSortOrder` | enum 0..6: 0 `As Played` · 1 Reversed (manual) · 2 `Key Lo>Hi` · 3 `Key Hi>Lo` · 4 Vel Lo>Hi (manual) · 5 Vel Hi>Lo (manual) · 6 `Chord` | how the held chord is sorted into the note list (p. 177) |
| `ArpVeloMode` | enum: 0 `Each Note` verified; 1 First Note, 2 Last Note per manual (p. 177–178; runtime values Q7) | velocity interpretation |
| `ArpStepLength` | **enum (runtime v14/v15): 7 `1/8` · 10 `1/16` verified; full list Q2.** v8/v9/v11/v13 files: 2 `1/4` · 3 `1/8` · 4 `1/16` · 5 `1/32` — STALE layout | step rate, "fractions of beats" (p. 175) |
| `ArpPattern` | enum 0..30, display = value+1 → patterns `1`..`31`; "31 internal rhythm and accent patterns" (p. 175) | fixed ROM rhythm/accent pattern |
| `ArpReset` | enum: 0 `Off` · n→display n+1 for n=1..15 → limits `2`..`16` (observed 2→`3`, 4→`5`, 7→`8`, 11→`12`, 15→`16`) | "limit for the played notes … start an arpeggio at the beginning of a measure" (p. 175) |
| `ArpGate` | continuous 0..1 (observed 0.17..1.0); UI name **RelGate** (p. 175) | relative note length; "the lower the value, the shorter the played notes" |
| `ArpSwing` | continuous 0..1; **0.5 = no shuffle** (p. 175; 0.0 observed once in factory patches) | global swing of the arp steps |

### 3.2 Device-global parameters serialized into the .qpat

| qpat key | Observed | Meaning (manual) |
|---|---|---|
| `TimeBpm` | 0..1; init/default export 0.263158 (= 5/19). Observed: 0.165789, 0.210526, 0.236842, 0.263158, 0.276316, 0.289474, 0.302632, 0.328947, 0.368421, 0.381579, 0.489474, 0.563235 | **global** tempo (Global page `Bpm`, "valid for all functions that are affected by tempo", default 120.0, p. 203). Scale unresolved: ×456 (5/19 → 120.0 default) vs ×380 (all observed values land on integer BPMs: 63, 80, 90, 100, …, 186) — see Q3 |
| `TimeSync` | 0 `Internal` (v8 template) · 1 `MIDI Clock` (v15 device export) · CV Clock presumed 2 | **global** clock source (Global MIDI page `Sync`: Internal / MIDI Clock / CV Clock, p. 202) |
| `RhythmSyncDownbeat` | 1 `On` in both templates | "Snap to Beat" external downbeat sync (p. 202) |

These live in the patch file but act on device-global state. Whether a patch load
overwrites the device's global tempo/sync is unknown (Q4) — this matters for the campaign
rig (the fresh export says the device runs `TimeSync=1 'MIDI Clock'`, while the production
v8 template carries `TimeSync=0 'Internal'`, so every converted patch today writes
`Internal` into the file).

### 3.3 Multi/OS4-scope arp parameters (leave at template defaults)

- `MultiArpMode` — 0 `Individual Layer` (only observed value). OS4 manual p. 20: "Arp/Seq
  Mode (only for Multi Mode): Individual Layer — each active layer uses its own Arp/Seq
  settings; Global by Layer 1…4". Multi-scope, no Blofeld SND counterpart.
- `PolyArpMode` (0 `Mono`), `PolyArpLines` (1 `2 Voices`), `PolyArpFollow` (1 `Follow 1`),
  `PolyArpSkip` (1 `Skip 1`), `PolyArpTranspose` (12) — OS4 Mono/Poly arp options (manual
  p. 24). The Blofeld arp is single-note-per-step; `Mono` (template default) is the
  faithful choice.
- `ArpSeqToMidiOut` — 1 `On` (template). OS4 Global MIDI out tab Arp/Seq switch (p. 24);
  on the Blofeld this is the global Ctrl Send setting — not sound data.
- `ChordLatch`, `IRPadLatch*` — different features (chord/pad latch), not the arp latch.

### 3.4 CRITICAL — stale v8 template values (enum shifts)

`workflow.convert_parsed()` uses `docs/refs/qpat/template_waveform.qpat` (**v8**, 1245
params) and writes **v14** files; the OS 4.1.0b2 loader interprets enum values with the
**current runtime** layout (runtime == file value, `docs/refs/runtime_enums_2026-11-18.md`).
The template's arp values are therefore read under the *new* enum:

| Key | Template value (v8 meaning) | Runtime meaning of that value | Consequence |
|---|---|---|---|
| `PlayerMode` | 0 (`Arp` in v8) | **`Off`** (runtime 1 = `Arp`) | every converted patch has the player OFF |
| `ArpStepLength` | 4 (`1/16` in v8) | **not 1/16** (runtime 1/16 = 10; the exact meaning of 4 is open, Q2) | arp would run at the wrong rate if enabled |
| `ArpOn` | 0 `Off` | 0 `Off` | harmless today (nothing enables the arp) |
| `TimeSync` | 0 `Internal` | 0 `Internal` | every converted patch writes Internal clock into the file (device export says the rig runs MIDI Clock) |

Design consequence (precondition **P4**): the arp section must write **all** arp keys
explicitly on **every** conversion — including arp-off sounds — mirroring the v8 matrix-slot
neutralization (P0-1) in `apply_to_template()` (qpat_map.py lines 1124–1130). Relying on
template defaults is a bug of the `RingmodOsc12` class.

---

## 4. Mapping table (structured to feed MAPPING-MASTER rows)

Legend as in `docs/MAPPING-MASTER.md`: ✅ direct · 🟡 approximation · ⚠️ mapped with known
deviation · ❌ unmapped. Calibration classes per `CALIBRATE.md`: **measured** (source) ·
**manual identity** (both sides linear/same unit per manuals) · **TODO** (named task, §7).

| SDATA | Blofeld parameter | Iridium target(s) | Mapping function | Status | Calibration class | Notes |
|---|---|---|---|---|---|---|
| 311 | Arpeggiator Mode | `ArpOn` + `PlayerMode` + `Latch` | off→(0, 1, 0); on→(1, 1, 0); One Shot→(1, 1, 0)+note; Hold→(1, 1, 1) | 🟡 | TODO **M2/M9** | `PlayerMode=1 'Arp'` written always (P4; template 0 reads `Off`). One Shot single-pass not representable → continuous-while-held + `unmapped` note. Hold→Latch semantic check M9 |
| 312 | Arpeggiator Pattern | `ArpPattern` | 0 (off) → 0 (`'1'` plain run); 1 (User) → best-fit ROM pattern (Phase 2) else 0 + note; 2..16 (ROM 1..15) → bridge table (Phase 2) else 0 + note | 🟡/❌ | TODO **M6** | pattern sets differ (15 ROM vs 31 ROM + no user patterns); Phase 1 maps only `off`→`'1'` |
| 314 | Arpeggiator Clock | `ArpStepLength` | note-value identity via `ARP_STEP_LENGTH` bridge (Blofeld clock label → beats → runtime index); values with verified indices map exactly (1/8→7, 1/16→10), others: nearest verified anchor + note until M1/M3 fill the table | 🟡 | manual identity for verified entries; TODO **M1/M3** for the full table | out-of-range clocks (1/96, multi-bar) clamp to nearest + `unmapped` note |
| 315 | Arpeggiator Length | `ArpGate` | duty-cycle bridge: `gate = Length_beats / Clock_beats`, Legato → 1.0, clamp 0..1 | ❌ in Phase 1, 🟡 after | TODO **M4** (+Q1 table) | `ArpGate` is a *relative* gate; Blofeld Length is an *absolute* note length — the physical quantity (duty cycle) is the honest bridge. Phase 1 leaves template `ArpGate` + note |
| 316 | Arpeggiator Octave | `ArpOct` | identity, clamp `min(raw, 3)` | ⚠️ | manual identity (1..4); upper bound TODO **M1/Q8** | raw 4..9 (5..10 octaves) clamp to 4 oct + `unmapped` note |
| 317 | Arpeggiator Direction | `ArpAlgo` | enum bridge: Up→0; Down→1; Alt Up→2 (`Up^Down`); Alt Down→4 (`DownvUp`) | 🟡 | TODO **M5** (boundary-note repeat may switch Alt Up/Down to 3/5) | both manuals describe forward-then-reverse without an explicit repeat; Iridium distinguishes `^` (no repeat) vs `-` (repeat) — unresolved from text |
| 318 | Arpeggiator Sort Order | `ArpSortOrder` | identity 0..5 | ✅ | manual identity (enum names match 1:1, spec §4.14 vs p. 177) | Iridium extra value 6 `Chord` has no Blofeld counterpart (not needed) |
| 319 | Arpeggiator Velocity | `ArpVeloMode` | identity 0..2; 3..6 unmappable | ⚠️ | TODO **M1/Q7** (runtime values 1/2 unverified); fix velocities ❌ | `fix 32/64/100/127` → `unmapped` note (Iridium arp has no fixed-velocity mode per manual) |
| 320 | Arpeggiator Timing Factor | `ArpSwing` | write neutral 0.5; no mapping | ❌ | TODO **M-swing** (optional) | Blofeld scales *per-step* timing (which the Iridium arp lacks); `unmapped` note when raw ≠ 0 |
| 322 + 323 | Arpeggiator Ptn Reset + Ptn Length | `ArpReset` | off→0; on→`ArpReset = PtnLength_raw` (raw 1..15 = Ptn Length 2..16 → limits `2`..`16`; ArpReset value = displayed limit − 1); Ptn Length 1 (raw 0) → 0 (`Off`) + note (Iridium limit minimum is 2) | 🟡 | TODO **M6b** (notes-vs-steps semantics) | Iridium `ArpReset` limits played *notes*; Blofeld Ptn Reset resyncs the note list to the *pattern cycle* — equivalent for 1:1 patterns, drifts for patterns with pauses/silent steps |
| 326 | Arpeggiator Tempo | `TimeBpm` | **not written in Phase 1** (leave template value) | ❌ Phase 1 | TODO **M7 + M8** then opt-in 🟡 | `TimeBpm` is device-global; scale unresolved (Q3); side-effect-on-load unknown (Q4). With external MIDI clock (rig state) both devices ignore their tempo parameter anyway |
| 327–342 | Arp Pattern Step/Glide/Accent 1..16 | – | unmappable in Iridium arp mode | ❌ | – (structural) | one grouped `unmapped` note per sound (not 32 lines); Phase 2 best-fit ROM pattern (M6); Phase 3 alternative: step-sequencer transcription (changes paradigm to fixed pitches — out of scope) |
| 343–358 | Arp Pattern Timing/Length 1..16 | – | unmappable in Iridium arp mode | ❌ | – (structural) | as above; swing/gate accents live inside the Iridium ROM patterns, not per-step |
| – | Overlap | – | not in the SNDD spec → cannot convert | ❌ | Q9 | reserved-index survey needed (313/321/324/325) |
| – | (global) clock source | `TimeSync` | not sound data on the Blofeld | ❌ | Q4 | see §3.2/§6.8 — template currently writes `Internal` |
| – | – | `MultiArpMode`, `PolyArp*`, `ArpSeqToMidiOut` | no Blofeld SND counterpart → leave template defaults | ✅ (by decision) | – | `PolyArpMode=0 'Mono'` is the faithful Blofeld behavior |

---

## 5. Algorithm sketch

### 5.1 Plug point

Replace `qpat_map.py` lines 1113–1114

```python
# --- arp ---
unmapped += [k for k in p if k.startswith("Arp")]
```

with a call to a new helper (same file, next to the other arp-adjacent tables):

```python
def arp_overrides(p: dict, sdata: bytes) -> tuple[dict[str, tuple[float, str]], list[str]]:
    """Blofeld arp params (SDATA 311-358) -> (overrides, unmapped_notes).

    P4: writes EVERY patch-scope arp key on every conversion (arp on or off)
    so the stale v8 template enum values (PlayerMode=0='Off' at runtime,
    ArpStepLength=4 != 1/16) never leak - mirrors the P0-1 matrix fix.
    """
```

`blofeld_to_qpat_params()` then does `ov2, un2 = arp_overrides(p, sdata); ov.update(ov2);
unmapped += un2` before returning. `apply_to_template()` needs no change (keys exist in the
template; overrides update them like every other key).

### 5.2 Order of operations (inside `arp_overrides`)

1. **Decode inputs** (works on today's parser output; R1/R3 remove the TODO markers):
   `mode = sdata[311]`, `pattern = sdata[312]`, `clock_raw = sdata[314]`,
   `length_raw = sdata[315]`, `octave_raw = sdata[316]`, `direction_raw = sdata[317]`,
   `sort = p["Arpeggiator Sort Order"]`, `velo = p["Arpeggiator Velocity"]`,
   `timing_factor = sdata[320]`, `ptn_reset = sdata[322]`, `ptn_length = sdata[323]`.
2. **Enable block** (Mode 311 → `ArpOn`/`PlayerMode`/`Latch`, table in §4). Always write
   `PlayerMode=1.0 'Arp'` and `ArpOn` per Mode; `Latch` only for Hold.
3. **Scalars**: `ArpAlgo` (direction bridge), `ArpOct` (clamped identity), `ArpSortOrder`
   (identity), `ArpVeloMode` (identity 0..2; note for 3..6).
4. **Rate**: `ArpStepLength` from Clock via the bridge table; exact for verified indices,
   nearest-verified + note otherwise (until M1/M3).
5. **Gate**: if the Length table (Q1) and gate curve (M4) are available, compute the duty
   cycle and write `ArpGate`; Phase 1 writes nothing (template value stays) and appends one
   note: `f"Arpeggiator Length raw {length_raw} (gate curve uncalibrated, M4)"`.
6. **Pattern/reset**: `ArpPattern` (Phase 1: off→`'1'`, everything else → `'1'` + note),
   `ArpReset` from Ptn Reset/Length.
7. **Neutral fill**: `ArpSwing = 0.5 'straight'` always (Timing Factor unmappable; note
   when raw ≠ 0).
8. **Degradation rules**:
   - every unmappable *value* (not parameter) appends one specific line, e.g.
     `unmapped.append("Arpeggiator Velocity 'fix 64' (no Iridium fixed-velocity arp mode)")`;
   - the 32 pattern step bytes produce at most **one grouped** line, and only when they
     are non-default or the arp is on:
     `unmapped.append("Arp user/ROM pattern steps (16x Step/Glide/Accent + 16x Timing/Length) - no user patterns in Iridium arp mode")`;
   - arp-off sounds get **no** pattern-step note if all step bytes are default — the
     unmapped log stays signal-rich (A043 currently has 60 entries; the arp must not add
     30+ noise lines per sound).

### 5.3 Preconditions (documented, not enforced by the converter)

- **P1 — single layer**: the converted patch occupies one layer/part (campaign: Part 1,
  ch 6). Patch-scope arp params govern that layer when `MultiArpMode=0 'Individual Layer'`
  (template default). Multi routing is device state, not sound data.
- **P2 — player must run**: `ArpOn=1` is written per Blofeld Mode; whether the arp
  auto-runs on patch load (without pressing Arp|Seq/Play) is M2. If it does not, the
  design still matches the Blofeld *data*; starting the player is a performance action.
- **P3 — tempo source**: with `TimeSync=MIDI Clock` (rig state) the arp follows external
  clock and `TimeBpm` is moot — mirroring the Blofeld, whose Tempo is ineffective when it
  receives MIDI clock (manual p. 77). The converter does not touch `TimeSync` in Phase 1
  (but see the stale-value caveat §3.4 and Q4).
- **P4 — explicit writes**: all patch-scope arp keys are written on every conversion
  (§3.4).
- **P5 — runtime enums**: the converter writes v14 files whose enum values are read 1:1
  as OS 4.1.0b2 runtime values (`docs/refs/runtime_enums_2026-11-18.md`); all values in §4
  are runtime values from v14/v15 device exports, never v8/v9 displays.

### 5.4 Phase plan

- **Phase 1 (implementable now)**: enable block, `ArpAlgo`, `ArpOct`, `ArpSortOrder`,
  `ArpVeloMode` (0..2), `ArpStepLength` for verified indices, `ArpPattern` off→`'1'`,
  `ArpReset`, `ArpSwing=0.5`, full explicit-write set, honest `unmapped` notes. No gate,
  no tempo, no pattern bridge.
- **Phase 2 (after §7 measurements)**: full `ArpStepLength` table (M1/M3), `ArpGate` duty
  curve (M4 + Q1), direction variants (M5), ROM-pattern bridge (M6), `ArpReset` semantics
  (M6b), `Latch`/One Shot behavior (M9), optional `TimeBpm` opt-in (M7/M8 + user decision).
- **Phase 3 (explicitly out of scope)**: transcription of Blofeld user patterns into the
  Iridium step sequencer (`SeqStep1..64` grid: Gate/Pitch/Velo/Type + 8 Params, `SeqLength`,
  `SeqDirection` — 775 Seq*/Player keys in the template). This changes the paradigm from
  "arp over held chords" to "fixed-pitch sequence" and is only a fallback for users who
  need the exact 16-step rhythm.

---

## 6. Semantic gap analysis — what does NOT port

| # | Gap | Why | Decision |
|---|---|---|---|
| 6.1 | **User patterns (16 steps × step source/glide/accent/timing/length)** | Iridium arp has only 31 fixed ROM rhythm/accent patterns; per-step data exists solely in Sequencer mode (fixed pitches) | document-and-skip (grouped `unmapped` note); Phase 2 best-fit ROM approximation; Phase 3 sequencer fallback |
| 6.2 | **ROM pattern sets differ** (Blofeld 15 vs Iridium 31) | no doc-to-doc name/rhythm correspondence; the Blofeld manual's pattern table is OCR-garbled | needs measurement (M6) → bridge table; until then ROM patterns map to `'1'` + note |
| 6.3 | **Gate semantics** — Blofeld Length is an *absolute* note value (1/96…48 bars…Legato) + per-step −3..+3; Iridium `ArpGate` is one *relative* 0..1 gate | different physical quantities | approximate via duty cycle `Length/Clock` (M4); per-step length offsets unmappable; **Overlap** (note-off after next note-on) has no `ArpGate` equivalent (values observed ≤ 1.0) and isn't even in the dump (Q9) |
| 6.4 | **One Shot mode** | Iridium `PlayerMode` has no single-pass arp | approximate as "on" (continuous while held) + `unmapped` note; user input welcome |
| 6.5 | **Direction variants** — Blofeld Alt Up/Alt Down vs Iridium `Up^Down`/`Up-Down`/`DownvUp`/`Down-Up` | the Iridium pair differs in whether the boundary note repeats; the Blofeld manual is ambiguous | approximate (§4 mapping), disambiguate by measurement (M5) |
| 6.6 | **Fixed velocities** (fix 32/64/100/127) | Iridium `ArpVeloMode` has Each/First/Last only (manual p. 177–178) | document-and-skip (`unmapped` note) |
| 6.7 | **Octave range 5..10** | Iridium observed max `4 oct` | clamp + `unmapped` note; verify upper bound (Q8) |
| 6.8 | **Tempo & clock are global on the Iridium** — Blofeld Tempo (40..300, raw curve unverified) is per-sound but only active on internal clock; Iridium `TimeBpm`/`TimeSync` are device-global serialized into the patch | writing globals from a sound dump is a side effect; scale and load behavior unmeasured | Phase 1: do not write `TimeBpm`; `TimeSync` policy needs **user input** + M8 (today's template writes `Internal` — flagged to the campaign) |
| 6.9 | **Swing** — Blofeld Timing Factor is a depth for per-step timing; Iridium `ArpSwing` is a global shuffle | per-step timing doesn't exist in Iridium arp mode | neutral 0.5 + note; optional approximation after M6 (if ROM patterns are bridged, the Iridium pattern carries its own feel) |
| 6.10 | **Multi scope** — 4 layers share or individualize arp via `MultiArpMode`; Blofeld Multi = 16 parts × their own arps | out of scope: the converter converts single SNDD sounds | leave template default `Individual Layer`; documented for the campaign (Part 1 only) |
| 6.11 | **Pattern Reset counting** — Iridium `ArpReset` limits *notes*, Blofeld Ptn Reset resyncs to the *pattern cycle* | patterns with pauses/silent steps advance the list differently | approximation + M6b; edge Ptn Length 1 unmappable |

---

## 7. Measurement plan (LATER sessions — design only; per CALIBRATE.md §1)

All measurements follow the campaign method: INIT isolation (Blofeld init sound
`dumps/banks/A/A066.bin`; Iridium QUIR `init-patch`), readback-verified sets (never trust a
silent set), one capture per condition on both devices, **physical quantities only**.
Arp-specific estimators: inter-onset intervals (IOI) and note durations from the audio
envelope (onset detector + RMS gate), and — where MIDI routing is acceptable in the rig —
exact note sequences by capturing the devices' arp MIDI output (Blofeld Ctrl Send global
setting; Iridium `ArpSeqToMidiOut=1`), which needs no audio at all.

Priority order: **M1 → M2 → M8** (pure state readback, cheap, unblock Phase 1
verification), then **M3/M4** (calibration curves), **M5/M6/M6b** (bridges), **M7/M9**
(optional). No measurement touches the other device's state beyond its own INIT buffers
(one arp parameter block at a time).

| ID | Task | Method sketch (CALIBRATE.md §1 style) | Feeds |
|---|---|---|---|
| **M1** | Iridium arp runtime enums: full `ArpStepLength` list, `ArpVeloMode` 1/2, `ArpAlgo` 1/5, `ArpOct` upper bound, `PlayerMode` 3/4, `ArpReset` 1, `Latch`, `ArpOn` displays | QUIR `init-patch`; set each value via set-param; **readback + display read**; no audio. Alternative: write values into a qpat, load, read back | §4 rows 314/316/317/319/311; fills `ARP_STEP_LENGTH` |
| **M2** | `ArpOn` load semantics | load a Phase-1 converted patch with `ArpOn=1 'Active'`, hold a chord: does the arp run without pressing Arp\|Seq/Play? Repeat after device reboot | §5.3 P2 |
| **M3** | Step-rate identity grid | both devices at fixed tempo, init arp, 3-note chord held: sweep Blofeld Clock (1/16, 1/8, 1/8T, 1/16., …) and Iridium `ArpStepLength` (all indices); measure IOI in seconds → map each runtime index to its note value; verify the note-value identity of the bridge | `ArpStepLength` table (with M1) |
| **M4** | Gate/duty-cycle calibration | Blofeld: sweep Length × Clock (incl. Legato), measure note durations (gate) from the envelope; Iridium: sweep `ArpGate` at fixed `ArpStepLength`, same estimator; fit anchors `gate_beats = f(ArpGate)`; verify Legato→1.0 and the ≥1.0/overlap boundary | `ArpGate` curve |
| **M5** | Direction/algorithm variants | 3-note chord, 2–3 octaves: record note sequences for Blofeld Up/Down/Alt Up/Alt Down and Iridium `ArpAlgo` 0..6 (MIDI capture or per-note FFT); decide whether Blofeld Alt repeats the boundary note → choose 2/4 vs 3/5 | `ArpAlgo` bridge |
| **M6** | ROM pattern bridge | record all 15 Blofeld ROM patterns and all 31 Iridium patterns as event grids (onset times, gate, velocity); distance metric over the grids (e.g. onset-slot F1 + gate MSE); build `BLOFELD_ARP_PATTERN_TO_IRIDIUM` (15 entries, argmin distance, with a quality threshold below which the mapping falls back to `'1'` + note) | `ArpPattern` bridge |
| **M6b** | `ArpReset` semantics | Iridium: pattern with pauses + `ArpReset=N`: does the note list restart after N *notes* or N *steps*? Compare against Blofeld Ptn Reset on/off × Ptn Length with the same pattern | `ArpReset` row |
| **M7** | `TimeBpm` scale + Blofeld Tempo curve | Iridium: set Global-page Bpm to round values (60/100/120/150/…), export qpat, read `TimeBpm` → decide ×456 vs ×380 (and any offset). Blofeld: set Tempo raw via SNDP to a sweep, read the panel BPM display → raw→BPM curve | optional `TimeBpm` opt-in |
| **M8** | Global-state side effects of patch load | set device global tempo/sync to known values; load a qpat carrying different `TimeBpm`/`TimeSync`; read back Global page → does a patch load overwrite global tempo/clock (and `MultiArpMode`)? | §3.2 policy, Q4; campaign state hygiene |
| **M9** | Hold/One Shot behavior | sequence + ear comparison: Blofeld Hold vs Iridium `Latch=1` (re-trigger, note-off behavior); document One Shot fallback verdict | Mode row |
| **M-length** | Blofeld Length value table (Q1) | on the Blofeld: set Length across the panel range, dump SNDR, correlate raw↔display; establishes the 0..43 table (and whether 43 = Legato follows the 43 clock values) | `ArpGate` precondition |
| **M-steps** | Step bitfield encodings (Q6) | on the Blofeld: set per-step Step/Accent/Glide/Timing/Length values via panel, dump SNDR, decode bit patterns → confirm `sss/g/aaa` and `lll/ttt` layouts | Phase 2/3 pattern work |

---

## 8. Open questions

| # | Question | Follow-up |
|---|---|---|
| **Q1** | Exact Blofeld `Arpeggiator Length` (SDATA 315) value table: spec says 0..43 = "1/96..legato" (44 values); the manual display reads "1/96…48 bars / Legato". Hypothesis: the 43 `ARP_CLOCKS` note values + `Legato` at index 43 (count fits exactly). | **M-length** (panel survey + SNDR readback) |
| **Q2** | Full runtime `ArpStepLength` enum; only 1/8=7 and 1/16=10 are verified; v8 layout (2=`1/4`, 3=`1/8`, 4=`1/16`, 5=`1/32`) is stale. What are indices 0..6 and 11+? | **M1 + M3** |
| **Q3** | `TimeBpm` scale: ×456 (init 5/19 ↔ documented default 120.0) vs ×380 (every observed factory value lands on an integer BPM: 63…214). One anchor pair resolves it. | **M7** |
| **Q4** | Does loading a .qpat overwrite device-global `TimeBpm`/`TimeSync` (and `MultiArpMode`)? The production template writes `TimeSync=0 'Internal'` into every converted patch while the rig export shows `1 'MIDI Clock'`. | **M8** + user decision on the template policy (hardware-agnostic default wanted) |
| **Q5** | Do Blofeld Alt Up/Alt Down repeat the boundary note (→ Iridium `Up-Down`/`Down-Up`, values 3/5) or not (→ `Up^Down`/`DownvUp`, values 2/4)? | **M5** |
| **Q6** | Step bitfield encodings: `aaa` accent layout (hypothesis 0=silent, 1=−96 … 7=+96 in 32-step increments, matching the manual's ±32/±64/±96/+0/silent set) and `lll`/`ttt` layouts (1=−3 … 7=+3). | **M-steps** |
| **Q7** | Runtime values of `ArpVeloMode` First/Last (1/2 assumed per manual order); any entries beyond 2? | **M1** |
| **Q8** | `ArpOct` upper bound (observed 3 = `4 oct`); can the Iridium exceed 4 octaves? | **M1** |
| **Q9** | Is `Overlap` stored in the SNDD dump at all (reserved 313/321/324/325)? | reserved-byte survey (SNDP write + SNDR readback, later session) |
| **Q10** | Does `ArpOn=1` auto-run the arp on patch load (without the Play/Arp\|Seq button)? Do `Latch` semantics match Blofeld Hold (re-press, All-Notes-Off)? | **M2 + M9** |
| **Q11** | `ArpReset` counts notes or steps? | **M6b** |
| **Q12** | `PlayerMode` values 3/4 (Param Seq, Pad Trigger per manual p. 193) — irrelevant for the mapping but needed for a complete runtime enum table. | **M1** |
| **Q13** | `MultiArpMode` values beyond 0 (`Global by Layer 1..4` per OS4 manual p. 20) and whether a patch load can change Multi routing. | **M1 + M8** (low priority) |

---

## 9. Verification log (what was checked against what)

- **Iridium key names**: all keys in §3 (`ArpOn`, `PlayerMode`, `Latch`, `ArpAlgo`, `ArpOct`,
  `ArpSortOrder`, `ArpVeloMode`, `ArpStepLength`, `ArpPattern`, `ArpReset`, `ArpGate`,
  `ArpSwing`, `MultiArpMode`, `PolyArpMode`, `PolyArpLines`, `PolyArpFollow`, `PolyArpSkip`,
  `PolyArpTranspose`, `ArpSeqToMidiOut`, `TimeBpm`, `TimeSync`, `RhythmSyncDownbeat`,
  `ChordLatch`, `SeqStep*`/`SeqLength`/`SeqDirection`/`SeqResetMode`/`SeqScale*`) verified
  present in `dumps/00000-.qpat` via `from bloridium import qpat; qpat.load(path)["params"]`
  (3430 params); values cross-checked against `docs/refs/qpat_params_v15.md` and, for
  enum evidence, a scan of every .qpat under `dumps/` (export-001 v11–v15, export-003 v8,
  export-005 v9, 00202-SH Power v15, 00000- v15) plus `docs/refs/qpat_params_v8.md`.
- **Blofeld indices/ranges/enums**: verified against `docs/manuals/blofeld_sysex_v1_04.txt`
  lines 592–641 (§3.1 SDATA 309–358), §4.13 clock table (43 entries ↔ `ARP_CLOCKS`),
  §4.14 sort order (lines 1225–1232), §4.15 velocity (1236–1248); parser state verified in
  `bloridium/blofeld_dump.py` (tables lines 62–70, SDATA arp block 198–214).
- **Converter state**: pass-through at `bloridium/qpat_map.py` lines 1113–1114; template &
  version policy at `bloridium/workflow.py` lines 131–147 (v8 template → v14 files);
  stale-value analysis per `docs/refs/runtime_enums_2026-11-18.md` (runtime == file enum).
- **Constraints honored**: no MIDI/SysEx sent, no MIDI ports opened, no hardware touched,
  no files outside this document modified, nothing committed. `recordings/`, `bloridium/`,
  `scripts/`, `tests/` untouched.
