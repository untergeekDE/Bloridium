# Parameter Survey (Blofeld ↔ Iridium) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One fresh hardware measurement pass over all 33 comparable Blofeld → Iridium parameters (plus 2 stretch rows), producing per-row two-axis curves, band-checked verdicts, a measurement journal and the master table in `CALIBRATE.md`.

**Architecture:** A single campaign runner `scripts/param_survey.py` (row registry + JSONL log with resume, patterned on `profile_todo_measure.run_group`) drives 4 hardware sessions through the existing harness (`scripts/_measure.py`, `scripts/_device_tool.py`, `profile_todo_measure.py` helpers). New estimators go into `scripts/_measure.py`. Raw results land in `recordings/param_survey/*.jsonl`, the per-session journal in `docs/research/PARAM-SURVEY-2026-11-28.md`, and the consolidated master table in `CALIBRATE.md`.

**Tech Stack:** Python 3.10, mido, numpy, pytest; Waldorf Blofeld (USB, ch 5, Single mode), Iridium Keyboard OS 4.1.0b2 (USB for QUIR shell + notes, Launchpad DIN for quiet-run notes), Scarlett 18i8 @ 48 kHz.

**Spec:** `docs/research/superpowers/specs/2026-11-28-param-survey-design.md` — the plan argues from the spec; executors read both.

## Global Constraints

- Rig: Blofeld USB port, channel 5 (0-based 4), Single mode; Iridium Part 1 only, channel 6 (0-based 5); audio Blofeld In 3/4 (0-based c2/c3), Iridium In 5/6 (0-based c4/c5), 48 kHz.
- CC123=0 + CC7=127 hygiene before every take; the only sanctioned exception is the L2 row, and only if the session-0 probe shows CC7 collides with `MainVolume`.
- Iridium: wait ≥ 1 s after `init-patch`; readback-verify **the parameter under test** before recording (dead-row lesson); FX state via `apply_fx` and confirmed.
- Blofeld: every program loaded via `M.load_sndd_actual` — the device-normalized SDATA is the truth.
- Two value axes per row: Blofeld raw sweep + Iridium device-scale sweep (identity rows: 3-point IR spot-check).
- **Reuse-first** (spec "Reuse-first rules"): rows classified `import`/`spot`/`extend`/`new`; the survey log is seeded with curated doc values carrying provenance tags (e.g. `doc:GLIDE-2026-11-21`), and the runner's resume logic measures only uncovered conditions. Spot rows **F2, F3, T5, M1** are always measured fresh at 3 points and never seeded. Tainted rows **T1, T2, T7, F7** are always measured fresh (mapping changed after their measurement: 0.6.3 curve switch, pre-0.6.6 dead LFO, 0.6.8 spread fix).
- Verdict bands (post-hoc re-appliable): pitch/cutoff ±10 cents or ±5 % Hz (looser wins); times ratio 0.75–1.33; levels ±1.5 dB; mod→pitch ±10 % relative; mod→cutoff ±2 dB; LFO rate ±10 %. ✅ needs every point in band + monotonicity.
- No score-based verdicts; no ear verdicts in the table — physical quantities only.
- **No `qpat_map.py` changes** in this campaign (implementation of new curves is a follow-up per parameter).
- DTD USB leak: 1–2 planned Iridium power-cycles per session, restart only between conditions, resume from JSONL log, full re-apply + re-verify afterwards.
- `bloridium.qpat` file names and repo conventions unchanged; docs in English; commit after every task.
- CLAUDE.md rule: every session starts with an announcement to the user before anything on either unit is changed; quiet runs require the Launchpad (user connects it).

## Review Focus

- **Dead row (swallowed set-param):** a condition whose readback failed must never enter the log as measured → runner verify-gate (`loggable()`), Task 4 test.
- **CC7 silently resetting the condition:** hygiene must exclude Iridium CC7 for the `cc7_exception` row → `hygiene_ccs()` composition, Task 3 test.
- **Below-noise-floor false verdicts:** IR points below floor → quiet-run rerun or "below floor, n/a", never "inert" → `needs_quiet()` + verdict path, Tasks 3/4 tests.
- **Duplicate/resumed conditions after a DTD restart:** resume must skip exactly the logged (row, axis, value, take) tuples → `load_log`/`append_record` round-trip, Task 1 test.
- **Wrong patch in a buffer:** every take gets an f₀ sanity check (±3 % of expected); failed takes are re-taken, not logged → `sanity_ok()`, Task 4 test. (Neutral-value trap: every BF sweep contains its neutral value — Task 1 registry test.)

