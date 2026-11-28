# Findings — current reference

Empirically verified on the reference rig. This file holds the facts still needed for
normal work; dated measurement journals and superseded notes are in `docs/research/`.

## Reference rig

| Device | MIDI | Audio (Scarlett 18i8, 48 kHz) |
|---|---|---|
| Blofeld (FW 1.24, Single Mode) | USB port `Blofeld`, channel **5** | inputs **3/4** (0-based c2/c3) |
| Iridium Keyboard (OS 4.1.0b2, SOM2) | Parts 1–4 = channels **6–9** | inputs **5/6** (0-based c4/c5) |
| Launchpad Pro MK3 | DIN fallback; carries Iridium MIDI during measurements | – |

- On the USB endpoint `Iridium Keyboard (MIDI 2.0) MIDI 2.0`, CoreMIDI delivers MIDI 1.0
  bytes as UMP; plain mido messages work. The `... Synth` endpoint receives nothing.
- Direct Iridium USB can create a ground-loop noise on inputs 5/6. For low-noise A/B
  recordings use the Launchpad DIN path and unplug the Iridium USB; the shipped
  `bloridium.yaml` uses USB for convenience (switch the ports for measurements).
- The Iridium keyboard sometimes boots with a split preset (e.g. 0039 “Stepping Out”);
  then only part of the range sounds. Check or load a single patch before measuring.
- Scarlett/AVFoundation sometimes does not release the device immediately; `audio.record`
  retries after a short pause. With ≥ 16 channels, record raw and slice in numpy
  (ffmpeg’s `pan` filter supports at most 8 channels).

## Blofeld SysEx (documented, works)

Format `F0 3E 13 <dev> <cmd> [data] F7`; requests carry no checksum.

| Request | Cmd | Reply | Content |
|---|---|---|---|
| `F0 3E 13 00 00 BB NN F7` (SNDR) | 0x00 | SNDD (0x10) | sound at location BB NN (383-byte SDATA + checksum) |
| `F0 3E 13 00 20 LL HH PP XX F7` (SNDP) | 0x20 | – | set parameter index 0..382 |
| `F0 3E 13 00 04 F7` (GLBR) | 0x04 | GLBD (0x14) | global parameters |
| `F0 7E 7F 06 01 F7` | – | identity | Waldorf `0x3E`, Blofeld model `0x13` |

- SNDD checksum = `sum(SDATA) & 0x7F`; status/IDs are not counted.
- **Location matters**: the edit buffer (BB NN = `7F 00`) contains the last *edited*
  sound, not the selected one. Always request by location (A043 = `00 2A`).
- Single Mode is required for transfer (`Shift+Sound/Multi`); in Multi Mode the channel
  scan is not a reliable mode indicator. Send CC123 (+ CC120) on all channels and wait
  ~4 s before scanning.
- Official spec: `docs/manuals/Blofeld_sysex_v1_04.pdf` / `.txt`; SDATA table in
  `bloridium/blofeld_dump.py`.

## Iridium interfaces

- **No documented SysEx application layer** and no USB-drive mode. Patches arrive as
  `.qpat` files on SD/USB (`Load > Actions > Import`) and are read back via
  `Export`. Incoming **NRPN is ignored**; the panel only sends NRPN.
- OS 4.1.0b2 also accepts private device-side tooling that is **not part of this project**.
  Some archived measurement runs were taken with it; it is firmware-specific and not part of
  the normal convert/transfer workflow.
- Computer control in this project: **MIDI CC** (the published list has 115 assignments,
  CC 2–116; direct control needs a `.mimap` or MIDI Learn), **program change** (only
  selects within the active Favorites set) and **notes**.
- **CC7 is main/Output Level by default (CC7 = 0 → silent).** A loaded `.mimap` can
  reassign CC7 (the `rdb` map maps it to Filter1 Amount); then it no longer silences.
  Check the loaded map before touching CC7. Likewise CC0/CC32 may change from bank
  select to parameters when a map is loaded — choose the Favorites set on the device.
- Measured Favorites/PC mapping: `docs/IRIDIUM-FAVORITES-MAP.md`; the authoritative
  slot list for scripts is `DEFAULT_MAP` in `scripts/sim_sweep_pcs.py`.

## `.qpat` format

- 512-byte header (magic `b4 ec 33 00`, version, name/creator/description, four
  categories, parameter count, resource headers), then 68-byte records:
  `float32 LE` normalized value, `char[32]` key, `char[32]` display string; sample maps
  follow as tab-separated data.
- OS 4 expects **version 14** files; the template ships as v8 and is rewritten on export.
- Runtime enums (OS 4.1.0b2) equal qpat enum values; old displayed strings in some
  exports are stale. See `docs/refs/runtime_enums_2026-11-18.md`.
