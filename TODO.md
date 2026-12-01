# TODO — Release 0.7.0: Arpeggiator-Umsetzung (Blofeld → Iridium)

**Stand:** 2026-12-01 · **Quelle:** `docs/research/ARPEGGIATOR-DESIGN-2026-11-28.md`
(Design mit verifizierter Quellenbasis: alle Iridium-Keys gegen `dumps/00000-.qpat`
geladen, alle Blofeld-Indizes gegen SysEx-Spec §3.1 geprüft) · **Version:** aktuell
0.6.7 (`bloridium/version.py`), Ziel 0.7.0 = Arp-Release · **Start:** nach Merge der
Param-Survey-Kampagne (Branch `param-survey`) — während der Kampagne keine
`qpat_map.py`-Änderungen (Kampagnen-Regel). **Erledigt 2026-12-01:** Kampagne per
FF in `main` gemerged; Phase 1 implementiert (v0.7.0).

**Namensraum-Hinweis:** Die Mess-IDs hier (M1–M9, M-length, M-steps) sind die des
Design-Docs. Zur Vermeidung von Kollisionen mit den Param-Survey-Zeilen M1–M8 in
Journal/Commits als **ARP-M*** führen.

Kernbefunde des Designs (Kontext für alle Punkte):

- Der Blofeld-Arp ist **per Sound** (SDATA 311–358, 30 Bytes, bereits geparst); der
  Iridium-Arp ist **Patch-Scope** — passt zur Template-Override-Architektur. Heute
  landen alle Arp-Keys in `unmapped` (`qpat_map.py` 1113–1114).
- **Stale-v8-Template-Enums:** das Produktionstemplate trägt `PlayerMode=0` (zur
  Laufzeit `Off`, nicht `Arp`) und `ArpStepLength=4` (nicht 1/16; runtime 1/16 = 10).
  Deshalb muss **jeder** Arp-Key bei **jeder** Konvertierung explizit geschrieben
  werden (P4, wie die P0-1-Matrix-Neutralisierung) — auch bei arp-losen Sounds.
- Das Template schreibt `TimeSync=0 'Internal'` in jeden konvertierten Patch, obwohl
  das Rig am MIDI-Clock hängt (Kampagnen-Befund, Q4 — siehe Abschnitt 5).
- Der Iridium hat **keine User-Patterns** (31 ROM-Patterns); die 32 Step-Bytes des
  Blofeld sind strukturell nicht übertragbar → eine grouped unmapped-Note.

## 1. Parser-Voraussetzungen (`bloridium/blofeld_dump.py`, R1–R5 aus dem Design)

- [ ] **R1** `ARP_LENGTHS`-Wertetabelle für `Arpeggiator Length` (SDATA 315, 0..43):
      Hypothese 43 Clock-Notenwerte + Legato bei 43 (Q1) — **erst nach ARP-M-length**;
      bis dahin roh weitergeben und im Mapping als TODO markieren.
- [ ] **R2** Enum-Labels für Mode/Direction/Ptn Reset (Kosmetik; macht `unmapped`
      lesbar).
- [ ] **R3** Step-Bitfield-Decoder `sss/g/aaa` (327–342) und `lll/ttt` (343–358);
      Layouts sind Hypothesen (Q6) — **erst nach ARP-M-steps** verifizieren.
- [ ] **R4** `Arpeggiator Tempo` raw→BPM (40..300, Kurve unbestätigt) — **erst nach
      ARP-M7**.
- [ ] **R5** Convenience-Flag „Arp aktiviert" (Mode != 0) — trivial, mit Phase 1.

## 2. Konverter Phase 1 — ohne Gerätemessungen implementierbar

Plug-Punkt: `qpat_map.py` 1113–1114 → neue Helper-Funktion
`arp_overrides(p, sdata) -> (overrides, unmapped)`, eingebunden in
`blofeld_to_qpat_params()`.

- [x] **Enable-Block** (SDATA 311 → `ArpOn`/`PlayerMode`/`Latch`): off→(0, 1, 0);
      on→(1, 1, 0); One Shot→on + unmapped-Note; Hold→(1, 1, 1). `PlayerMode=1 'Arp'`
      immer schreiben (P4).
- [x] **Skalare:** `ArpAlgo` (Up→0, Down→1, Alt Up→2 `Up^Down`, Alt Down→4 `DownvUp`;
      ARP-M5 klärt 2/4 vs 3/5), `ArpOct` (Identität, Clamp `min(raw, 3)`, 5..10
      Oktaven → 4 + Note), `ArpSortOrder` (Identität 0..5), `ArpVeloMode` (Identität
      0..2; fix 32/64/100/127 → unmapped-Note).
- [x] **Rate:** `ArpStepLength` über Clock-Notenwert-Brücke; exakt für verifizierte
      Indizes (1/8→7, 1/16→10), sonst nächst-verifizierter Anker + Note (bis
      ARP-M1/M3 die Tabelle füllen); Bereichs-Clamps (1/96, Multi-Bar) + Note.