---

### Task 1: Row registry + JSONL log/resume core

**Files:**
- Create: `scripts/param_survey.py`
- Test: `tests/test_param_survey.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class Row` with fields `id: str, title: str, session: int, quantity: str, bf_sweep: tuple[int, ...], irr_sweep: tuple[float, ...] | None, neutral_bf: int, reuse: tuple[str, ...] = (), spot: bool = False, cc7_exception: bool = False, quiet: bool = False, stretch: bool = False, takes: int = 2, notes: str = ""`; `ROWS: dict[str, Row]`; `SESSIONS: dict[int, list[str]]`; `LOG_DIR = REPO / "recordings/param_survey"`; `load_log(path) -> set[tuple[str, str, float, int]]`; `append_record(path, rec: dict) -> None` (JSON line, flushed); `SEEDS: dict[str, list[dict]]` (curated legacy values per row, each record with a `provenance` tag and axis/value/measure fields matching the survey log); `seed_log(log: Path, rows: list[str]) -> int` (appends SEEDS records not already logged, returns count).
- `quantity` is one of `pitch, time, level, mod_pitch, mod_cutoff, rate` (drives Task 3 bands).
- Reuse classes per row exactly as the spec's reuse map: `import` = F2, F3, T5, M1 (spot=True), T6, M2, M3, M4, M5, M8, L8, F1, F5, F8 (all with `reuse` provenance tags) — their SEEDS entries are filled in their session tasks (Task 6–9) from the curated research-doc values; `new` rows have empty `reuse`.

- [ ] **Step 1: Write the failing tests** in `tests/test_param_survey.py`:

```python
def test_registry_complete():
    assert len([r for r in ROWS.values() if not r.stretch]) == 33
    assert set(ROWS) == {r.id for r in ROWS.values()}            # unique ids
    assert SESSIONS == {1: ["F1","F2","F3","F4","F5","F6","F7","F8"],
                        2: ["T1","T2","T3","T4","T5","T6","T7","T8","T9"],
                        3: ["L1","L2","L3","L4","L5","L6"],
                        4: ["M1","M2","M3","M4","M5","M6","M7","M8",
                            "L7","L8","L9","L10"]}

def test_registry_flags():
    assert {r.id for r in ROWS.values() if r.quiet} == {"T9","L3","L4","L8"}
    assert {r.id for r in ROWS.values() if r.cc7_exception} == {"L2"}
    assert {r.id for r in ROWS.values() if r.stretch} == {"L9","L10"}
    assert {r.id for r in ROWS.values() if r.spot} == {"F2","F3","T5","M1"}
    for r in ROWS.values():                  # neutral zero-check in every BF sweep
        assert r.neutral_bf in r.bf_sweep
    for r in ROWS.values():                  # reuse tags only on import/extend rows
        assert (bool(r.reuse) or r.spot) == (r.id in {"F1","F2","F3","F5","F8",
                                                      "T5","T6","M1","M2","M3",
                                                      "M4","M5","M8","L8"})

def test_seed_log_imports_with_provenance(tmp_path):
    p = tmp_path / "log.jsonl"
    SEEDS["F2"] = [{"row": "F2", "axis": "bf", "value": 32.0, "take": 1,
                    "cents": 25.2, "provenance": "doc:PROFILING-INIT-2026-11-21"}]
    assert seed_log(p, ["F2"]) == 1          # seeds once ...
    assert seed_log(p, ["F2"]) == 0          # ... and never twice
    assert ("F2", "bf", 32.0, 1) in load_log(p)

def test_log_roundtrip(tmp_path):
    p = tmp_path / "log.jsonl"
    append_record(p, {"row": "F2", "axis": "bf", "value": 96.0, "take": 1, "f0_hz": 261.9})
    append_record(p, {"row": "F2", "axis": "bf", "value": 96.0, "take": 2, "f0_hz": 261.8})
    assert load_log(p) == {("F2","bf",96.0,1), ("F2","bf",96.0,2)}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_param_survey.py -v`