- File names must be SD-safe (`bloridium.qpat.sd_filename`: no spaces, only
  `[A-Za-z0-9-_.]`), because device-side load paths have no quoting.

## Similarity score and prognosis

- **Score v2** (`score_version: 2`): `70 % · (1 − spec_mad_db/20 dB) + 30 % · (1 − env_dtw)`,
  0–100, plus per-band dB deltas. `spec_mad_db` is the mean level-aligned log-spectrum
  deviation; the old v1 dB cosine saturated (saw vs. white noise scored 99.3) and is kept
  only as the diagnostic `spec_cos`. Log rows without `score_version` are v1 and are
  skipped by `prognose train`.
- The 20 dB scale is heuristic. The score is a **relative** guide, not a perceptual
  verdict; note 72 (C5) is the best comparison octave.
- Prognosis is a rough random forest over Blofeld SNDD parameters. The shipped model is
  v2-trained (R² ≈ 0.06 holdout / 0.13 CV); v3 labels did not improve it. Do not present
  predictions as precise.

## Archived material

`docs/research/` contains dated measurements and design notes: profiling sweeps,
per-block calibration (glide/LFO), RF100 runs, Phase-B evaluation, the old CC mapping
draft, German originals, historical handovers and superpowers plans/specs. Treat them as
evidence, not as current instructions.

## 2026-11-22 — A12: DigiFormerAmount braucht keine globale Skalierung

- Gültiger A/B (Slot-Load + Readback) über **alle 30 seriellen F2-Sounds** mit
  `DigiFormerAmount = 0,65 × aktuell`: **mean Δ +0,7**, 11 besser / 10
  schlechter. Ausreißer: A044 +29,6, A001 +19,0, A049 +12,3, A018 +12,0 gegen
  A083 −21,1, A006 −17,2, A023 −10,8. Ein Skalar ist damit **nicht**
  gerechtfertigt.
- A005 (HP 12dB) mit tiefen Noten: aktuell 85/71/64 (36/48/60), k=0,65
  83/72/70, k=0,35 88/73/67 → der HP ist nicht die Ursache des fehlenden
  Basses. Der bleibt der Sub-Oktav-/CoarsePitch-Fall.
- Konsequenz: A12 bleibt offen, aber neu gefasst — Amount-Kennlinie pro
  Former-Modell gegen Hz kalibrieren, nicht die Filter-Cutoff-Norm skalieren.

## 2026-11-22 — Sub-Oktav-Ursache: Template-Semitone-Slots (Fix, +33 Punkte)

- **Ursache:** Das Template `template_waveform.qpat` liefert
  `Osc2WaveformSemitone2 = 0` und `Osc3WaveformSemitone1 = 0`; 0 bedeutet
  **−12 Halbtöne**. Der Konverter hat diese Slots nie überschrieben, also lief
  **Osc 3 in jedem konvertierten Sound eine Oktave zu tief** (und Osc 2 je nach
  aktivem Slot ebenfalls). Das CoarsePitch-Mapping war korrekt.
- **Beweis (live, Slot-Load + Readback):** A020 Osc3 (Coarse 24 = +0) klang
  262 Hz statt 523 Hz. `Osc3WaveformSemitone1 = 12` → 525 Hz. Nur Slot 1 ist
  aktiv; Slots 2–4 sind inert.
- **Wirkung am Gerät** (nur diese Slots auf 12 gesetzt, sonst identisch):
  A020 30,3 → **63,0**, A023 40,2 → **51,8**, A024 38,2 → **61,2**.
- **Fix:** `qpat_map.py` setzt für alle drei Oszillatoren alle vier
  `OscNWaveformSemitoneX` auf 12 (+0) — die Blofeld-Semitone steckt bereits in
  CoarsePitch. Test: `test_waveform_semitone_slots_neutral`.
- **Neu konvertiert:** `transfer/rf100_v4` (SD `rf400`, Slots 300–399);
  Diff gegen v3 = nur die zwei geleakten Slots. 88/100 Sounds haben Osc3 hörbar.
- **Nächster Schritt:** v4 auf SD kopieren, Slots 300–399 laden, neu messen;
  die v3-Scores (26–96) sind für Sounds mit hörbarem Osc3 zu niedrig.

## 2026-11-22 — RF100 v4 (Semitone-Fix): Messung, Entropy, Retrain

- **Messung** (`transfer/rf100_v4`, Slots 200–299, Slot-Load + Readback):
  200 Zeilen, **196 gescort**, 4 stumm (A050, A097 — beide Noten).
  **mean 70,7**, Median 72,0, Range 28,0–**97,8**.