- [x] **Gate:** Phase 1 schreibt **nichts** (Template-Wert bleibt) + eine Note
      `Arpeggiator Length raw N (gate curve uncalibrated, ARP-M4)`.
- [x] **Pattern/Reset:** `ArpPattern` off→0 (`'1'`), alles andere → 0 + Note (Bridge
      nach ARP-M6); `ArpReset` aus Ptn Reset + Ptn Length (off→0; on→raw 1..15 =
      Limit 2..16; Ptn Length 1 → 0 + Note).
- [x] **Swing:** `ArpSwing = 0.5` immer (Timing Factor nicht übertragbar); Note, wenn
      raw ≠ 0.
- [x] **Degradations-Regeln:** eine spezifische Zeile pro nicht mappbarem *Wert*
      (nicht Parameter); die 32 Step-Bytes → **eine** grouped Note, nur wenn
      nicht-default oder Arp an (unmapped-Log signalkräftig halten — A043 hat heute
      schon 60 Einträge, der Arp darf keine 30+ Rauschzeilen pro Sound addieren).
- [x] **Tests (TDD):** Enable-Block je Mode; Skalar-Brücken; Clamp-Fälle; P4 (alle
      Keys geschrieben, auch arp-off); unmapped-Noten-Format; grouped Note bei
      arp-off/default-steps **nicht**.
- [x] **Akzeptanz Phase 1:** Suite grün; ein arp-tragender Bank-A-Sound (7/128 mit
      Mode ≠ 0) konvertieren; Arp-Keys am Gerät per Readback verifizieren;
      ARP-M2-Check (läuft der Arp nach Patch-Load ohne Arp|Seq/Play?).
      **Stand 2026-12-01:** Suite grün (511 passed); Geräte-Readback/ARP-M2 offen in §3.

## 3. Messungen (Session 5, nach Kampagne)

Methode wie `CALIBRATE.md` §1: INIT-Isolation (Blofeld `dumps/banks/A/A066.bin`,
Iridium QUIR `init-patch`), readback-verifizierte Sets, eine Bedingung pro Gerät,
nur physikalische Größen. Arp-spezifische Schätzer: Inter-Onset-Intervalle und
Note-Dauern aus der Hüllkurve; wo MIDI-Routing ok ist, exakte Notenfolgen über den
Arp-MIDI-Out mitschneiden (Blofeld Ctrl Send / Iridium `ArpSeqToMidiOut=1`).

Priorität aus dem Design: **ARP-M1 → ARP-M2 → ARP-M8** (reiner State-Readback,
billig, entblocken Phase 1), dann ARP-M3/M4 (Kalibrierkurven), dann ARP-M5/M6/M6b
(Brücken), ARP-M7/M9 (optional).

- [ ] **ARP-M1** Iridium-Arp-Runtime-Enums: volle `ArpStepLength`-Liste (Q2),
      `ArpVeloMode` 1/2 (Q7), `ArpAlgo` 1/5, `ArpOct`-Maximum (Q8), `PlayerMode` 3/4
      (Q12), `ArpReset`=1, `Latch`, `ArpOn`-Displays — QUIR set-param + Readback,
      kein Audio.
- [ ] **ARP-M2** `ArpOn`-Load-Semantik: läuft der Arp nach Patch-Load ohne
      Arp|Seq/Play? (Q10, P2) — nach Geräteneustart wiederholen.
- [ ] **ARP-M3** Step-Rate-Identitätsraster: Blofeld Clock (1/16, 1/8, 1/8T, 1/16., …)
      × Iridium `ArpStepLength` (alle Indizes), 3-Noten-Akkord, IOI in Sekunden →
      Notenwert je Runtime-Index (mit ARP-M1 → volle Brückentabelle).
- [ ] **ARP-M4** Gate/Duty-Cycle-Kalibrierung: Blofeld Length × Clock (inkl. Legato)
      → Note-Dauern aus der Hüllkurve; Iridium `ArpGate`-Sweep bei fester Rate,
      gleicher Schätzer; Anker `gate_beats = f(ArpGate)`; Legato→1.0 und die
      ≥1.0/Overlap-Grenze verifizieren.
- [ ] **ARP-M5** Richtungsvarianten: Blofeld Up/Down/Alt Up/Alt Down vs `ArpAlgo`
      0..6 (MIDI-Capture oder per-Note-FFT) — wiederholt Blofeld „Alt" die
      Grenznote? → 2/4 vs 3/5 (Q5).
- [ ] **ARP-M6** ROM-Pattern-Bridge: alle 15 Blofeld- und 31 Iridium-Patterns als
      Event-Grids (Onset-Zeiten, Gate, Velo) aufnehmen; Distanzmetrik über die
      Grids (z. B. Onset-Slot-F1 + Gate-MSE); Tabelle
      `BLOFELD_ARP_PATTERN_TO_IRIDIUM` (15 Einträge, argmin) mit
      Qualitätsschwelle, darunter Fallback `'1'` + Note.