Expected: FAIL — `No module named ... / name 'ROWS' is not defined` (import error).

- [ ] **Step 3: Implement `Row`, `ROWS`, `SESSIONS`, `SEEDS`, `seed_log`, `load_log`, `append_record` in `scripts/param_survey.py`**

Populate `ROWS` with the 35 rows exactly as the spec inventory tables specify (ids, titles, sessions, quantities, sweeps, neutral values, flags — copy the sweep value lists verbatim from the spec, e.g. F2 `32/48/56/64/72/80/96`, M2 `64/72/80/88/96/104/112/120/127`, T6 `20/30/40/50/60/70/80`). `irr_sweep=None` marks identity rows (3-point spot-check, resolved by the runner). Set `reuse` provenance tags and `spot` flags per the spec's reuse map; `SEEDS` starts empty (filled by the session tasks from curated research-doc values). Module docstring: campaign header referencing the spec.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_param_survey.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/param_survey.py tests/test_param_survey.py
git commit -m "feat(survey): row registry + JSONL log/resume core (33+2 rows)"
```

### Task 2: New estimators in `scripts/_measure.py`

**Files:**
- Modify: `scripts/_measure.py` (append estimator section)
- Test: `tests/test_survey_estimators.py`

**Interfaces:**
- Consumes: existing `SR = audio.SAMPLERATE` in `_measure.py`.
- Produces: `thd_db(x, f0: float, sr: int = SR, n_harm: int = 5) -> float`; `release_time_s(x, sr: int = SR, t_noteoff_s: float, from_db: float = -20.0, to_db: float = -60.0) -> float`; `echo_spacing_s(x, sr: int = SR, max_lag_s: float = 2.0) -> float | None`; `am_rate_hz(x, sr: int = SR, fmin: float = 0.05, fmax: float = 20.0) -> float`; `band_level_db(x, sr: int = SR, flo: float, fhi: float) -> float` (Hann-FFT band energy in dB, re 1.0).

- [ ] **Step 1: Write the failing tests** in `tests/test_survey_estimators.py` with synthetic signals (no hardware): sine + 5 % third harmonic → `thd_db ≈ -26.0` (±1.0); exponentially decaying sine with known −20 dB point at t₀ → `release_time_s` reproduces the constructed time within 5 % (window `t_noteoff_s` given); pulse train with 0.35 s echo spacing → `echo_spacing_s ≈ 0.35` (±0.01); AM at 5.0 Hz → `am_rate_hz ≈ 5.0` (±0.1); band energy of a 440 Hz sine → `band_level_db(400, 500) > band_level_db(100, 200) + 20`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_survey_estimators.py -v`
Expected: FAIL — `ImportError: cannot import name 'thd_db'`.

- [ ] **Step 3: Implement the five estimators in `scripts/_measure.py`**

Each follows the file's existing style (numpy, docstring with the row ids that use it). Algorithms are determined by the tests except: `release_time_s` measures the time for the envelope (RMS, 10 ms frames) to fall from `from_db` to `to_db` **relative to the known `t_noteoff_s` instant** — the design's point: the runner knows when it sent note-off, so no detection. `echo_spacing_s` autocorrelates the tail and returns the first dominant peak lag, `None` if no peak > 0.2 × zero-lag.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_survey_estimators.py -v`
Expected: PASS.

- [ ] **Step 5: Run the existing suite to confirm no regressions, then commit**

Run: `python3 -m pytest tests/ -q`
Expected: PASS (existing tests unaffected — additions only).

```bash
git add scripts/_measure.py tests/test_survey_estimators.py
git commit -m "feat(survey): THD/release/echo/AM-rate/band estimators"
```

### Task 3: Verdict bands, hygiene composition, quiet-run rule

**Files:**
- Modify: `scripts/param_survey.py`
- Test: `tests/test_param_survey.py` (append)

**Interfaces:**
- Consumes: `Row.quantity`, `Row.cc7_exception` (Task 1).
- Produces: `QUANTITY_BANDS: dict[str, dict]`; `evaluate_row(quantity: str, bf_pts: list[tuple[float, float]], irr_pts: list[tuple[float, float]], convert: Callable[[float], float] | None = None) -> tuple[str, dict]` returning one of `"confirmed" | "curve" | "broken" | "na"` + details (worst ratio/Δ, affected region); `hygiene_ccs(skip_ir_cc7: bool = False) -> list[tuple[int, int, int]]` — (channel 0-based, CC, value) for Blofeld ch 4 + Iridium ch 5, CC123=0 + CC7=127 each; `needs_quiet(level_db: float, floor_db: float, margin_db: float = 6.0) -> bool`; `sanity_ok(f0_measured: float, f0_expected: float, tol: float = 0.03) -> bool`.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_param_survey.py`):