- **Entwicklung:** v2 51,1 → v3 67,0 → **v4 70,7**. Gegen v3 auf 98 Sounds
  **+3,8**, 53 besser / 28 schlechter.
  - Größte Gewinne: A053 44,6→84,9, A025 57,1→90,1, A020 32,2→62,3,
    A024 39,1→65,0, A035 64,4→88,2.
  - Größte Verluste: A015 68,0→48,6, A003 87,8→69,6, A026 67,9→54,7,
    A061 59,2→47,5 (teils Messstreuung bei sehr leisen/percussiven Patches).
  - Die Semitone-Ziele: A020 +30, A024 +26, A023 +8.
- **Entropy** (n=98): H(y)=2,83 bits; `spec_mad_db` zirkulär (IG 1,74);
  partielle IG: `spec_dtw` 0,390, `env_dtw` 0,584.
- **Retrain** (`--target score`, v4-Labels): n=98, MAE 11,05, RMSE 13,26,
  **R² −0,234 / R²_cv 0,070** → **nicht geshippt**. `models/prognose_rf.pkl`
  bleibt v2 (MAE 10,47, R² 0,064/0,132). Die besseren Labels sind noch weniger
  aus den Blofeld-Parametern vorhersagbar; die Restfehler dominieren.
- **Stille-Fälle:** A014/A026/A052/A070/A072 waren im Lauf zeitweise stumm.
  Kein Fix-Regress: mit zurückgesetzten Slots genauso laut/leise. Ursache ist
  das Messfenster (0,35 s Pre-Roll) bei Patches mit Amp-Sustain 0 und
  zu kurzem Iridium-Decay; A072 zusätzlich mit Attack 0,72.
- **Offen:** Hüllkurven-Zeitabbildung kalibrieren (Decay/Attack), Messprotokoll
  für Sustain-0-Patches (ab Note-On aufnehmen), Ausreißer A015/A061 prüfen.

## 2026-11-22 — Hüllkurven: Form passt mit RC, Zeiten sind der größere Fehler

- **Kurvenform (synthetisch, sauberer Test-Patch, normierte Hüllkurve):**
  - Decay: Blofeld-Form ≈ **RC** (RMS-Diff 0,034 gegen 0,122 Lin / 0,209 Exp).
  - Attack: **RC** am nächsten (0,07 gegen 0,105 Lin, 0,63 Exp).
  - Release: bei gleichem Norm-Wert passte Lin formal besser (0,114), aber die
    Dauer war nicht angeglichen → nicht belastbar.
- **Echte Sounds (A/B Lin vs. RC, alle Amp/Filter-Kurven):**
  A003 +1,3 · A016 **−4,8** · A053 −0,4 · A057 +3,8 · A070 +1,4 → Mean **+0,3**,
  also score-neutral. Die Form allein reicht nicht; die **Zeitabbildung** ist
  der Hebel.
- **Zeiten:** Blofeld Attack raw 64 ≈ 0,19 s, raw 96 ≈ 1,4 s. Iridium Attack
  norm 0,5 ≈ 1,18 s (RC, -10-dB-Schwelle) — der aktuelle lineare Normwert ist
  damit rund **6× zu langsam**. Das erklärt die stummen percussiven Patches
  (A014/A026/A052/A070), deren Klang vor dem Messfenster tot ist.
- **Messhürde:** Der synthetische Sweep ist mit der lazy QUIR-Shell unzuverlässig
  (nicht-monotone Zeiten, Kommandos teils nicht rechtzeitig angewendet). Für eine
  belastbare Kalibrierung muss nach jedem `set-param` ein Readback verifiziert
  werden; Skripte: `scripts/calib_envelope.py`, `scripts/calib_envelope2.py`.

### Hüllkurven-Zeiten kalibriert (Attack/Decay, 0.6.2)

- Messung mit sauberem Test-Patch (Blofeld SNDP, Iridium init + Filter-Bypass,
  Lin-Kurven) und konsistenter Metrik (Attack 10–90 %, Decay bis −20 dB).
  Anker (raw → Iridium-Norm):
  - Attack: 0→0,0 · 32→0,02 · 64→0,22 · 96→0,52 · 127→0,55
  - Decay:  0→0,0 · 32→0,29 · 64→0,35 · 96→0,58 · 127→0,60
  Die alte lineare Abbildung (raw/127) war im Attack bis ~3× zu langsam.
- A/B auf echten Sounds (nur Amp/Filter1-Attack/Decay geändert):
  **A003 +4,7, A016 +4,7**; A014/A026/A070 bleiben stumm (Messfenster, s. u.).