- [ ] **ARP-M6b** `ArpReset`-Semantik: zählt der Iridium Noten oder Steps? (Q11;
      Muster mit Pausen + `ArpReset=N` gegen Blofeld Ptn Reset on/off × Ptn Length).
- [ ] **ARP-M7** `TimeBpm`-Skala (×456 vs ×380, Q3; ein Ankerpaar genügt) +
      Blofeld-Tempo-Kurve raw→BPM (SNDP-Sweep, Panel-Display ablesen).
- [ ] **ARP-M8** Global-State-Nebeneffekte des Patch-Loads: überschreibt ein
      qpat-Load device-globales Tempo/Clock (`TimeBpm`/`TimeSync`) — und
      `MultiArpMode`? (Q4; Kampagnen-State-Hygiene).
- [ ] **ARP-M9** Hold/Latch-Vergleich (Re-Trigger, Note-Off-Verhalten) +
      One-Shot-Fallback-Fazit (Ohr).
- [ ] **ARP-M-length** Blofeld-Length-Tabelle: Length über das Panel-Range setzen,
      SNDR dumpen, raw↔Display korrelieren (Q1; R1-Voraussetzung).
- [ ] **ARP-M-steps** Step-Bitfield-Kodierungen: Step/Accent/Glide/Timing/Length am
      Panel setzen, dumpen, Bits dekodieren (Q6; R3-Voraussetzung).
- [ ] **Q9 (optional)** Overlap-Byte-Survey: reserved 313/321/324/325 per
      SNDP-Schreibtest + SNDR-Readback.

## 4. Konverter Phase 2 — nach den Messungen

- [ ] Volle `ArpStepLength`-Brücke (ARP-M1/M3) ersetzt den nächsten-Anker-Fallback.
- [ ] `ArpGate`-Duty-Cycle-Brücke (ARP-M4 + R1): `gate = Length_beats / Clock_beats`,
      Legato→1.0, Clamp 0..1.
- [ ] `ArpAlgo`-Endgültigung (ARP-M5): 2/4 vs 3/5.
- [ ] ROM-Pattern-Bridge `BLOFELD_ARP_PATTERN_TO_IRIDIUM` (ARP-M6) inkl. Schwelle;
      User-Pattern-Best-Fit gegen die 31 ROM-Patterns.
- [ ] `ArpReset`-Semantik-Fix (ARP-M6b); `Latch`/One-Shot-Verhalten (ARP-M9).
- [ ] `TimeBpm`-Opt-in (ARP-M7/M8) — erst nach User-Entscheid (Abschnitt 5).

## 5. Offene User-Entscheidungen (Policy)

- [ ] **TimeSync-Template-Politik (Q4):** das Produktionstemplate schreibt
      `TimeSync=0 'Internal'` in jeden konvertierten Patch; der Rig-Export zeigt
      `1 'MIDI Clock'`. Hardware-agnostischer Default gesucht (Optionen: TimeSync
      nie anfassen / neutralisieren / konfigurierbar). Hängt vom ARP-M8-Befund ab
      (überschreibt ein Patch-Load die Globalwerte überhaupt?).
- [ ] **TimeBpm-Opt-in (Gap 6.8):** soll der Konverter das per-Sound-Blofeld-Tempo
      in das device-globale `TimeBpm` schreiben (Side-Effect!)? Nie / nur wenn Arp
      an / Opt-in-Flag — erst nach ARP-M7 (Skala) + ARP-M8 (Side-Effect) entscheiden.
- [ ] **One-Shot-Fallback:** „an (kontinuierlich)" + unmapped-Note als Fazit
      bestätigen oder verwerfen (ARP-M9).

## 6. Doku, Skill, Release

- [x] `docs/MAPPING-MASTER.md` Arp-Zeilen (heute alle ❌) je Phase aktualisieren
      (✅/🟡/⚠️/❌ + Kalibrierklasse wie im Design §4).
- [ ] `CALIBRATE.md`: gemessene Arp-Kalibrierungen aus ARP-M1–M9 eintragen (Klasse
      „measured" mit Datum/Session).
- [ ] `docs/FINDINGS.md`: Rig-Fakten aus den Arp-Messungen (z. B. Auto-Run-Verhalten,
      Patch-Load-Nebeneffekte).
- [x] **bloridium-Skill** aktualisieren (CLAUDE.md-Regel: Code-Verbesserung ⇒ Skill
      korrigieren).
- [x] `bloridium/version.py` → 0.7.0; `FIXES_HISTORY.md`-Eintrag.
- [x] Webapp: `unmapped`-Zähler prüfen — die grouped Arp-Note darf die
      „not in MIDI map"-Statistik nicht sprengen.