```python
def test_evaluate_identity_confirmed():
    pts = [(v, float(v)) for v in (32, 64, 96)]
    assert evaluate_row("level", pts, pts)[0] == "confirmed"

def test_evaluate_time_curve_needed():
    bf = [(32, 1.0), (64, 2.0), (96, 4.0)]
    irr = [(32, 0.5), (64, 1.0), (96, 2.0)]        # 2x off everywhere
    v, d = evaluate_row("time", bf, irr)
    assert v == "curve" and d["worst_ratio"] == 0.5

def test_evaluate_broken_nonmonotone():
    bf = [(32, 1.0), (64, 2.0), (96, 3.0)]
    irr = [(32, 1.0), (64, 0.5), (96, 3.0)]
    assert evaluate_row("time", bf, irr)[0] == "broken"

def test_evaluate_na_when_both_inert():
    bf = [(32, 0.0), (64, 0.0)]
    assert evaluate_row("level", bf, bf)[0] == "na"

def test_hygiene_and_quiet_and_sanity():
    full = hygiene_ccs()
    assert (5, 7, 127) in full
    assert (5, 7, 127) not in hygiene_ccs(skip_ir_cc7=True)
    assert needs_quiet(-65.0, -58.0) and not needs_quiet(-40.0, -58.0)
    assert sanity_ok(261.9, 261.63) and not sanity_ok(300.0, 261.63)
```

Also a pitch-band test: 15-cent systematic deviation → `"curve"`, 5-cent → `"confirmed"`; and a mod_cutoff test: +3 dB → `"curve"`, +1 dB → `"confirmed"`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_param_survey.py -v`
Expected: FAIL — `ImportError`/`NameError` for the new functions.

- [ ] **Step 3: Implement the four functions in `scripts/param_survey.py`**

Band values verbatim from Global Constraints; `evaluate_row` with `convert` interpolates the IR curve (log-x for time/pitch, linear for level) at converted values before applying bands; inert = measured spread below 2 % of span on both devices → `"na"`, one-sided → `"broken"`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_param_survey.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/param_survey.py tests/test_param_survey.py
git commit -m "feat(survey): verdict bands, hygiene composition, quiet/sanity gates"
```

### Task 4: Session runner CLI (`--plan`, `--run`, `--report`, `--probe` skeleton)

**Files:**
- Modify: `scripts/param_survey.py`
- Test: `tests/test_param_survey.py` (append)

**Interfaces:**
- Consumes: Tasks 1–3 (`ROWS`, `load_log`, estimators, gates) plus harness: `midi.connect("blofeld")`, `_device_tool.Iridium`, `M.load_sndd_actual`, `M.capture`, `P.load_init`, `with_overrides`, `overrides_for`, `IridiumState`, `apply_fx` (import pattern as in `scripts/calib_lfo_pitch.py`).
- Produces: `@dataclass class RowSetup` with fields `bf_sdata: Callable[[int], bytes]`, `irr_apply: Callable[[float], dict[str, float]]` (condition set-params for one norm value — used for **both** the converted BF-axis points and the IR device-scale axis points), `verify: Callable[[float], list[tuple[str, float]]]` (readback targets for one value), `convert: Callable[[int], float] | None`, `estimator: Callable[[np.ndarray, np.ndarray], dict[str, float]]` (bf mono, irr mono → measured scalars), `capture_cfg: dict` (note/vel/dur/pre), `fx: str = "dry"`; registry `SETUPS: dict[str, RowSetup]`; `class NotePort` (`.cc`, `.all_sounds_off`, `.note_on`, `.note_off`; wraps the Iridium USB port by default, the Launchpad port during quiet runs); `session_plan(n: int) -> list[dict]` (pure: row × axis × value × take conditions); `run_session(n: int, rows: list[str] | None, log: Path)`; `report(session: int)`; `loggable(verified: bool, sane: bool) -> bool`; CLI `main()`.