- **Kurven bleiben Lin:** RC passt zwar analytisch besser zur Form, aber ein
  früherer Nutzerbefund und der Score-A/B (nur +0,3) sprechen dagegen — vorerst
  keine Änderung.
- **Release bleibt linear** (unzuverlässig gemessen; Note-Off-Erkennung).
- **Stumme Percussive-Patches** (Sustain 0, kurzer Decay) sind ein
  Messprotokoll-Problem: Aufnahme ab Note-On statt 0,35 s davor.
- Neu konvertiert: `transfer/rf100_v5` (SD `rf500`, Slots 300–399).

### RF100-Messlauf v5 (Onset-Protokoll, 2026-11-22)

- **Slot-Falle:** Der Verzeichnis-Import vergibt Slots in Dateireihenfolge.
  `rf100_v5` (im Manifest für 300–399 gebaut) landete beim Import ab 200 in
  **200–299**; Readback von A001/A051/A100 bestätigt die Reihenfolge.
  Der Runner hat dafür jetzt `--slot-start 200`. Die v4-Slots sind damit
  überschrieben.
- **Ergebnis:** 200 Zeilen / 100 Sounds — Mittel **79,5**, Median 81,3,
  `spec_mad` 5,4 dB, `env_dtw` 0,050, `spec_cos` 0,991.
  Urteile: 63 close / 125 medium / **12 far** (v4: 24/137/35).
- **Vergleich zu v4** (98 gemeinsame Sounds): +8,7 im Mittel, 83 besser,
  11 schlechter. **Nicht kausal zurechenbar**, weil gleichzeitig das
  Aufnahmeprotokoll gewechselt hat (Onset statt 0,35 s Pre-Roll).
- Die 11 Verschlechterungen sind spektral, nicht in der Hüllkurve:
  A025 −14,8 (mad 2,6→6,8), A035 −11,7, A053 −11,4, A064 −9,8,
  A070 −8,2, A090 −7,8. Vermutlich schneidet das alte Fenster den
  Attack-Transienten weg, der jetzt mitbewertet wird.
- **Prognose-Modell:** v5-Retrain (n=100, MAE 7,39) ergibt
  R² −0,029 / R²_cv 0,110 gegen v2 (0,064/0,132) → **v2 bleibt**.
  `prognose entropy` zeigt warum: `spec_mad_db` hat IG 2,28 von H 2,82,
  ist aber Bestandteil der Score-Formel (Score = 70 % spektrale Ähnlichkeit
  + 30 % Hüllkurve) — die Log-Features sind zirkulär.

### Protokoll-A/B (gleiche Patches, altes Fenster vs. Onset)

`scripts/protocol_ab.py` misst dieselben v5-Patches zweimal (10 Sounds, je 2
Noten). Auswahl bewusst extrem (6 Verschlechterungen + 4 Verbesserungen aus
dem v4↔v5-Vergleich), daher **kein repräsentativer Mittelwert**:

| | alt (0,35 s Pre-Roll) | Onset | Δ |
|---|---:|---:|---:|
| Mittel (19/20 Zeilen) | 65,0 | 70,9 | **+5,8** |

- Der Protokoll-Effekt ist **patch-abhängig**, kein konstanter Offset:
  perkussive Sounds ohne Sustain gewinnen massiv (A051 +33, A057 +33,
  A041 +26 — vorher war das Material schon tot), dichte/klingende Sounds
  verlieren (A064 −11, A070 −8, A053 −5, A025 −5), weil der Attack-Transient
  und ein längeres Segment (2,1 s vs. 1,5 s) mitbewertet werden.
- Damit ist der v5-vs-v4-Delta (+8,7) **nicht** in Konverter und Protokoll
  zerlegbar, solange die Protokoll-Stichprobe nicht repräsentativ ist.

### Don Solaris AnalogVoltage (Bank E) — Mapping-Befunde 2026-11-22

- **SD-Upload verifiziert:** Nach dem Import ab 200 liegen **E001-E100 in
  200-299**. 12-Parameter-Fingerprint (Cutoff/Reso/Env/Matrix/LFO/Vol) gegen
  die lokale 0.6.2-Konvertierung: Slot 200=E001, 250=E051, 299=E100,
  max. Abweichung 0.0005 -> Webapp- und CLI-Konvertierung sind identisch.
- **Sync-Sounds:** Bei aktivem `Osc 2 Sync to O3` gehört die Pitch-Modulation
  auf **WF2 Sync** (Iridium-Dst 50, `param-info 2480`), nicht auf `Osc2 Pitch`
  — sonst wird nur der ganze Oszillator verstimmt. `Osc2WaveformSync` ist
  kontinuierlich (Gerät: 0-36 Halbtöne), kein Schalter; Grundwert 0,25
  (Gehör-Abgleich E016 vs. Slot 215).
- **Filter-Drive:** Blofeld-Filterdrive auf einem 24-dB-LP entspricht eher
  `24dB sat. LP` (Gehörentscheidung). Die frühere FX1-Drive-Simulation
  entfällt dafür, sonst verzerrt es doppelt. 27 der ersten 100 Bank-E-Sounds
  haben F1-Drive > 0.
- **Hüllkurven:** Die Lin-Kurven machten Releases zu lang; jetzt
  Attack = RC, Decay = Exp, Release = Exp (Entscheidung des Nutzers).

### Poly/Mono wird jetzt gemappt (0.6.4)

- Blofeld `Allocation/Unisono` = `0uuu000a` (Spec 4.10): Bit 0 = Mono.
  Iridium hat doch einen Mono-Modus: `PolyMonoMode` (0 Poly, 1 Mono) —
  live verifiziert (param-info 2870, Wert umschaltbar). Die ältere Notiz
  "der Iridium hat keinen Mono-Modus" ist damit widerlegt.
- Betroffen: 40 der ersten 100 AnalogVoltage-Sounds (Bässe/Leads), 14 in Bank A.

### Don Solaris Bank E — Messlauf (0.6.4, 2026-11-22)

200 Zeilen / 100 Sounds, Onset-Protokoll, Slots 200-299 (verifiziert):

| Kennzahl | Bank E | Bank A/v5 |
|---|---:|---:|
| Mittel | **68,2** | 79,5 |
| Median | 68,6 | 81,3 |
| sd | 11,0 | 9,3 |
| close / medium / far | 10 / 141 / 49 | 63 / 125 / 12 |

- Vergleich der Untergruppen: **Mono 68,3 vs. Poly 68,1** (kein Mono-Nachteil),
  `24dB sat. LP` 70,2 vs. sauberer Filter 67,6, Sync-Sounds (n=2) 58,0.
- Innerhalb-Sound-Streuung zwischen den beiden Noten: Mittel 7,8 Punkte
  (Median 6,8) -> das Label selbst hat ~3 Punkte Rauschen, erklärt die
  Modell-Schwäche also nicht.
- Schwächste Sounds: E072 Velo City Bass 33,9 (Drive 18, Chorus+ClockDelay),
  E078 OBX FlameThrower 41,9, E015 OB Love 46,5, E001 Prophet Brass 47,9,
  E077 TX81z Bass 48,0 (Drive 30), E041 48,6, E005 SCI Unison Sync 48,9.

### Prognose: kein Modell generalisiert (2026-11-22)

`scripts/eval_model_bank.py` (pro Location) und Gegenproben über die Bänke:

| Modell | getestet auf | R² | Steigung | Spearman |
|---|---|---:|---:|---:|
| v2 (`prognose_rf.pkl`) | eigener Log `sim_log_v2_rf` | +0,68 | 1,43 | 0,86 |
| v2 | v4 | −2,57 | — | −0,02 |
| v2 | v5 | −9,64 | −0,06 | −0,08 |
| v5-Retrain | Bank E | −1,82 | 0,74 | 0,11 |
| Bank-E-Retrain | Bank A | −2,25 | 0,14 | −0,01 |
| kombiniert (A+E) | Bank E / A | 0,50 / 0,66 | 1,45 / 1,40 | 0,80 / 0,84 |

- Die kombinierten Werte sind **in-sample** (Modell auf genau diesen Zeilen
  trainiert); der ehrliche Holdout ist R² 0,138 / R²_cv 0,128.
- Einzelbänke: Bank-E-Retrain Holdout R² −0,237, Bank-A-Retrain −0,029.
- Ridge/lineare Modelle mit Top-k-Features transferieren ebenfalls nicht
  (R² < −1 in beide Richtungen, Spearman ≤ 0,26).
- **Fazit:** Der Score lässt sich aus den Blofeld-Parametern derzeit nicht
  vorhersagen. v2 war ein Memorierer seines eigenen Logs. 367 Features bei
  n=100 überfordern den RF; die Entropie-Analyse zeigt zusätzlich, dass die
  Log-Features zirkulär sind (`spec_mad_db` ist Teil der Score-Formel).

### Kleines Feature-Set, 150/50-Split (2026-11-22)

`scripts/experiment_prognose_small.py`: stratifizierter Split (75 A + 75 E
train, 25 A + 25 E test), 3 Seeds, 200 Bäume (hausgemachter RF).