- [ ] **Step 1: Write the failing tests** (append):

```python
def test_session_plan_pure_and_complete():
    plan = session_plan(1)
    assert {c["row"] for c in plan} == set(SESSIONS[1])
    assert all(c["axis"] in ("bf", "irr") and c["take"] in (1, 2) for c in plan)
    assert all(c["value"] in ROWS[c["row"]].bf_sweep for c in plan if c["axis"] == "bf")
    # spot rows carry exactly 3 fresh conditions, marked, on the bf axis
    for rid in ("F2", "F3"):
        spots = [c for c in plan if c["row"] == rid and c.get("spot")]
        assert len(spots) == 3 and all(c["axis"] == "bf" for c in spots)

def test_plan_minus_log_is_remaining_work():
    plan = session_plan(1)
    done = {("F2", "bf", 32.0, 1), ("F2", "bf", 32.0, 2)}
    left = [c for c in plan if (c["row"], c["axis"], c["value"], c["take"]) not in done]
    assert len(left) == len(plan) - 2
```

```python
def test_loggable_gate():
    assert loggable(verified=True, sane=True)
    assert not loggable(verified=False, sane=True)   # dead row must not be logged
    assert not loggable(verified=True, sane=False)

def test_quiet_values_flagged():
    assert needs_quiet(-70.0, -58.0)
    assert evaluate_row("level", [(0.0, -70.0)], [(0.0, -70.0)])[0] == "na"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_param_survey.py -v`
Expected: FAIL for the new tests.

- [ ] **Step 3: Implement `RowSetup`, `SETUPS` (empty registry + loader), `NotePort`, `session_plan`, `run_session`, `report`, `main()`**

`run_session` per condition (pattern: `run_group` in `profile_todo_measure.py`): Blofeld `load_sndd_actual(bf_sdata(raw))` → Iridium `init-patch`, sleep 1.0 s, `IridiumState` base apply → condition `irr_apply` → **readback `verify()` with 3 retries** → `apply_fx(fx policy)` → hygiene (`hygiene_ccs`, skipping Iridium CC7 when the row is `cc7_exception`) → `M.capture(capture_cfg)` per take → `sanity_ok` on the FFT fundamental → estimator scalars → `append_record` (never log when `not loggable(...)`; print `RETRY` and take again, max 2 extra) → if `needs_quiet` on an IR level: queue a quiet pass. Quiet pass: prompt the user (`unplug Iridium USB, press Enter`), switch `NotePort` to the Launchpad port (name resolved at runtime via `midi.match_port`), re-record queued conditions (no readback — they were verified before unplugging), prompt replug, reopen the QUIR device. DTD guard: 3 consecutive readback failures → print power-cycle instructions, exit code 2 (rerun resumes). `--probe` is a stub here, implemented in Task 5.

- [ ] **Step 4: Run tests + full suite**

Run: `python3 -m pytest tests/test_param_survey.py tests/test_survey_estimators.py tests/test_scripts.py -v`
Expected: PASS (no regression in `_measure.py` consumers).

- [ ] **Step 5: Commit**

```bash
git add scripts/param_survey.py tests/test_param_survey.py
git commit -m "feat(survey): session runner CLI with verify gates, resume, quiet runs, DTD guard"
```

### Task 5: Session 0 — rig probe (hardware, ~30 min, user present)

**Files:**
- Modify: `scripts/param_survey.py` (`--probe` implementation)
- Output: `recordings/param_survey/probe.json`, journal stub `docs/research/PARAM-SURVEY-2026-11-28.md`