| Variante | MAE | R² gesamt | R² Bank A | R² Bank E | Spearman |
|---|---:|---:|---:|---:|---:|
| alle 367 | 7,91 | +0,188 | **−0,002** | **−0,007** | 0,46 |
| kuratiert 24 | 8,39 | +0,111 | −0,228 | −0,065 | 0,40 |
| kuratiert 24, Tiefe 4 | 8,35 | +0,110 | −0,235 | −0,048 | 0,41 |
| kuratiert Top-10 | 8,31 | +0,138 | −0,123 | −0,060 | 0,45 |
| kuratiert Top-5 | 8,24 | +0,138 | −0,175 | −0,015 | 0,43 |

- Der positive Gesamtwert ist **ausschließlich der Bank-Unterschied**
  (A-Mittel 79,5 vs. E 68,2). Innerhalb einer Bank ist R² ≈ 0.
- Das kleine Set ist nicht besser als alle 367 — eher etwas schlechter.
- Konsequenz: Ein Modell kann derzeit nur „welche Bank" erkennen, nicht
  „welcher Sound klingt schlechter".

### Wiederholbarkeit der Scores (2026-11-22)

Dieselben Patches mehrfach gemessen (gleiches Protokoll, Note 60):

| Sound | Messungen | Spanne |
|---|---|---:|
| E002 | 78,2 · 77,0 · 74,7 | 3,5 |
| E007 | 75,2 · 76,0 · 76,3 | 1,1 |
| E051 | 55,1 · 54,5 · 47,6 | 7,5 |
| E072 | 46,8 · 57,6 · 55,1 (im Lauf: 40,6) | 17,0 |

- Typische Streuung ~3 Punkte, bei einzelnen Sounds (E072, E051) bis 17.
- Der erste Ton nach einem Load ist **nicht** generell schlechter
  (E002/E051 fallen sogar leicht ab) — die Instabilität ist patch-spezifisch.
- Die Bank-E-Ausreißer sind damit teils Messrauschen, teils echte
  Spektralfehler; ihre Rangfolge ist nicht belastbar.

### Ausreißer-Spektralbild (Bank E)

- E072/E001/E015: Iridium deutlich zu dunkel (Bänder 60–180 Hz +35…47 dB,
  1,2–2,6 kHz −30…−34 dB) — Filter bleibt zu geschlossen.
- E077/E078: Iridium zu dünn (60–180 Hz −63…−75 dB) — Filter/Cutoff zu tief.
- Beide Muster passen zu einer zu schwachen `Filter1EnvAmount`-Wirkung
  (Konverter schreibt `raw/127`; Iridium-Factory-Patches nutzen 0,5 als
  neutralen Wert). Am Gerät ließ sich das mit E072 nicht monoton bestätigen
  (Filter-Env-Sweep messtechnisch instabil) — offene Frage.

### Filter-Env-Amount bipolar (0.6.5, Entscheidung 2026-11-22)

- `Filter1/2EnvAmount` wird jetzt als `0,5 + 0,5*raw/127` geschrieben.
  Begründung: Iridium-Factory-qpats stehen auf 0,5000 (neutral), der Template-
  Wert ist 0,8523. Mit `raw/127` hatte raw 86 nur +0,18 statt +0,68 Regelweg.
- **Noch nicht sauber verifiziert:** der monotone Test am Gerät war wegen der
  patch-spezifischen Messstreuung nicht eindeutig (E072 schwankte 40–64).
  Offener Punkt: sauberes Test-Patch, nur Cutoff + Amount sweepen.
- Gleicher Verdacht besteht für `FilterNVeloAmount` und `AmpVeloAmount`
  (weiterhin `norm(raw)`) — bewusst noch nicht geändert.

### LFOs waren komplett stumm (0.6.6, 2026-11-23)

- Symptom: auf E090 ("Soft Pulses", Slot 289) hatte **keine** Modmatrix-Zeile
  mit einem LFO eine Wirkung - auch `LFO2 -> Pitch` bei 1,81 Hz und 52 %
  Amount nicht; auf einem Init-Sound funktionierte es.
- Ursache: der Konverter schrieb bei neutralem Blofeld-`Fade` (raw 64)
  `LfoNAttack = 0` **und** `LfoNDecay = 0`. `Decay = 0` schaltet den LFO-Ausgang
  ab. Alle Factory-/Template-qpats stehen auf `LfoNDecay = 1.0`.
- Messung am Gerät (Edit-Buffer, Note 60, Pitch-Peak 95-185 Hz + Spektralflux):
  - `Lfo2Decay 0.0`: Pitch flach (0,0 +/-0,1 Halbton), Flux 0,37
  - `Lfo2Decay 1.0`: echtes Vibrato (+/-4 Halbtöne), Flux 1,01
  - zurück auf 0.0: wieder flach
- Die Osc-Parameter selbst sind **alle** im zulässigen Bereich (CoarsePitch 31
  = +7, PitchBendRange 36 = +12, Semitone 12 = +0, Vol 0-1) - kein
  Firmware-/Ghidra-Fall.
- Fade-out (negativer Blofeld-Fade) ist jetzt als Approximation markiert statt
  den LFO zu killen; die Iridium-Decay-Skala bleibt offen (A7).

### 0.6.5 / 0.6.6 im A/B isoliert (2026-11-23)

Nach dem gemeinsamen Neulauf (Bank A v7, Bank E v2) beide Änderungen einzeln
gegengeprüft, jeweils gleicher Patch, nur der eine Parameter umgeschaltet:

**Filter-Env-Amount bipolar (0.6.5)** — `scripts/ab_env_amount.py`, Note 60:

| Sound | raw/127 | 0,5+0,5*raw/127 | Δ |
|---|---:|---:|---:|
| E015 | 53,3 | 63,8 | +10,6 |
| E089 | 68,3 | 78,9 | +10,6 |
| E072 | 44,5 | 53,9 | +9,4 |
| E077 | 52,8 | 58,2 | +5,4 |
| E001 | 56,7 | 60,7 | +4,0 |
| **Mittel** | | | **+8,0** (5/5) |

**LFO-Decay (0.6.6)** — `scripts/ab_lfo_decay.py`, Note 60:

| Sound | Decay 0,0 | Decay 1,0 | Δ |
|---|---:|---:|---:|
| E072 | 47,3 | 57,0 | +9,7 |
| E016 | 46,1 | 53,0 | +6,9 |
| E001 | 59,9 | 60,9 | +1,0 |
| E089 | 80,8 | 80,0 | −0,8 |
| E090 | 63,7 | 53,1 | −10,7 |
| **Mittel** | | | **+1,2** |

- Der LFO-Fix ist **akustisch zwingend** (ohne ihn ist der LFO tot), kostet im
  Score aber Punkte, weil `spec_mad_db` das zeitlich gemittelte Spektrum
  vergleicht: ein statisches Signal liegt näher am Blofeld-Mittel als ein
  lebendiges mit nicht phasengleichem LFO. E090 ist der Extremfall.
- Konsequenz für die Bewertung: Scores modulierter Sounds sind mit dieser
  Metrik systematisch pessimistisch. Für die Qualitätsaussage zählt bei ihnen
  das Gehör mehr als der Score.

### Rücknahme: Filter-Env-Amount (0.6.7, 2026-11-26)

- Die bipolare Abbildung (0.6.5, `0,5 + 0,5*raw/127`) war im A/B-Score **+8,0**
  besser (5/5 Sounds), klang für den Nutzer aber **deutlich schlechter**: die
  Filter-Hüllkurve öffnet damit zu weit. Entscheidung: zurück auf `raw/127`.
- Lehre für die Bewertung: `spec_mad_db` belohnt spektrale Helligkeit. Ein
  stärker öffnender Filter gewinnt Punkte, auch wenn er musikalisch falsch ist.
  Bei Filter-/Hüllkurven-Änderungen entscheidet das Gehör, der Score ist nur
  ein Indikator.
- Der LFO-Decay-Fix (0.6.6) bleibt: lebende LFOs sind eine Bereicherung, auch
  wenn die Modulation gelegentlich zu stark wirkt (offen: Amount/Speed-Skalierung,
  insbesondere `Clocked`-LFOs und die 2-4x zu langsame Iridium-Geschwindigkeit).
- Konsequenz für das Prognose-Modell: Es wurde auf 0.6.6-Daten trainiert; mit
  dem Revert passt die Verteilung nicht mehr exakt. Bleibt als "experimentell"
  gekennzeichnet.

### LFO→Pitch-Tiefe kalibriert (A8, 2026-11-26)

- Init-Aufbau (A066, Osc1 Sine, LFO1 ~1 Hz), beide Geräte gleichzeitig,
  Heterodyn-Frequenzverfolgung: BF- und IR-Vibrato-Tiefe stimmen im
  musikalischen Bereich (raw 64–80, IR-Amount 0.5–0.563) überein
  (Ratio 0,98–1,11) — `amt_bipolar` (Divisor 254) ist dort korrekt.
  **Keine globale Dosisänderung.** Direkt- und Matrix-Pfad verhalten sich
  identisch.
- Oberhalb raw 88 unterschreitet der Iridium die Blofeld-Tiefe deutlich
  (0,52/0,25/0,19) — betrifft 8/200 Sounds (A003, A037, A048, A051, A071,
  A072, A099, E042).