**Interfaces:**
- Consumes: runner devices, `audio.record`, `check_blofeld_mode.py` pattern (Single mode), `midi.list_ports`.
- Produces: `probe_rig() -> dict` with keys `cc7_writes_mainvolume: bool`, `noise_floor_db: float`, `launchpad_port: str | None`, `blofeld_single_mode: bool`, `f0_blofeld_hz: float`, `f0_iridium_hz: float`; appended to `probe.json`.

- [ ] **Step 1: Implement `probe_rig()`** per spec rig-check section: CC7 probe (shell-set `MainVolume` 0.3 → send CC7=127 → shell-read `MainVolume` → collision if changed), 2 s silence recording → In 5/6 floor dBFS, one C4 on each device → `f0` sanity, port scan for a Launchpad-in (DIN path), Single-mode check. No unit test (hardware); keep it read-only except the announced probe CC7/MainVolume writes.

- [ ] **Step 2: Announce to the user, then run** `python3 scripts/param_survey.py --probe`
Expected: `probe.json` with all six keys; console verdict lines, esp. CC7 collision yes/no (decides the L2 exception for real).

- [ ] **Step 3: Record probe results in the journal stub + set `cc7_exception` effective value** (a module-level `PROBE` loaded from `probe.json`; `hygiene_ccs` uses it when the L2 row runs). Commit.

```bash
git add scripts/param_survey.py docs/research/PARAM-SURVEY-2026-11-28.md
git commit -m "feat(survey): session-0 rig probe (CC7/MainVolume, floor, DIN port, tune)"
```

### Task 6: Session 1 — pitch & filter rows (hardware)

**Files:**
- Modify: `scripts/param_survey.py` (SETUPS for F1–F8)
- Test: `tests/test_param_survey.py` (append setup-builder tests)
- Output: `recordings/param_survey/session1.jsonl`, journal section

**Interfaces:**
- Consumes: `RowSetup` (Task 4); estimators: `fft_peak_hz`-style fundamental (existing pattern), `M.inst_pitch_semi` (import from `calib_lfo_pitch`), `spectral_width` (profile_todo_measure); Hz-bridge pattern from calib 200–205 (`spike_cutoff_sweep_*.py`).
- Produces: `SETUPS["F1".."F8"]` entries; per-row BF isolation builds on `P.load_init()["sdata"]` (copy the isolation byte dict from `calib_lfo_pitch.base_sdata`: single sine, FX off, all matrix rows cleared, neutral fade).

- [ ] **Step 1: Write failing tests** for the BF builders: `SETUPS["F2"].bf_sdata(96)` returns SDATA with byte 3 (Osc 1 Detune) == 96 and isolation bytes intact (e.g. byte 128 FX1Type == 0, matrix rows cleared at 261/262/263 == 0, LFO fade byte 167 == 64); same shape for F3 (byte 78 == value), F5 (byte 80), F6 (byte 86), F7 (byte 59).

- [ ] **Step 2: Run tests → FAIL**, then **Step 3: seed the session's reuse rows** (fill `SEEDS` from the curated research-doc values, verbatim with provenance tags): F2 anchors (doc:PROFILING-INIT-2026-11-21, ±101 cent/norm), F3 Hz-bridge fit points (doc:CALIBRATE calib 200–205, 2026-11-14), F5 self-osc threshold (raw 113 → 1.0), F1 A020 case (doc:semitone_slots 2026-11-22), F8 count readback values (doc:TODO-MEASURE 2026-11-21). Verify with a `seed_log` dry call that the log accepts them; the runner then measures only the gaps (F1 coarse/semitone sweep, F5 dB curve, F8 width re-check under 0.6.8) and the spot points (F2/F3 × 3).

- [ ] **Step 4: implement the eight `RowSetup`s** — F1: coarse sweep via bytes 1/2, fundamental estimator; F2: detune, `inst_pitch_semi` heterodyne (spot points 32/64/96); F3: cutoff Hz bridge (Blofeld semitone steps around raw 64 + IR norm axis; spot points 32/64/112); F4: serial DigiFormer context, `Filter2State=Off`, `DigiFormerType` Nave/PPG LP24, per-model amount curve (new); F5: resonance via `band_level_db` at f₀ (dB curve new, threshold seeded); F6: keytrack over notes 48/60/72 (three captures per value, `capture_cfg["notes"]`); F7: unisono width (≥3 s takes, `spectral_width`) — **full fresh sweep, 0.6.8 spread active** (tainted row: `OscNWaveformSpread` is now written from Unisono Detune, verify reads it too); F8: count via readback (`verify` reads `UnisonoCount` + `OscNWaveformSpread`), width at Detune 127. `convert` for each row = the shipped mapping call in `qpat_map` (e.g. `qpat_map.norm`, `raw/113` clamp for reso — import, do not modify).