- A001s Urteil „LFO etwa ½ zurückdrehen" kann damit nicht am Amount liegen
  (A001: raw 70/58, im bestätigten Bereich). Hauptverdächtiger ist die
  **LFO-Geschwindigkeit**: `Lfo1Speed = 0.457` ≈ 5 Hz auf dem Iridium, der
  Blofeld läuft laut A7-Kurve bei dem raw-Wert langsamer. Nächster Schritt:
  A001-A/B (Rate messen), dann LfoNSpeed-Hz-Brücke einbauen.
- Messmethodik (INIT → Parameter isolieren → Readback-verifiziert setzen →
  durchmessen → Ankertabelle) ist jetzt in `CALIBRATE.md` formalisiert.
- Wichtige Messtechnik-Lehren: QUIR-Shell liefert direkt nach `init-patch`
  Speicher-Müll (Basis-Anwendung muss per Readback verifiziert werden —
  sonst bleiben nie nachgesendete Matrix-Zeilen tot); Heterodyn-Fenster
  60 ms (24 ms ließ die 2. Harmonische als Scheinrate durch).

### A001 „LFO übertrieben" — echte Ursache ist die fehlende Schwebung (2026-11-26)

- A/B mit FX-off-Isolation: Die dominante Bewegung des Blofeld-A001 ist
  **kein LFO, sondern die Schwebung** der beiden verstimmten Sägezähne
  (±4,8 Cent → 1,45 Hz bei C4, 2,9 Hz bei C5 — Rate skaliert mit der
  Tonhöhe, exakt messbestätigt). Der echte LFO läuft auf **beiden** Geräten
  bei ~4,3 Hz → Speed- und Depth-Abbildung sind für A001 korrekt.
- Der Iridium hat die Schwebung verloren: `OscNWaveformSpread` =
  0,25/0,356/0,38 sind **Template-Werte** (identisch in jedem konvertierten
  Sound) — jeder Oszillator wird zum 4-Stimmen-Spread-Cluster, die ±4,8-
  Cent-Verstimmung ertrinkt darin. Übrig bleibt der kahle 4,35-Hz-LFO,
  den das Ohr als „übertrieben" wahrnimmt.
- Zusätzlich: LFO→F1-Cutoff (raw 103) wobbelt auf dem IR mit 9,6 dB
  Helligkeit, auf dem BF ~0 dB — die Cutoff-Mod-Tiefe ist unkalibriert.
- FX: nur Typen, keine Parameter konvertiert (A001-Chorus → IR-Standard).
- **Lehre:** „Zu viel LFO" kann auch „zu wenig von allem anderen" heißen.
  Erst modulierende Quellen im Spektrum trennen (Rate ∝ f0 = Schwebung,
  Rate konstant = LFO/FX), dann dosieren.

### Filter-Env-Amount trägt das Sustain auf dem Iridium nicht (A10, 2026-11-27)

- `Filter1EnvAmount` (pid 2102) verschiebt auf dem Iridium die **gehaltene
  Cutoff-Position nicht** — flach über 0,5–1,0, sowohl im INIT-Aufbau als
  auch auf A001 (Sustain 1.0 bestätigt zurückgelesen). Der Blofeld öffnet
  dagegen dramatisch (Centroid 495 → 2594 Hz bei raw 64 → 96+).
- **A001-Kernbefund:** BF sustainet mit komplett offenem Filter (2593 Hz),
  der konvertierte IR hängt bei ~1040 Hz — der Filter bleibt halb
  geschlossen. Das ist die eigentliche Ursache für den zu dunklen,
  „wobbelnden“ Konvertierteindruck (zusammen mit der verlorenen Schwebung,
  die der Spread-Fix 0.6.8 zurückbringt).
- Der Panel-Knopf wirkt hörbar (Nutzer) — vermutlich auf die Attack-/Decay-
  Transiente, nicht auf die Sustain-Position.
- Unter 0,5 verhält sich der Parameter invertiert/chaotisch (0,3/0,0 →
  heller statt dunkler) — unverstanden, erstmal außerhalb der Abbildung.
- **A11 als Nachfolger des „bipolar vs. norm“-Streits:** Die Sustain-
  Verschiebung muss in den statischen `Filter1CutOff` gefaltet werden
  (`shift_semi(raw) × sustain`), EnvAmount bleibt für die Transiente.
  Damit ist der 0.6.5-Ohrbefund neu eingeordnet: er betraf die Transiente,
  die Sustain-Position wurde nie modelliert.
- A9 (Cutoff-Mod): Mapping im Hauptbereich (≤ raw 103) bestätigt korrekt
  (beide Geräte inert), tiefe Amounts (≥ 112, ~20 Sounds) unterschreiten
  auf dem IR massiv → A9b offen.