- [ ] **Step 5: Run tests → PASS**; `--plan 1` review (condition counts per row printed; seeded conditions shown as skipped); commit.

- [ ] **Step 6: Announce, run** `python3 scripts/param_survey.py --run 1` with the user present (DTD restart protocol; no quiet runs in this session). Expected: all *remaining* planned conditions in `session1.jsonl`, ≥ 90 % takes valid.

- [ ] **Step 7: `--report 1`** → verdict lines per row (bands applied, provenance shown) → append session-1 section to the journal. Commit data + journal.

### Task 7: Session 2 — time rows (hardware)

As Task 6, for T1–T9 with reuse-first scope: **T1/T2 fresh under the shipped curves (RC attack, Exp decay — the 0.6.2 Lin anchors are tainted by the 0.6.3 curve switch)**; T3/T4 fresh; T5 seed the GLIDE-2026-11-21 anchor table (doc: provenance), measure the 3 spot points + any spec sweep points absent from the seed (40/100); T6 seed the full raw 20–80 + converted-axis table (doc:LFO-2026-11-21 A7) and measure only the **IR device-scale axis** (norm 0–1, 4–6 points); T7 focused fresh sweep (pre-0.6.6 data tainted — dead-LFO artifact suspicion; verify `LfoNDecay=1.0` active); T8/T9 fresh. Estimators: envelope thresholds 10–90 % / −20 dB (pattern `calib_envelope3.py`), release via `M.release_time_s` with the **known** note-off instant (runner sends note-off at a fixed `dur`, so `t_noteoff_s = pre`), glide (`profile_glide_sweep` pattern, C3→C5), LFO speed `am_rate_hz` on the RMS envelope (window ≥ 60 ms — the 2nd-harmonic lesson), fade half-times (depth profile), clocked LFO vs documented 120 BPM, delay `echo_spacing_s`. T9 uses `fx="fx2"` with FX2Type=Delay (the converter writes no delay time — that gap is the finding). BF builder tests cover bytes 211/213/217 (AmpEnv A/D/R), 199/201/205 (FilterEnv), 57 (glide rate), 161 (LFO1 speed), 167 (fade). Run with user; T9 quiet pass for low feedback values if flagged. `--report 2`, journal, commit.

### Task 8: Session 3 — level & velocity rows (hardware; Launchpad required)

As Task 6, for L1–L6: `SETUPS["L1".."L6"]`. Estimators: `rms_db`, `M.thd_db` (L4 — 12 dB LP + drive context per spec; `verify` reads `FX1Type`/`DriveAmount`), velocity sweeps (loop `capture` over `vel` 20..127; `irr_apply` sets the row's velocity target per converted value; `LfoNDecay` trap n/a here — AmpVelo row is matrix Vel→Volume, verify the matrix row is alive by a quick modulation-depth check at one setting). L2 runs with the CC7 exception if the probe found the collision. L3 ringmod sidebands via `band_level_db` at f₂−f₁. Quiet pass for L3/L4 low points (user unplugs USB per prompt; Launchpad carries notes). `--report 3`, journal, commit.

### Task 9: Session 4 — mod-depth & FX rows (hardware; Launchpad required)

As Task 6, for M1–M8, L7, L8, L9*, L10* with reuse-first scope: **M1** seed MATRIX_PITCH_CAL (doc:2026-11-21), measure 3 spot points + the IR high-amount region; **M2** seed the complete 64–127 direct+matrix table (doc:LFO-PITCH-CALIB-2026-11-26), measure only the IR device-scale axis > 0.748; **M3** seed ≤ raw 103 / ≤ 0.75 (doc:LFO-CUTOFF-CALIB-2026-11-26), measure the IR axis > 0.75 (A9b unblock); **M4** seed the A10/A11 sustain findings (doc:FILTER-ENV-2026-11-27), measure the transient peak + amount curve (sustain 1.0/0.5 sub-conditions); **M5** seed the two extremes + the amt≠64 bug note (doc:TODO-MEASURE 2026-11-21), measure the curve; **M6/M7 fresh** (pulse osc static PW spectrum; tremolo depth); **M8** seed Test E (doc:MAPPING-MASTER, cos 0.997/0.998), no fresh measurement; **L7 fresh** (chorus rate/depth/mix via `am_rate_hz`/`modulation_depth`/tail); **L8** seed the mix table (doc:todo_measure_reverb 2026-11-21), measure only decay; **L9/L10** stretch only if session time permits. Estimators: `calib_lfo_pitch` heterodyne (M1, M2), `calib_lfo_cutoff` centroid depth (M3), Hz tracking for M4, spectral pulse change + `modulation_depth` (M5, M6), `pan_desc` (M8), `tail_metric` pattern (L8, L10). `--report 4`, journal, commit.

### Task 10: Master table + journal consolidation (docs, no hardware)

**Files:**
- Modify: `CALIBRATE.md`, `docs/research/PARAM-SURVEY-2026-11-28.md`, `TODO_MEASURE.md`, `FIXES_HISTORY.md`
- Test: none (docs) — verification is content review against `--report` outputs.

- [ ] **Step 1: Rewrite `CALIBRATE.md` §2 as the master table**: one row per survey row (id, parameter BF→IR, quantity, verdict, worst deviation + region, **provenance** — `imported (source, date)` / `spot-check` / `extend (source)` / `fresh` —, action: none / anchor-curve proposal / broken-mapping fix, source = journal §). §3 candidate list is dissolved into the table (each old candidate mapped to its row id or kept with a note if out of scope). Add the "Not comparable" section from the spec. Keep §1 (method) and §4 (tooling) — add `param_survey.py` to §4.

- [ ] **Step 2: Consolidate the journal**: per row — setup summary, both-axis curves (small tables), fit/anchor proposal for every 📏 row (raw → IR norm anchor points ready for a fix session), verdict band applied, "below floor, n/a" points listed.

- [ ] **Step 3: Update `TODO_MEASURE.md`** (open items superseded by the survey get resolved-with-reference; new fix-session candidates listed with row ids) **and `FIXES_HISTORY.md`** (campaign entry, version bump if any code behavior changed — none expected, non-goal).

- [ ] **Step 4: Commit**

```bash
git add CALIBRATE.md docs/research/PARAM-SURVEY-2026-11-28.md TODO_MEASURE.md FIXES_HISTORY.md
git commit -m "docs: parameter survey master table + journal (33 rows, verdicts, anchor proposals)"
```

---

## Self-Review

- **Spec coverage:** every spec inventory row maps to a session task (F1–F8 → T6, T1–T9 → T7, L1–L6 → T8, M1–M8 + L7–L10 → T9); two-axis sweeps, quiet runs, CC7 probe, DTD protocol, verdict bands, **reuse-first (seeding, spot rows F2/F3/T5/M1, tainted T1/T2/T7/F7)**, deliverables (journal, master table, `CALIBRATE.md` restructure, `TODO_MEASURE`/`FIXES_HISTORY`) all have tasks. Non-goal (no `qpat_map.py` changes) is enforced by Global Constraints.
- **Step scan:** hardware tasks carry setup-builder tests offline + run/verify steps with expected outputs; no step decides nothing.
- **Type consistency:** `Row`/`SESSIONS`/`load_log`/`append_record` (T1), estimators (T2), `evaluate_row`/`hygiene_ccs`/`needs_quiet`/`sanity_ok` (T3), `RowSetup`/`SETUPS`/`NotePort`/`session_plan`/`run_session` (T4) are used under exactly these names in T5–T9.
- **Review Focus:** all five failure modes have pinning tests (T3/T4) plus protocol steps.
- **Proportion:** plan ≈ spec length; bodies only where the test does not determine the algorithm (release windowing, echo peak rule).
