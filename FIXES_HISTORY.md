# Fixes History (review 2026-11-20)

Outcome of a code review of `64c73e3`. Fixes live on branch `fix/review-notes`.
Legend: ✅ done · 🟡 partly done · ⬜ open · 🖥 to do on the measurement machine (Mac + synths)

Test baseline on Linux without private data: 200 passed / 46 failed / 17 errors.
All remaining failures come from the missing `dumps/` and `recordings/` data. The full
suite is run on the measurement machine (item 11).

## Release 0.7.8 (2026-12-06) — Filter-N-Mod-Tiefenskala + LFO-Speed-Anker (A001/A002)

**Nutzer-Befunde nach dem 0.7.7-Import (Slots 300/301, `scripts/ab_slots_followup.py`):**

- **E001 @ 200:** „OK jetzt" — die einheitliche 1/4-Viertelung des Modwheels
  ist vom Ohr bestätigt.
- **A001/A002 @ 300/301:** Hardwired `Filter N Mod`-Zeilen mit Nicht-Wheel-
  Quellen (LFO 1 raw 103 bei beiden, Velocity raw 107 in A001) standen mit
  VOLLEM `amt_bipolar` im Iridium (Display +76,4 %) — Nutzer-Ohr: „extrem zu
  stark, eher 8 % maximal". Der Blofeld-F-mod-Cutoff-Bereich ist ~10× kleiner
  als der Iridium-Matrix-Cutoff-Bereich → `FILTER_MOD_AMOUNT_SCALE = 0.105`
  für Nicht-Wheel-Quellen (raw 103 → +8,0 %, raw 107 → +8,8 % Display).
  Wheel-Quellen behalten die 1/4 (E003 raw 111 war gemessener Match; A001/
  A002 row 21 sind LFO-Quellen).
- **LFO-Speed-Tabelle (T6):** Drei neue Device-vs-Blofeld-Anker am vollen
  Sound (Vibrato-Sonde über die LFO×MW-Zeilen): raw 50 → bf 5,29 Hz (E002;
  alt 0.467 → irr 4,70 = −11 %), raw 58 → bf 9,63 Hz (A001; alt 0.535 → irr
  8,14 = −16 %), raw 35 → bf ~1,6 Hz (A002; Alt-Interpolation ~+18 % zu
  schnell — deckt sich mit Q1s raw-36-Notiz). Anker (35, 0.334), (50, 0.481),
  (58, 0.555), (60, 0.574); die LfoNSpeed-Achse ist log-linear (~8,1 ln-Hz
  pro Parametereinheit).
- **Methodik:** A001s vermeintliche „1,29 Hz"-Blofeld-LFO-Rate war ein
  Detune-Beat-Artefakt der Zentroid-Trajektorie — die Vibrato-Sonde (bf-Wheel
  auf, Pitch-Trajektorie) ist der saubere LFO-Ratenmesser. Parser-Label
  „N bars" ist die CLOCKED-Anzeige (LFO_CLOCKS-Tabelle): „24 bars" = raw 58,
  „128 bars" = raw 35 — nicht mit dem freien Speed-Byte verwechseln.
- **Offen (Queue Q8):** Random (Blofeld) vs S&H (Iridium): Nutzer-Erfahrung,
  dass S&H für den Blofeld-Random-Charakter deutlich höher getaktet werden
  muss — für A002 (raw 35, ~1,6 Hz) stimmen die Raten laut Messung ungefähr;
  der Charakter (geglätteter Random-Walk vs. harte S&H-Stufen) braucht eine
  eigene Sonde. Filter-N-FM-Zeilen und Nicht-Wheel-Matrix-Cutoff-Zeilen
  tragen die 0.105 noch nicht (kein Anker).
- Tests: `test_filter_mod_scale_a001_a002_ear_2026_12_06` (+8,0 %/+8,8 %
  Display, E003-Wheel-Regression), `test_lfo_speed_anchors_2026_12_06`,
  Survey-Anker-Test aktualisiert, E050-Hardwired-Asserts auf die Skala
  umgezogen; Suite 529 passed.

## Release 0.7.7 (2026-12-06) — Wheel-Zeilen zurück auf einheitlich 1/4 (Ohr-Urteil)

**Befund nach dem don_solaris_v5-Import:** Die 1/16-Skalierung der Wheel→Cutoff-
Matrix-Zeilen (0.7.6) war fürs Ohr **fast unhörbar**. Ursache: die 1/16 war über
die RELATIVE Zentroid-Änderung kalibriert (irr −28 % ≈ bf −22 %), aber die
Wahrnehmung folgt dem Oberton-Energieverlust: bf verliert bei vollem Rad
−2.4 dB RMS, der Iridium bei 1/16 nur −0.2 dB — von dunklerer Basis aus
(irr-Zentroid-Basis 465 vs bf 568 Hz). Die Nutzer-Entscheidung steht: **1/4**
(wie die ursprüngliche 0.7.3-Viertelung und die Nutzer-Schätzung „Modulation
auf 1/4 des Effekts"): E001 raw 18 → 0.3886 = −22.3 % display, RMS −2.0 dB ≈ bf.
Das „zu schnell"-Urteil von 0.7.4 galt dem Stale-Full-Build (dev −0.44, −13 dB);
1/4 war bislang nie vom Ohr getestet. Nachmessung der Kandidaten: 1/8 −0.6 dB,
3/16 −1.8 dB (live angehört), 1/4 −2.0 dB ≈ bf −2.4 dB.

- Umsetzung: `WHEEL_SRC_CUTOFF_SCALE`/`WHEEL_CUTOFF_DSTS` und das `matrix_row`-
  Flag entfernt — alle Wheel-Zeilen (Matrix und Hardwired, alle Ziele außer
  Warp) wieder einheitlich `WHEEL_SRC_AMOUNT_SCALE = 0.25`. Die 0.7.6-E002/E003-
  Produktform (Wheel-0-Gatter, `modwheel_product_ca`, neutrale Zeilen CA 0.5)
  bleibt unverändert (gemessen + slot-validiert).
- Tests: E001-Block und E050-DF-Assert zurück auf 1/4; Suite 525 passed.
- Lehre für die Kalibrier-Methodik: bei Filter-Zielen ist der RMS-/Oberton-
  Verlust das percetive Maß, nicht die relative Zentroid-Änderung — dunklere
  Iridium-Basis lässt relative Zentroid-Matches zu schwach erscheinen.

## Release 0.7.6 (2026-12-06) — Wheel-Skalierung nach A/B am vollen Sound

**A/B-Session `scripts/ab_e001_e003.py` (+ `_report.py`, 39 Takes, log
`recordings/ab_e001_e003/`):** E001–E003 frisch konvertiert, Blofeld-Dump im
Edit-Buffer vs Iridium init-patch + voller Override-State per QUIR, Modwheel
0/50/100 %, robuste Sustain-Estimatoren (Median-Fenster-Zentroid +
bandbegrenzte Trajektorien-FFT; die 50-ms-Snapshots der V0-Messungen waren
rauschbedingt unbrauchbar — bf-Streuung ±30 % bei identischem Patch).

- **Methodik-Befund:** Der Blofeld-Patch-Load **resettet die Controller** —
  das Wheel muss NACH dem SNDD-Load gesendet werden (V0-Läufe maßen die
  Blofeld-Seite flach/tot, inkl. E003 Filter-1-Mod raw 111). Außerdem braucht
  die QUIR-Shell nach ~120 set-params Settle-Zeit, bevor der erste find-pid
  Chunk verlässlich antwortet (`apply_full`: Settle + gezielte Re-Sends).
- **E001 „Prophet Brass" (Filter schließt zu schnell):** bf-Zentroid bei
  vollem Rad −22 %, Iridium bei 0.7.5-Viertelung (0.3886) −64 %, bei 1/16
  (0.4722) −28 % → **Wheel→Cutoff aus der Blofeld-MOD-MATRIX: 1/16 der
  Raw-Abweichung** (`WHEEL_SRC_CUTOFF_SCALE`, nur Matrix-Zeilen, dst
  Filter1/2 Cutoff + DF Amount). Die 0.7.3-Viertelung blieb für die
  Hardwired-Zeilen: **E003 raw 111 ist bei 1/4 ein Match** (bf 427→1537 Hz
  vs irr 320→1343) — der Blofeld matrix-cutoff-Zielbereich ist viel kleiner
  als der Hardwired-Bereich, deshalb Skalierung nach Zeilen-Quelle.
- **E002 „JP Wannabe" (Vibrato zu deutlich):** Drei Probleme der 0.7.3-Form
  `A=amt_bipolar(raw), CA=0.375`: (a) der Amount-Restterm erzeugt bei Wheel 0
  ein konstantes Vibrato (+0.29 semi; bf: 0), (b) CA 0.375 ist ~3× zu tief,
  (c) die neutrale OscPitch-Zeile (raw 64) mit CA 0.375 macht Phantom-Vibrato.
  **Neu: LFO×{MW, Pressure}-Zeilen = Produkt-Form** `A=0.5` (bf-Gatter bei
  Wheel 0) + `CA=modwheel_product_ca(raw)` (Skal 1.0; CA-Sweep {0.440, 0.455,
  0.464}: bf-Tiefe 0.25/0.32 semi bei w64/127 wird bei CA≈0.445–0.455
  getroffen; raw 82 → 0.4488). Neutrale Raws → CA exakt 0.5 = Zeile aus.
- **E003-Phantom bestätigt:** neutrale OscPitch-Zeile mit CA 0.375 → 1.25
  semi Vibrato bei vollem Rad (bf: 0.13 = Rauschen); mit CA 0.5 → 0.15 =
  Blofeld-Niveau. Von der Produkt-Form mit abgedeckt.
- Umsetzung: `_resolve_mod_source` markiert LFO×MW/-Press (direkt und über
  Modifier op „\*") als `"mw"`; `mrow_resolved` dispatcht product/mw/normal
  an allen 7 Emit-Stellen; `mrow(matrix_row=)` unterscheidet Matrix- vs
  Hardwired-Ursprung für die Cutoff-Skala. `MATRIX_CTRL_AMOUNT` bleibt als
  Fallback, wird aber von keinem Zeilentyp mehr erreicht.
- Offen (Ohr-Verifikation nach Import): E002-CA — der Tracker unterschätzt
  am vollen Sound oberhalb ~0.3 semi; Alternativ-Kandidat war 0.464
  (part-b-Modell, am vollen Sound zu tief gemessen). E002-LFO1-Rate −11 %
  (4.70 vs 5.29 Hz, Q1). Wheel→Pitch weiterhin 1/4 (Q2 offen).
- Tests: `test_wheel_scaling_e001_e002_e003_ab_2026_12_06` (1/16 + Produkt-
  Form + Hardwired-Regression + neutrale Zeile), Resolver-Unit auf `"mw"`,
  A006/A043/E050-Tests auf die neue Form umgezogen; Suite 525 passed
  (test_webapp skipped: flask fehlt in der Mess-Venv).

**End-to-End-Bestätigung nach Import (don_solaris_v5 → Slots 200–202,
`scripts/ab_slots_e001_e003.py`, 9 Takes aus den Slots vs Blofeld-Dumps):**

- Readback: alle Diskriminatoren matchen (MatrixAmount1 0.472 / CA 0.449 /
  neutrale 0.5 usw.). Einzige Ausnahme `MainVolume`: device 0.711 vs Paket
  0.649/0.543 — **der OS4-Loader verwirft die MainVolume-Param-ID** (0.711
  stand in allen früheren Slots unverändert; Firmware-Befund, konverter-
  seitig korrekt). Erste verify_slots-Runde direkt nach dem Import las
  device=None über alle Keys — die QUIR-Shell braucht nach dem Import erst
  einen Drain/Neustart der Verbindung.
- E001: bf-Zentroid 552→401 Hz bei vollem Rad vs irr 476→392 — bei vollem
  Rad 2 % auseinander (vorher irr −64 % statt bf −22 %). RMS-Verläufe
  parallel.
- E002: Wheel-0-Gatter sauber (irr 0.095 semi = bf 0.095 = Rauschboden;
  vorher irr 0.29 konstant), volles Rad 0.339 vs bf 0.314 (+8 %). Bei
  halbem Rad irr 0.149 vs bf 0.252 — die IRR-Ctrl-Kurve ist linearer als
  die sättigende bf-Produktkurve (Formunterschied, kein Skalierungsfehler).
- E003: Phantom-Vibrato bei vollem Rad bestätigt tot (irr 0.098 vs bf
  0.099 semi); relative Filteröffnung identisch (+252 % beide Geräte);
  irr Basis klanglich dunkler (Zentroid 294 vs 440 bei Wheel 0) —
  Basis-Charakteristik (Osc/Filter-Base-Mapping), nicht Wheel-Skalierung.

## Release 0.7.5 (2026-12-06) — Modifier-Produkte als exakte Matrix-Ctrl-Zeilen

**Empirische Bestätigung 0.7.3/0.4 (Session `confirm_073_074.py`, Init-Methode,
`docs/research/CONFIRM-073-074-2026-12-06.md`):**

- **Upload-Befund (Part g):** Die Iridium-Slots 200/201 halten den **pre-0.7.3-Build**
  (Slot 200: `MatrixAmount1=0.054` ungeviertelt statt 0.3886; Slot 201:
  `MatrixControlAmount1=0.25` statt 0.375). Code, SD-Paket (`don_solaris_v3`/`rf700`,
  byte-identisch mit HEAD) und Konverter sind korrekt — der letzte Import hat die
  Slots nicht aktualisiert. **Aktion: don_solaris_v3 erneut importieren.**
- 0.7.4 LFO-Byte-Split bestätigt: Sync=1 tempo-synced nicht mehr; raw 40 →
  2.406 Hz = Blofeld 2.406 Hz (raw 36 +11 % → T6-Zusatzanker nötig); das 0.7.3-
  Verhalten (eingefrorene 512/384-Beat-LFOs) reproduziert.
- 0.7.3 Wheel-Viertelung: für Cutoff-Ziele gerechtfertigt (E001-Anker), für
  **Pitch-Ziele ~20× zu schwach** (raw 90: bf +149 cent vs irr +7) — pro Ziel
  offen (Fix-Queue). Ctrl-Zeilen (E002-Form) sind ~3× zu tief + haben bei
  geschlossenem Rad ein konstantes Vibrato (Blofeld: keins) — Formel
  Amount=0.5 + Tiefe im CA ist der saubere Weg (Fix-Queue mit Ankern).
- **Matrix-Ctrl-Semantik (Parts e/f):** total = Amount + (CA−0.5)×Ctrl in
  MatrixAmount-Einheiten; Src=LFO1 × Ctrl=LFO2 erzeugt das **exakte Produkt**
  (Seitenbandpaar f1±f2 wie der Blofeld-Modifier). CA benötigt ~6× die
  Abweichung von amt_bipolar() für gleiche Tiefe (Anker raw 77 → CA≈0.57).

**E048-Fix:** Modifier A×B (op „\*") mit als Controller darstellbarem B →
Produkt-Zeile `Src=A, Ctrl=B, MatrixAmount=0.5 (neutral), ControlAmount=
modifier_product_ca(row raw)` (Gain 6, clamp 0/1; tiefe Raws sättigen bei ±100 %).
Sonstige Ops (−, AND, OR, XOR, MAX, min) → **Fallback Quelle A** (Nutzer-Entscheidung;
AND/OR/XOR quantisieren laut Handbuch A gegen die Konstante — A allein ist die
kontinuierliche Näherung), mit `Approx:`-Notiz im unmapped-Report (Webapp zählt sie
nicht als Lücke). LFO×{Mod Wheel, Pressure}-Modifier behalten die 0.7.3-Form.

- Umfang: 14 Sounds mit zuvor ungemappten Modifier-Zeilen (E048 Synthmania —
  O1/O2 waren stumm —, E052, E127, A004, A007, A016, A026, A028, A036, A061,
  A067, A078, A086, A091, A108, A120, A121); Velocity×MW (0.7.4 noch unmapped)
  ist jetzt als Produkt darstellbar.
- Tests: Resolver-Unit auf 4-Tupel + Produkt/Fallback-Fälle; E048-Integration
  (2 Produkt-Zeilen LFO1×LFO2 → Osc1/Osc2 Mix, CA 1.0, Amount 0.5);
  Velocity×MW jetzt Produkt; Suite 126 passed.

## Parameter-Survey-Kampagne (2026-11-28 → 2026-12-01, kein Converter-Change)

Messkampagne nach spec `docs/research/superpowers/specs/2026-11-28-param-survey-design.md`
(35 Zeilen, 4 Hardware-Sitzungen, Runner `scripts/param_survey.py`):
`CALIBRATE.md` §2 ist jetzt die Mastertabelle (Urteile + Provenance +
Fix-Session-Queue); Journal mit Sessions 0–4 und konsolidierten
Anchor-Vorschlägen: `docs/research/PARAM-SURVEY-2026-11-28.md`.
Bestätigt: F1/F2/T5/M4 (+ F8 Count). Kurven mit Ankern: F3/F5/F7/T3/T6/L1/L2/L3/
M1–M3/M5–M7/L8. Offen (Schätzer/Setup): F4/F6/T1/T2/T4/T7/T8/T9/L5/L6/L7, M8
(Pan-Polarität). Kaputt: L4 (DriveAmount skaliert nicht). Kein `qpat_map`-Change
(Kampagnen-Non-Goal) — deshalb kein Versionsbump; alle Fixes gehen in die
Fix-Session-Queue (`TODO_MEASURE.md` §0).

## Release 0.7.4 (2026-12-02) — LFO-Sync/Clocked-Byte-Trennung

**Befund (E005 @ Iridium-Slot 204):** Blofeld LFO1 = Sine 53, **clocked off** —
am Iridium kam aber **Sync On** an. Der Konverter las für den Iridium-Tempo-Sync
(`LfoNSync`) das **falsche SDATA-Byte**: Der Blofeld hat pro LFO ZWEI getrennte
Schalter (SysEx-Sound-Data, Blofeld-Handbuch S. LFO):

- **`LFO N Sync`** (SDATA 163/175/187) = „alle LFOs der Stimmen verhalten sich
  wie ein einziger" — EIN geteilter LFO für alle Stimmen (kein Tempo!).
- **`LFO N Clocked`** (SDATA 164/176/188) = Tempo-Sync; Speed wird zum
  Clock-Index (SysEx 4.6, Takte/Periode).

Fix in `qpat_map.py`:
- `Lfo{n}Sync` + `SyncRatio` ← **Clocked** (vorher Sync).
- Neu: `Lfo{n}Global` ← **Sync**: Sync=1 (geteilter LFO) → Iridium `Global`
  (1.0), Sync=0 (pro Stimme) → `Poly` (0.0) — Enum per Factory-Scan
  (1101× Poly/0.0, 99× Global/1.0). Zuvor wurde `LfoNGlobal` gar nicht
  geschrieben (Template-Default Poly für alles).
- Umfang: **103 LFOs** in E001-E100/A001-A100 standen fälschlich auf Iridium
  Tempo-Sync (alle Sync=1/Clocked=0, z. B. E005, A022, E004); **32** wirklich
  ge-clockte LFOs (z. B. E011.LFO3: Sync=1 UND Clocked=1 → Global + Sync On +
  SyncRatio 23) bleiben korrekt.
- **T8-Messung invalidiert:** Das Survey-Setup schrieb SDATA 163 statt 164 —
  der Blofeld lief im T8-Sweep nie ge-clockt (erklärt die nicht-monotonen
  Werte). Setup auf 164 korrigiert; T8 muss neu gemessen werden.
- Tests: E005 (Sync Off/Global/freie T6-Speed, kein SyncRatio), E011.LFO3
  (On/Global/Ratio 23), A022 umgestellt (vorher pinnte der Test den Bug),
  Survey-Anchors auf `Clocked` umgestellt; Suite 477 passed.

## Release 0.7.3 (2026-12-02) — Wheel-Rows geviertelt, Ctrl-Anteil −25 %

**Befund (Gerät, Slots 200/201):** E001 Mod1/2 (Wheel → F1/F2 Cutoff, raw 18)
standen bei **−89 %** — Ohr-Urteil: ~−22 % ist realistisch. E002 (201) Mod 1
(LFO1*MW → Pitch): der Ctrl-Anteil zeigte **−50 %**, obwohl 25 % gewünscht war.

- **`MatrixControlAmount` ist bipolar zentriert** (0.5 = 0 % Anzeige; Factory-
  qpats: Wheel-Ctrl-Cluster bei 0.54–0.73 = +8…+46 %, 276 Zeilen exakt 0.5 =
  reserviert/inaktiv, v15-Default 0.5). 0.7.1 schrieb 0.25 → Anzeige −50 %.
  Nutzer-Entscheidung: **0.375 = Anzeige −25 %** (für LFO×Wheel-Zeilen klanglich
  identisch mit +25 %, nur Phasenumkehr des LFO).
- **Wheel-SRC-Zeilen geviertelt** (`WHEEL_SRC_AMOUNT_SCALE` = 0.25, Abweichung
  vom 0.5-Zentrum): die M1-Kurve ist eine Constant→Pitch-Kalibrierung und
  überbläst Wheel-Rows ~4× (E001: raw 18 → −89 %, Ohr: −22 % = exakt geviertelt).
  Nutzer-Entscheidung: **alle** Wheel-Rows (Mod-Slots, hard-wired Filter
  N Mod/FM/Pan, Osc FM, Amp-Mod, Osc Pitch); WF-Warp-Ziele behalten die
  Warp-Skala (keine Doppelviertelung, Reihenfolge Warp vor Wheel).
  Umfang: ~240 Wheel-Slot-Rows + 33 hardwired Filter-Mod-Rows + 15 Ctrl-Rows;
  157 Sounds mit Osc-Pitch-Source LFO1*MW.
- Ctrl-Zeilen (Src = LFO x) werden NICHT geviertelt — das Rad steckt im
  Ctrl-Anteil, die Zeile trägt die LFO-Tiefe (E002: Amount bleibt +10 %).
- Hinweis: In der Optionstabelle wurde E003 (raw 111) fälschlich mit „+91 →
  +48 %" angegeben; korrekt ist **+90.9 → +22.7 %** (Viertelung der
  Anzeigeabweichung, konsistent mit dem E001-Anker).
- Tests: E001 −22.3 %, E002 Ctrl 0.375 + zwei Pitch-Ctrl-Rows (Mod-Slot +
  hardwired), E003 +22.7 %, Wheel→Warp nicht doppelt geviertelt;
  Suite 475 passed (5 Umgebungs-Fehler wie gehabt).
- **Offen:** Wheel→Cutoff-Kurve per Sweep kalibrieren (Faktor 0.25 ist ein
  Ohr-Anker bei raw 18; A9 war konfundiert); AT-Rows (After Touch als Quelle)
  haben keinen Anker und bleiben auf der M1-Kurve.

## Release 0.7.2 (2026-12-02) — DF-Env-Zeile: Amount des abgebildeten Filters

**Befund (E073 @ Iridium-Slot 272, serielle Schaltung):** Die Mod-Pfad-4-Zeile
`Filter1Env -> DF Amount` stand auf 0 % — der Konverter schrieb immer den
Env Amount von **Filter 1** in die Reihe (E073: F1 env raw 64 = neutral),
obwohl der DigiFormer in Serie **F2** abbildet (E073: F2 env raw 107,
Blofeld-Display +43). Der DF blieb zu -> "kein Sound", weil es den
voreingestellten Blofeld-Filter-Pfad am Iridium nicht gibt.

- **Fix:** Die DF-Env-Reihe trägt jetzt den Env Amount des Blofeld-Filters,
  den der DF abbildet — seriell: `Filter 2 Env Amount`, comb-first:
  `Filter 1 Env Amount` (`df_env_raw` in `blofeld_to_qpat_params`).
- **Skala (Ohr-Anker des Nutzers, 2026-12-02):** Blofeld +43 (raw 107)
  entspricht am Iridium einer Reihen-Anzeige von **+76 %** -> Amount 0.88.
  `df_env_amount()` = lineare Abweichung um das neutrale 64 -> 0.5 mit der
  Anker-Steigung (0.38/43 je raw-Schritt); +100 % ab raw ~121, unten Clamp 0.
- Bestehende serielle Sounds bleiben angetrieben (A001: F1=F2 env 100 -> +64 %,
  A008: 84 -> +35 %); neu korrekt: nur-F2-getriebene Sounds (E073-Klasse).
- Tests: `test_e073_serial_df_env_row_carries_f2_amount` pinnt 107 -> 0.88
  und comb-first (E050) auf F1-Amount; Suite 473 passed (die 5 bekannten
  Umgebungs-Fehler bleiben: PIL/rtmidi fehlen auf diesem Mac).

## Release 0.7.1 (2026-12-02) — A/B-Befunde E001/E050/E086

Systematische A/B-Befunde am Gerät (E001 @ Slot 200, E050 @ 249, E086 @ 285),
vom Nutzer nach Gehör eingegrenzt ("CTRL zu hoch, LFO-Stärke zu hoch,
OSC3-Level zu niedrig, Filter-Routing falsch"):

- **Matrix-Ctrl-Skalierung 100 % → 25 %** (`MATRIX_CTRL_AMOUNT`): jede vom
  Converter angelegte Ctrl-Zeile (LFOx*MW/Press-Produkte, Modifier-Produkte)
  stand auf "full" und modulierte am Iridium deutlich zu tief. Betrifft z. B.
  E050/E086 Osc-Pitch-Source LFO1*MW (Ctrl Wheel).
- **WF-Warp-Zeilen auf 24 %** (`WF_WARP_AMOUNT_SCALE` = 0.25, Abweichung vom
  0.5-Zentrum geviertelt): E001 LFO2 → WF1/WF2 Warp (PWM Amount 114, hard-wired
  PWM-Block) stand bei ±96 % und stimmt bei ±24 %. Gilt systematisch für alle
  WF{n}-Warp-Ziele (PWM-Block und PW/Wave-Mod-Slots); alle anderen Ziele
  behalten die volle amt_bipolar-Stärke. Spannung dokumentiert: M5 (Survey)
  misst die Warp-*Tiefe* an den Extremen 5,5–9× schwächer — die 24%-Regel ist
  das Ohr-Urteil über den Gesamtsound, nicht das Tiefen-Maß.
- **Comb-First-Routing**: Ist Blofeld Filter 1 ein Kammfilter (Comb+/Comb-),
  gibt es keinen Filter12Type-Pendant — der Kammfilter wandert jetzt in den
  DigiFormer VOR Filter 1 (Routing 'Former > Filter', 0.0), Filter 1 trägt den
  F2-Typ (E050: Notch12dB → 24dB BP), F2-Stufe 'Off', FilterLink 'Single'.
  Filter1-Cutoff/Reso/Env/Velo/Keytrack kommen dann von Blofeld F2; F1-Mod-
  ulationen (Mod-Slots, Filter 1 Mod/FM/Pan, F1-Env-Slot) zeigen auf
  DF Amount/Color/Pan, F2-Modulationen auf Filter1; die Balance ist invertiert
  (0 = alles F1 = Former-Eintritt 22). Zuvor: F1 als reine '24dB BP'-
  Approximation, DigiFormer ungenutzt ("Kammcharakter verloren", E050).
- **Noise-Level-Anhebung** (`noise_level_norm`, sqrt-Lift): E086 (alle OSC aus,
  Noise raw 15) lag bei OSC3 −37 dB und war hörbar zu leise ("aufdrehen = OK");
  E050 (Noise raw 25) bei −28 dB. Nutzer-Entscheidung "moderat anheben":
  raw 15 → 0.344, raw 25 → 0.444, raw 127 → 1.0. Ersetzbar durch eine
  A9-Ankerkurve, sobald der Noise-Level-Sweep steht (TODO_FIX A9).
- Tests: neu `test_e001_lfo2_wf_warp_amount_is_quarter_deviation`,
  `test_e050_comb_first_f1_comb_moves_to_former_before_filter`,
  `test_e086_noise_osc_level_lifted`; Noise-/Ctrl-/Warp-Pinnings aktualisiert.
  Suite auf diesem Mac: 472 passed, 1 skipped; 5 FAILED + 2 Sammel-Errors sind
  vorbestehende Umgebungs-Lücken (PIL/rtmidi/flask nicht installiert; auf dem
  unberührten HEAD identisch reproduziert). Auf der Messmaschine (alle Deps):
  wie 0.7.0 grün.
- **Offen / Folgepunkte:** (a) E001/E050/E086 neu konvertieren und am Gerät
  nachmessen; (b) M5-Spannung per Warp-Tiefen-Sweep auflösen; (c) Template-Leak
  `MatrixControlN`/`MatrixControlAmountN` in Zeilen OHNE Ctrl (z. B. Amp-Velo-
  Slot 3 erbt Control Velocity 0.43 aus dem v8-Template — apply_to_template
  neutralisiert nur Dst/OnOff) — vorbestehend, nicht Teil dieses Fixes.

## Release 0.7.0 (2026-12-01) — Arpeggiator Phase 1

- **Blofeld arpeggiator (SDATA 311..358) is now converted** (`qpat_map.arp_overrides`,
  TODO.md §2, design `docs/research/ARPEGGIATOR-DESIGN-2026-11-28.md`): enable block
  (Mode → ArpOn/PlayerMode/Latch; One Shot and Hold degrade with notes), Direction →
  ArpAlgo (0/1/2/4), Octave → ArpOct (clamped to 4 oct), Sort Order → ArpSortOrder
  (identity), Velocity → ArpVeloMode (identity 0..2, fixed velocities noted),
  Clock → ArpStepLength (verified 1/8→7, 1/16→10 exact; others nearest anchor + note),
  Ptn Reset/Length → ArpReset, Timing Factor → ArpSwing neutral 0.5. Pattern, 32 step
  bytes, gate (ArpGate) and tempo (TimeBpm) degrade to signal notes (one grouped note
  for the steps). A043: 199 overrides / 18 unmapped (was 176 / 60 bare arp names).
- **P4:** all arp enum keys are written on every conversion, even for arp-off sounds —
  the v8 template values are stale under the runtime enum (PlayerMode 0 reads 'Off').
- Webapp prognosis (`matching.py`): arp part now scores "mapped with N degradations"
  instead of a flat 0.1 when the arp is on.
- Tests: new `tests/test_arp_map.py` (16 tests). Full suite: 511 passed, 1 skipped.
- Param-survey campaign branch merged into main first (measurement-only, FF).
- **Pending on the measurement machine** (TODO.md §3, ARP-M1..M9): full runtime
  ArpStepLength table, ArpOn-load semantics, gate/duty-cycle bridge, ROM pattern
  bridge, TimeBpm scale/side effects — Phase 2 (§4) waits for those measurements.

**Survey anchor curves (fix queue TODO_MEASURE.md §0 items 1-7, from the param-survey
campaign 2026-11-28..12-01; anchors: CALIBRATE.md §2 / journal consolidated reference):**
- T6 LFO free speed: `lfo_speed_norm` anchors 20→0.247 … 60→0.552 (norm() was 2-4x too
  slow in Hz); >60 extrapolated, ≤20 clamped. Clocked LFOs unchanged (T8 open).
- L2 MainVolume: `main_volume_norm` (IR scale ~2x compressive): 32→0.338, 64→0.463,
  96→0.562, 127→0.649.
- T3 AmpEnv release: `amp_release_norm` 0→0.29, 32→0.31, 64→0.50, tail extrapolated
  (IR was ~2x too fast; 96/127 unmeasured). Filter/free env releases stay norm() (T4 open).
- F5 resonance: `blofeld_reso_norm` low-end boost anchors 0→0.263, 32→0.50, 64→0.717,
  plateau 0.72 from ~80; self-oscillation kept at raw ≥ 113 → 1.0.
- F7 unison detune: `unison_detune_norm` 0→0.10, 16→0.36, 32→0.54, 64→0.76, 127→1.0,
  shared by UnisonoDetune and OscNWaveformSpread (joint mapping).
- M1 matrix amounts: `amt_bipolar` is now the calibrated anchor curve (64→0.5,
  77→0.512, 90→0.614, 103→0.882, 116/127→1.0; lower side mirrored) instead of the
  linear /254 that compressed 3-10x. Covers M2 (104→~0.89); M7/M3/M5 ceilings
  documented (IR volume-mod saturates ~10.4 dB, warp 5.5-9x weaker at the extremes).
- L8 ReverbTime: `min(1.0, 1.3 * norm(raw))` (IR reverb decays ~30 % faster).
- Tests: `tests/test_survey_anchors.py` (38 tests) freeze every anchor point.
  Full suite: 549 passed, 1 skipped.

## Release 0.6.7 (2026-11-26)

- **Filter envelope amount reverted to `norm(raw)`** (undoes 0.6.5's
  `0.5 + 0.5*norm(raw)`). The A/B *score* preferred bipolar by +8.0, but by ear
  the filter envelope then opens far too much - the user judged the 0.6.4/0.6.5
  sound clearly better. The score rewards spectral brightness, not taste.
- **LFO decay fix stays** (0.6.6): live LFOs are an enrichment, even if the
  modulation is sometimes too strong (open point: LFO amount/speed scaling).
- Both packages re-converted: `transfer/don_solaris_v1` (E, 200-299) and
  `transfer/rf100_v6` (A, 300-399).

## Release 0.6.6 (2026-11-23)

- **All converted LFOs were silent:** the fade mapping wrote `LfoNAttack = 0`
  and `LfoNDecay = 0` for a neutral Blofeld LFO Fade. Measured on E090
  ("Soft Pulses", slot 289) with a clean `LFO2 -> Pitch` row at 1.81 Hz:
  `Lfo2Decay 0.0` -> flat pitch (spectral flux 0.37), `1.0` -> real vibrato
  (flux 1.01). Every factory/template qpat has `LfoNDecay = 1.0`.
  Fix: neutral/positive fade -> Decay 1.0 (no fade-out); a negative Blofeld
  fade (fade-out) is no longer modelled and is reported as unmapped instead of
  writing 0.0 (which silenced the LFO).
- `scripts/diag_lfo.py`: pitch-trajectory A/B for an LFO -> Pitch row.

## Release 0.6.5 (2026-11-22)

- **Filter envelope amount is bipolar:** `Filter1EnvAmount`/`Filter2EnvAmount`
  are mapped as `0.5 + 0.5*norm(raw)` instead of `norm(raw)`. The Iridium
  value 0.5 is neutral (factory qpats); the old mapping gave raw 86 only
  +0.18 of the range instead of +0.68, so the filter envelope barely moved
  (bank E outliers E072/E001/E015 too dark, E077/E078 too thin).
- **Validated by A/B (2026-11-23):** +8.0 mean over 5 sounds, all better
  (E015 +10.6, E089 +10.6, E072 +9.4, E077 +5.4, E001 +4.0).
- Still open (TODO_MEASURE): the same suspicion for `FilterNVeloAmount` /
  `AmpVeloAmount`.

## Release 0.6.4 (2026-11-22)

- **Poly/Mono allocation mapped:** Blofeld `Allocation/Unisono` bit 0 (1 = Mono)
  -> Iridium `PolyMonoMode` (0 Poly / 1 Mono, verified live via param-info 2870).
  The older note that the Iridium has no mono mode is wrong. 40 of the first
  100 AnalogVoltage sounds are mono; 14 of bank A.

## Release 0.6.3 (2026-11-22)

- **Envelope curves: Attack = RC, Decay/Release = Exp** (was all Lin). The Lin
  setting made releases audibly too long (Don Solaris user finding); it dated
  from before the time calibration.
- **Sync sounds:** a pitch modulation on a hard-synced oscillator now targets
  `WF2 Sync` instead of `Osc2 Pitch`. `Osc2WaveformSync` gets a moderate base
  amount `SYNC_AMOUNT = 0.25` (Iridium sync is continuous, 0..36 semitones),
  not 1.0. Ear-matched on Don Solaris E016 vs Iridium slot 215.
- **Filter drive:** a Blofeld `Filter 1 Drive > 0` on a 24 dB LP now selects
  `24dB sat. LP` instead of `24dB LP`; the separate FX1 Drive simulation is
  skipped for F1 (no double distortion). F2 drive still uses FX1 Drive.
- `MATRIX_DST` gains the runtime destinations `WF1/2/3 Sync` (19/50/81,
  verified with `param-info 2480`).

## Release 0.6.2 (2026-11-22)

- **Envelope attack/decay times calibrated:** `ENVELOPE_TIME_ANCHORS` +
  `envelope_time_norm()` in `qpat_map.py` replace the linear raw/127 mapping
  (attack was up to ~3x too slow). Applies to amp, filter and free envelopes.
- A/B on real sounds: A003 +4.7, A016 +4.7 (only attack/decay changed).
- Curves stay Lin (RC fits the shape better but the earlier user finding and
  the score A/B are not in its favour); release stays linear (not measured
  reliably).
- Re-converted to `transfer/rf100_v5` (SD `rf500`, slots 300-399).

## Release 0.6.1 (2026-11-22)

- **Fix:** the waveform template shipped `Osc2WaveformSemitone2 = 0` and
  `Osc3WaveformSemitone1 = 0` (= -12 semitones) and the converter never
  overrode them, so Osc 3 ran an octave low in every converted sound
  (CoarsePitch itself was correct). All four semitone slots of every
  oscillator are now neutral (12 = +0); test
  `test_waveform_semitone_slots_neutral`.
- **Measured effect** (only those slots changed): A020 30.3 -> 63.0,
  A023 40.2 -> 51.8, A024 38.2 -> 61.2.
- Re-converted to `transfer/rf100_v4` (slots 200-299).
  88/100 sounds have an audible Osc 3, so the v3 scores are too low for them.
- **Full v4 run:** 196/200 rows scored, mean **70.7** (v3 67.0, v2 51.1),
  +3.8 vs v3 with 53/98 better. Prognosis retrain on the v4 labels did not
  beat the mean (R² -0.234 / R²_cv 0.070) -> model stays v2.

## Release 0.6.0 (2026-11-22)

- **RF100 v3:** A001–A100 re-converted with the A1/A2/A3/A4/A7a and Glide fixes
  (`transfer/rf100_v3`, SD folder `rf300`, slots 200–299) and measured against
  the Blofeld from the stored slots: 200 rows, 197 scored, **mean 66.9**
  (v2: 51.1 on the same sounds), 73 of 99 sounds better.
- Version bump only — the converter output is unchanged since 0.5.3.
- **Prognosis model stays v2:** retrained on the v3 labels (n=99, MAE 9.32,
  R² −0.013 / R²_cv 0.075) it did not beat v2 (MAE 10.47, R² 0.064 / 0.132),
  so `models/prognose_rf.pkl` is unchanged.
- **Load trap found and fixed:** `load-patch 2:<dir>/<file>.qpat` is accepted
  but silently does nothing; only `load-patch <slot>` loads. The first v3 run
  was invalid and was discarded (`recordings/sim_log_v3_invalid_loadpath.jsonl`);
  the runner now verifies three edit-buffer parameters after every load.
- Open: A12 (`DigiFormerAmount`), weak cases A057/A020/A051, silent Blofeld
  channel on A050/A097.

## Scoring & prognosis

1. 🟡 **Similarity score saturated** (`bloridium/sim.py`). The v1 cosine on raw dB spectra
   rated saw vs. white noise at 99.3 and sine 220 Hz vs. 3000 Hz at 91.4, both "close".
   Details: `docs/FINDINGS.md` → "Similarity score saturation".
   - ✅ **Decision: the new formula replaces the old one** (`SCORE_VERSION = 2`):
     `score = 70 % · (1 − spec_mad_db/20 dB) + 30 % · (1 − env_dtw)`. With it, saw vs.
     noise scores 64 and the two sines score 30.
   - ✅ Every result carries `score_version: 2`. The v1 cosine is kept as the diagnostic
     `spec_cos`. Tests are in `tests/test_sim.py`, and the error schema in `sim_embed` is
     in sync.
   - ✅ `prognose train` skips log rows scored with v1 by default
     (`--min-score-version 2`, `0` = all). Old and new scores can no longer be mixed silently.
   - ✅ `docs/CLI.md` and `docs/FINDINGS.md` are updated.
   - ✅ `README.md` describes the v2 score.
   - 🖥 Re-score the existing recordings with v2. `sim compare --npy` works on the
     stored `.npy`/`.wav` pairs, so no re-recording should be needed.
   - 🖥 Calibrate the 20 dB scale (`_MAD_SCALE`) against user ratings, as was done for
     specdiff.
2. 🟡 **RF prognosis is not predictive.** R² is −0.19 on held-out data and −0.06 in CV.
   - ✅ `bloridium prognose train` warns on stderr when R² < 0.
   - ✅ The webapp score note and the module docstring state the caveat.
   - ✅ **Done 2026-11-20:** retrained on v2 (`--target score`, `recordings/sim_log_v2_rf.jsonl`):
     n=99, MAE 10.47, **R²=+0.064 holdout / R²_cv=+0.132 — positive** (v1 model: R²<0).
     Shipped `models/prognose_rf.pkl` is now v2-trained (old kept as `prognose_rf_v1.pkl`).
     `--target combined` stays noisy (R² −0.19 holdout) — ship `score`. Note MAE is larger
     in absolute terms only because v2 labels spread over 22–84 instead of saturated 87–98.
   - ✅ Entropy check before training (`bloridium prognose entropy`): H(y)=3.14 bits on
     n=99 v2 labels; embed_score adds partial IG 0.63 bits beyond spec_mad_db (d1 profile
     0.60 on n=23, llm constant → none). embed/d1 are only available AFTER measuring →
     leakage as RF input features; usable as label/diagnostic only (docs/FINDINGS.md).
3. ✅ **Own random forest instead of sklearn**, kept only because scipy was broken locally.
   Option: an optional `sklearn` extra with the numpy RF as fallback. Not changed,
   because the pickled model depends on `bloridium.prognose` classes.

## Webapp / container

4. ✅ **Cleanup race → HTTP 500.** `cleanup()` ran on every request in both gunicorn
   workers without a lock. It is now race-tolerant (`shutil.rmtree(ignore_errors=True)`)
   and runs at most every `CLEANUP_INTERVAL_S` (default 300 s) per worker. Tests:
   `test_cleanup_*`.
5. 🟡 **Containerfile out of date.**
   - ✅ The header comment is fixed.
   - ✅ `models/prognose_rf.pkl` and `bloridium/version.py` are baked in;
     `.containerignore` re-includes the model.
   - ✅ Comments in `compose.yaml` and the webapp README are adjusted.
   - 🖥 Verify with an actual `podman build`.
6. 🟡 **`convert.load_core()` builds a synthetic package** to avoid importing mido.
   - ✅ `bloridium/__init__.py` imports `audio`/`midi` lazily, so `import bloridium` no
     longer pulls in mido/rtmidi.


## Packaging, versions, license

7. ✅ **`requests` undeclared but required.** `cli.py` → `sim_embed` imports it at module
   level, so a fresh install crashed on start. It is now a core dependency and in
   `requirements.txt`.
8. ✅ **Test dependencies undeclared.** `dev` now includes `pillow` and `flask`.
   New extras: `embed` (pillow) and `web` (flask, gunicorn).
9. ✅ **Versions unified.** There is now one version, `__version__` in
   `bloridium/version.py`, set to **0.4.0** because the score formula changed. It is used
   by:
   - `pyproject.toml` (dynamic version)
   - `bloridium --version`
   - the webapp UI title, footer, `report.json` and `MANIFEST.md`
   - the matcher labels (`rf-prognose-v0.4.0`, `deterministic-placeholder-v0.4.0`).
   `matching.SIMILARITY_VERSION` and `PLACEHOLDER_VERSION` remain as aliases for the
   `report.json` field names. Test: `test_versions_are_unified`.
10. ✅ **License: GPL-3.0.** `LICENSE` contains the unmodified GPL-3.0 text from
    gnu.org, and `pyproject.toml` declares `GPL-3.0-only` plus the classifier.
    The webapp footer shows "GPL-3.0".
    - ✅ The README has a License section.

## Tests & CI

11. 🖥 **Run the full suite on the measurement machine.** About 60 tests read gitignored
    `dumps/…`, `dumps/export-001/` and `recordings/check_*.npy`.
    - ⬜ For CI: either commit a few small fixture dumps under `tests/fixtures/`, or mark
      these tests `needs_data` and skip them when the file is missing.
12. ⬜ **No CI and no lint/type config.** Add a GitHub Actions job (ubuntu, Python 3.12,
    `pip install -e .[dev]`, pytest) once item 11 makes the suite pass without private
    data. Add Ruff and, optionally, mypy.

## Portability & configuration

13. ✅ **Hard-coded path in `scripts/build_cp70_iridium.py`.** The sample pack is now taken
    from a CLI argument, then `$BLORIDIUM_CP70_ZIP`, then `./CP70-Exs24-v1.2.zip`.
14. ⬜ **`scripts/` ignore `bloridium.yaml`.** Wire them to `config.load_config()`, or
    retire the scripts the CLI covers.
15. ⬜ **macOS-only MIDI 2.0 path.** `tools/ump_send` is CoreMIDI Objective-C, and the
    compiled Mach-O binary is tracked. Build it in a setup step instead, and document
    Linux/Windows limitations.

## Docs & code hygiene

16. 🟡 **"English-only" not quite true.**
    - ✅ Translated the German docstrings, comments, CLI help and messages in `cli.py`,
      `prognose.py`, `specdiff.py`, `sim_embed.py` and `sim.py`, plus the `.gitignore`
      comments.

17. 🟡 **Stale docs.**
    - ✅ `docs/research/STATUS.md` has a "partly outdated" banner, and the absolute path is removed.
    - ⬜ Consolidate the HANDOVER files, STATUS, MAPPING and MAPPING-MASTER.
    - ⬜ Move the `scripts/spike_*` and `step2_probe_*` into `scripts/archive/`.
18. ⬜ **`cli.py` is 1,000+ lines.** Split it into `cli/` per command group.
19. 🟡 **Performance in `sim`.**
    - ✅ `features()` computes the band masks once, not per frame.
    - ⬜ `_dtw` is still a pure-Python double loop; vectorise it or use a banded DTW.

## Agent skill & private tooling

20. ✅ **Public agent skill for all MIDI-based functions.** Today the `bloridium` skill
    exists only outside the repo, so clones never get it, yet `CLAUDE.md` asks to keep it
    updated.
    - ✅ **Done 2026-11-21:** shipped in the repo as `skills/bloridium/SKILL.md`
      (+ `skills/README.md` with per-runtime install instructions; `README.md` already
      points to the `skills/` folder). Covers exactly the documented interfaces listed
      below and nothing else; guard: no private protocol, tool or command names in `skills/`.
    - **Goal:** ship a skill in the repo (`.claude/skills/bloridium/SKILL.md`, optionally
      mirrored for other agent runtimes) that exposes every function based on documented
      MIDI control.
    - **Blofeld (SysEx, official spec v1.04):**
      - device identity and status (`status`, `discover --probe`)
      - read sounds and banks (`bank read`, SNDR → SNDD) and import, list and show dumps
      - set single parameters (SNDP)
      - convert to `.qpat` (`convert`)
    - **Iridium (MIDI CC, plus note/PC):**
      - send CCs by name (`cc`, midi.guide CSV) and explore which CC drives which
        parameter (`explore`)
      - program change into the Favorites bank (CC0 + PC)
      - edit `.qpat` files (`edit`, `qpat info`)
      - safety rules: CC7 = 0 is silent; send All Notes Off before measuring; never change
        device settings without asking.
    - **Measurement:**
      - A/B recording (`ab`, `sim compare --live`)
      - similarity score v2 (`sim compare`)
      - interpreting the difference (`specdiff`)
      - prognosis (`prognose`, flagged as a rough indication).
    - **Skill updates from this review:**
      - `score` is now v2 (`score_version: 2`) and `spec_cos` is only a diagnostic.
      - RF predictions are rough indications only.
      - Install with `pip install -e ".[dev]"`; `requests` is a core dependency.
      - `bloridium --version` exists.
      - `build_cp70_iridium.py` takes the zip path as an argument or via `$BLORIDIUM_CP70_ZIP`.
    - **Hard boundary:** the skill covers only documented interfaces (Blofeld SysEx spec,
      Iridium MIDI CC/PC/notes, `.qpat` files). The separate tooling for remote control of
      the Iridium over undocumented SysEx **stays private**: no code, no skill, no
      commands, no names in tracked files.
21. ⬜ **Private tooling is already referenced in public tracked files.** The plan
    `docs/research/superpowers/plans/2026-11-18-english-comments-and-docs.md` set the rule that no
    tracked file may name it, but references remain in HEAD and in the git history:
    - skill name: `docs/research/superpowers/plans/2026-11-18-converter-rebuild-polyat.md` and the
      rule plan itself
    - tool names, layer name and sister-repo paths:
      - `docs/HANDOVER-2026-11-17.md`, `docs/HANDOVER-2026-11-18.md`,
        `docs/HANDOVER-2026-11-19-rf-dataset.md`
      - `docs/MAPPING-MASTER.md`
      - the runtime-enum reference file of 2026-11-18 in `docs/refs/` (also its file name)
      - `bloridium/qpat_map.py` (comments)
      - `docs/research/superpowers/plans/2026-11-18-converter-rebuild-polyat.md`
    - ✅ The `.gitignore` comment that named the sister repo is neutralised.
    - ⬜ Decide how far to clean up. Options:
      1. Neutralise the wording in HEAD, e.g. "device-side verification (private tooling)",
         and rename the enum reference file.
      2. Additionally rewrite the history (`git filter-repo`) and force-push. The GitHub
         repo is already public, so existing clones and forks keep the old state.
    - ⬜ Add a guard to the planned CI (item 12): `git grep` on the forbidden names fails
      the build.

## A. Konverter-Fixes mit Messbeleg

### A1 · ✅ umgesetzt (2026-11-21) · PWM-Zeile nur für pulsartige Wellenformen
- **Beleg:** „Osc 1/2/3 PWM Amount“ war im Test **nur auf dem Iridium hörbar**
  (Iridium 3,3–6,6× stärker, Blofeld 0,2–0,5). Ursache: Blofeld-PWM moduliert nur
  die Pulsbreite; die Iridium-Matrixzeile ging auf `WFn Warp`, das auch
  Sägezahn/Triangle verändert.
- **Stelle:** `bloridium/qpat_map.py`, Block „Osc N PWM Source/Amount“.
- **Umsetzung:** `has_pulse_width()` / `PULSE_LIKE_SHAPES`; Waveform-Oszis mit
  Saw/Triangle/Sine bekommen keine `WFn Warp`-Zeile mehr, sondern den Hinweis
  `Ignored: Osc N PWM (shape … has no pulse width)`. Wavetable-Oszis behalten
  `WTn Position`; Pulse/Square/PulSync/True PWM bleiben gemappt.
- **Verifiziert (Gerät, 2026-11-21):** `profile_testb_sweep.py osc2` (Osc 2 Saw,
  PWM Source LFO 2): PWM Source 0/8/15/30 und PWM Amount 0/32/64/127 sind jetzt
  auf **beiden** Seiten n/a (B 0,13–0,51 / I 0,14–0,43). A007: nur noch Osc 2/3
  (Pulse) erzeugen Warp-Zeilen, Osc 1 (Saw) nicht.
- **Positiver Pulse-Fall verifiziert (Gerät, 2026-11-21):**
  `profile_todo_measure.py pulse_amt` (Osc 2 = Pulse, PWM Source = LFO 1,
  LFO-Fade = 64, Filter offen). Die PWM-Zeile wird angelegt (`WF2 Warp`); der
  Blofeld moduliert bei Amount 0/127 deutlich (Wirkung 8,1/6,6; zeitliche
  Spektralstreuung 2,95/2,80). Der Iridium-Warp reagiert nur schwach
  (0,2; 0,22). Ursache ist u. a. die unkalibrierte LFO-Speed-Kurve (Blofeld
  raw 20 ≈ 0,36 Hz, Iridium `Lfo1Speed = 0,157` ≈ 0,2 Hz).
- **Tests:** `test_pwm_row_only_for_pulse_shapes`,
  `test_a007_osc_pwm_mapped_to_wf_warp_rows_ge_21`.
- **Neue offene Punkte (Fix-Session):**
  - `qpat_map.py` prüft `PWM Amount != 0`, aber 0 ist die **maximale negative**
    Modulation (64 = neutral). Amount 0 bekommt daher fälschlich keine Zeile.
  - Amount 32 (−32) zeigt am Blofeld keine messbare Modulation; die
    PWM-Betragskennlinie ist nicht linear um 64.

### A2 · ✅ umgesetzt (2026-11-21), Neumessung offen · Filter 2
- **Beleg (Profiling/Test D, verifizierter Load):** F2 **Cutoff** cos 0,89,
  Stärke 0,61 (teilweise); **Drive** bei raw 32/64 nur 0,20/0,30× so stark wie
  Blofeld, bei 127 OK (cos 0,97); **Type** defekt, weil nur `Filter12Type` (F1)
  geschrieben wurde; **Resonanz** Mismatch (cos 0,06–0,44). Die frühere
  Routing-Korrektur (A11) hatte den konstanten Offset beseitigt.
- **Stelle:** `qpat_map.py`, Filter-/Routing-Block und Filter-Drive-Block.
- **Umsetzung:**
  1. **`FilterLink`:** parallel mit aktiver F2 jetzt `Independent` (6.0). Das
     v8-Template stand auf `Boost` (1.0), das Cutoff 2/Resonanz 2 ignoriert —
     F2 wäre im qpat praktisch stumm gewesen. Seriell bleibt `Single`, weil F2
     dort im DigiFormer sitzt (nicht `Linked`; das alte TODO war hier falsch).
  2. **`Filter2Type`:** eigener F2-Typ aus der Blofeld-F2-Type (gleiche
     v14-Enum-Tabelle wie `Filter12Type`). Bisher fiel F2 auf den Geräte-Default
     12dB LP zurück; A010 bekommt jetzt 24dB LP.
  3. **Resonanz-Kennlinie:** `blofeld_reso_norm()` mappt raw 113 (Beginn der
     Blofeld-Selbstoszillation laut Handbuch) auf 1.0 statt auf 0.89; raw > 113
     wird geklemmt. Damit erreichen beide Filter die Selbstoszillation im
     gleichen Bereich, niedrige Werte bleiben proportional.
  4. **Filter-Drive:** Blofeld-Drive ist ein Insert, kein Send. `DriveDryWet`
     steht jetzt auf 1.0 (vorher `norm(drive)`, dadurch bei raw 32/64 nur
     0,20/0,30× Wirkung); `DriveAmount = norm(drive)` steuert weiter die
     Sättigung, `DriveGain` bleibt neutral.
- **Tests:** `test_parallel_routing_f2_stays_filter2_active`,
  `test_resonance_self_oscillation_calibration`,
  `test_filter_drive_simulated_as_fx1_drive_tube_a005`,
  `test_filter_drive_clipping_maps_to_pnp_and_keeps_inaudible_fx1_a043`.
- **Verifikation offen:** `f2`-Sweep mit den neuen qpat-Werten wiederholen
  (Cutoff/Reso/Drive/Type in Parallel- und Seriell-Schaltung); Details in
  `TODO_MEASURE.md`.

### A3 · ✅ umgesetzt (2026-11-21) · Reverb-Mix über `ReverbGain`
- **Beleg:** „Effect 2 Mix“ war **defekt** (Blofeld 3,3; Iridium 1,8). Es gibt
  keinen `ReverbDryWet`-qpat-Parameter; der alte Workaround (Matrix
  `Constant → FX2 DryWet`) konnte wegen des bipolaren Betrags keinen statischen
  Zwischenwert erzeugen.
- **Stelle:** `qpat_map.py`, FX-Mix-Block.
- **Umsetzung:** `ReverbGain = norm(Effect N Mix)`; Matrixzeile entfernt. Das
  Iridium-Handbuch (OS3, „Reverb / Gain“) beschreibt Gain als Dry/Wet-Regler
  (0 % = nur trocken, 100 % = nur Hall), also als echten stufenlosen Mix.
- **Test:** `test_reverb_fx2_mix_via_reverb_gain_and_params`.
- **Verifiziert (Gerät, 2026-11-21):** getrennte Messung mit
  `profile_todo_measure.py`: FX1 = Off, nur FX2 = Reverb, Effect 2 Mix
  0/32/64/127. Tail-Pegel ab 3,0 s relativ zum Halten: Blofeld
  −58,5/−27,9/−19,5/−14,9 dB, Iridium −58,9/−34,0/−23,4/−15,7 dB;
  `ReverbGain`-Readback 0,0/0,252/0,504/1,0. Beide Seiten steigen monoton über
  43 dB — **A3 verifiziert**.

### A4 · ✅ umgesetzt (2026-11-21) · Unisono Count/Detune
- **Beleg:** „Unisono Detune“ war **defekt** (Iridium-Stärke 0,69, keine Reaktion),
  obwohl `UnisonoCount` gesetzt wurde.
- **Stelle:** `qpat_map.py`, Glide/Unisono-Block.
- **Umsetzung:** Blofeld `Allocation/Unisono = 0uuu000a` (SysEx-Spec 4.10):
  Unisono-Index steht in **Bits 4–6**, nicht 5–7. Der alte `>>5` halbierte die
  Stimmenzahl (0x40 = 5 Stimmen wurde zu 3). Neuer `unison_count()` liest
  `(raw >> 4) & 7`; `UnisonoPan = 0.5` und `UnisonoDelay = 0.0` werden gesetzt,
  weil der Blofeld weder Pan-Spread noch Voice-Delay hat (Template-Default 0.25
  verzögerte die Iridium-Stimmen).
- **Verifiziert (Gerät, 2026-11-21):** `param-info 3691` = Enum 0 Off / 1 = 2 …
  7 = 8; Readback: Count 4 (5 Stimmen), Detune 1.0, Pan 0.5, Delay 0.0.
  Breiten-Metrik (5 Stimmen, C4, ±55 Hz, 2 Takes): Detune 0/32/64/127 →
  Blofeld 1,50/3,67/6,95/13,89 Hz, Iridium 1,47/1,56/3,19/11,51 Hz. Count
  0/2/4/8 (Detune 127): Blofeld 1,42 → 9,5–11,9 Hz, Iridium 1,41 → 10,5–11,6 Hz.
  Unisono greift beidseitig; die Iridium-Kennlinie ist bei kleinen Detune-Werten
  komprimiert. Die Breite trennt 2/4/8 Stimmen nicht — dafür gilt der
  `UnisonoCount`-Readback.
- **Test:** `test_unison_count_uses_bits_4_to_6`.

### A7a · ✅ umgesetzt (2026-11-21) · LFO-Fade -> Attack/Decay
- **Beleg:** „LFO 1 Fade“ war defekt (Blofeld 2,6–2,9; Iridium 0,1–0,3), obwohl
  der Iridium `LfoNAttack`/`LfoNDecay` hat.
- **Umsetzung:** Blofeld Fade ist bipolar (-64…+63, raw 64 = 0):
  raw > 64 → `LfoNAttack=(raw−64)/63` (Fade-in), raw < 64 →
  `LfoNDecay=(64−raw)/64` (Fade-out), raw 64 → beide 0.
- **Test:** `test_lfo_fade_maps_to_attack_decay`.
- **Nachmessung (2026-11-22, `docs/research/LFO-2026-11-21.md`):** Free-Speed ist
  unkalibriert — Iridium 2–4× zu langsam (raw 40: 2,63/1,09 Hz; raw 80:
  30,65/16,32 Hz). Der Blofeld-Fade ist eine **Rate** (größer = schneller),
  keine Zeit; die lineare `(raw−64)/63`-Abbildung ist in der Richtung falsch.
  Der Iridium-`Lfo1Attack/Decay` zeigt bei den konvertierten Werten (und bei
  1.0 in allen `Lfo1Global`-Modi) keine messbare Ein-/Ausblendung.
- **Offen (A7):** Free-Speed-Hz-Kurve kalibrieren; Fade-Mapping neu aufsetzen
  (Richtung invertieren, Zeitbereich prüfen).

### B2 / Block 5 · ✅ umgesetzt (2026-11-21) · Glide Mode + Rate-Kalibrierung
- **Beleg (Messung, `docs/research/GLIDE-2026-11-21.md`):** Glide on/off OK; Portamento
  Rate 50 OK (155/144 ms); ab raw 70 war der konvertierte Iridium-Glide zu kurz
  (raw 70: 1013/315 ms, raw 85: 2117/384 ms). Glide Mode wurde nicht übertragen;
  Glissando/fingered G erzeugen auf dem Blofeld Halbtonschritte, der Iridium
  glitt durchgehend.
- **Umsetzung:**
  1. **Rate:** `blofeld_glide_seconds()`/`iridium_glide_seconds()` nutzen jetzt
     die gemessenen Stützstellen (Blofeld 50/64/70/85 = 155/592/1013/2117 ms;
     Iridium 0.30/0.50/0.75/1.00 = 139/379/896/1600 ms). `glide_rate_norm()`
     invertiert die Iridium-Kurve per Gleichzeit; raw 50/64/70 -> 0.32/0.59/0.79,
     ab 85 -> 1.0. Iridium-Maximum ~1.6 s, Blofeld bis ~5 s -> hohe Raten klemmen.
  2. **Mode:** `Glide Mode` -> `GlideType`: Portamento -> Onset (0),
     fingered P -> Legato (1). Glissando/fingered G -> Onset/Legato als
     kontinuierliche Näherung; Hinweis im `unmapped`-Report.
- **Tests:** `test_glide_rate_matches_measured_curve`,
  `test_glide_mode_maps_to_glide_type`.
- **Grenze:** Iridium hat keinen Mono-/fingered-Allocation-Modus; staccato
  fingered gleitet dort trotzdem. Glissando-Schritte sind nicht abbildbar.

### A8 · ✅ umgesetzt (2026-11-21) · Filter-Pan-Ziele (Betrag bipolar)
- **Beleg (Test E, L/R, vor der Korrektur):** „Filter 1 Pan Amount“ war bei
  **100 % OK** (Cosinus 1,0), bei **0 % ohne Iridium-Wirkung** (Blofeld-Wirkung 4,6).
- **Stelle:** `qpat_map.py`, Pan-Source/Amount-Blöcke.
- **Umsetzung:** Matrixzeile wird jetzt auch bei Amount 0 angelegt (Blofeld-
  0 = voller Links-Ausschlag, nicht „aus“); `bipolar_amount_full()` = 0,5 +
  (raw−64)/127.
- **Verifiziert:** Test E Pan: 0 % OK (cos 0,998), 100 % OK (cos 0,997);
  32 % noch ohne Blofeld-Wirkung (n/a) → bei Gelegenheit feiner nachmessen.

### A11 · ✅ umgesetzt (2026-11-21) · Balance nicht auf Pan mappen
- **Beleg (Test E, L/R):** Blofeld-Balance lässt das Stereo-Bild unverändert
  (Wirkung ≈ 0), der Iridium wandert deutlich (5–12), weil der Konverter
  `Mixer Osc/Noise Balance → OscNPan` legt. Balance ist aber der F1/F2-Anteil.
- **Stelle:** `qpat_map.py`, Balance→Pan-Zuweisungen (Osc 1–3, Noise, Ringmod).
- **Umsetzung:** seriell → `OscNDestination` (2…22, F1→Former/F2); parallel →
  globale `FilterLevel`/`Filter2Level` aus dem Balance-Anteil, `OscNPan` bleibt
  center. Noise-Balance analog (kein Pan mehr).
- **Verifiziert:** L/R-Test `pan_noise` → Noise-Balance jetzt beidseitig n/a
  (kein Wandern mehr); Filter-Pan bei 0 % **OK** (cos 0,998).
- **Offen (andere Session):** per-Osc-Balance in Parallel-Schaltung ist nur global
  abbildbar (Grenze, im `unmapped`-Log vermerkt).

  
## C. Messmethodik (Voraussetzung für belastbare Fixes)

### C1 · ✅ erledigt (2026-11-21) · Dump-Load verifizieren (Readback)

- **Beleg:** Der Test-D-Lauf „f2“ war inkonsistent (konstanter Iridium-Offset);
  Verdacht: SNDD-Dump wurde vom Blofeld nicht (vollständig) übernommen.
- **Umsetzung:** `scripts/_measure.load_sndd_verified()` liest den Edit-Buffer per
  `SNDR` zurück und vergleicht die 383 SDATA-Bytes; **Wartezeit ≥ 0,35 s** nach dem
  Dump, sonst ignoriert der Blofeld die Anfrage. Alle Sweeps (Init, B/C/D, Modal)
  laden jetzt verifiziert und brechen bei Abweichung ab.
- **Offen:** den `f2`-Lauf mit verifiziertem Load **wiederholen** (Teil von A2).


### C2 · ✅ erledigt (2026-11-21) · L/R-getrennte Auswertung für Pan/Balance
- **Umsetzung:** `scripts/_measure.pan_desc()` (statisches L/R-Verhältnis,
  zeitliche Pan-Bewegung, L/R-Zentroide) + Modus `pan`/`pan_noise` in
  `profile_modal_sweep.py`.
- **Ergebnis:** Filter-Pan und alle Balance-Parameter haben jetzt ein echtes Urteil
  (Details: A8, A11). Unisono-Pan bleibt offen, weil es im Blofeld kein
  entsprechendes Bedienelement gibt (Mapping-Lücke B3).

### C3 · 🟡 teilweise erledigt (2026-11-21) · Keytrack/Velocity mit zwei Anregungen
- **Umsetzung:** Modi `keytrack` (Noten 48/72) und `velocity` (Anschläge 40/120)
  in `profile_modal_sweep.py`.
- **Ergebnis:** Filter 1 Keytrack cos 0,86 (teilweise); Filter-Env-Velocity cos 0,36
  (teilweise); Amp-Velocity bei Amount 0: Iridium 2,5× empfindlicher.
- **Offen:** (a) Velocity-Variante mit **FE-Sustain < 100** wiederholen (Sustain 100
  maskiert die Kennlinie); (b) Filter 2 Keytrack/Env-Velocity erst nach A2.

### C4 · P1 · Release in die Hauptpipeline
- **Beleg:** FE-Release blieb n/a (Amp-Release kürzer als Filter-Release);
  Amp-Release ist mit dem separaten Recorder OK.
- **Fix:** `profile_release_sweep.py` in den Hauptlauf integrieren; für FE-Release
  Amp-Release 127 + FE-Sustain > 0 + geschlossener Filter (Cutoff ≈ 70).
- **Akzeptanz:** FE-Release OK/teilweise, nicht n/a.

### C5 · P2 · Streuung der Test-B/D-Varianten senken
- **Beleg:** Mehrere klingende Oszillatoren → Baseline-Rauschen bis 3,2
  (Init: 0,3–0,8). Dadurch viele n/a und „nur Iridium“-Fehlalarme.
- **Fix:** 2 Aufnahmen je Wert mitteln, Aufnahme auf 3–4 s verlängern,
  Varianten mit einem Solooszillator bevorzugen.
- **Akzeptanz:** Rauschboden < 1,5 in allen Varianten.

---

## D. Doku und Daten

- **D1 · P1:** Profiling-Status in `docs/MAPPING-MASTER.md` übernehmen
  (✅/🟡/⚠️/❌ je Parameter, mit Verweis auf den Report). Aktuell steht dort nur
  der Detune-Fix.
- **D2 · P1:** `docs/research/ARCHITEKTUR-DIFFERENZEN.md` in `README.md`/`docs/research/STATUS.md`
  verlinken.
- **D3 · P2:** Reproduzierbaren Gesamtlauf dokumentieren
  (`profile_init_sweep.py` → Test B/C/D → `profile_analyze.py`) inkl. Reihenfolge
  und Laufzeit.
- **D4 · P2:** CSV-Spalten dokumentieren (Wirkungsmaß, Cosinus, `iridium_keys`)
  und die Rohaufnahmen (`recordings/profile/`) archivieren.

---

## E. Tests

- **E1 · P0:** `test_pwm_row_only_for_pulse_shapes` — A066/Saw erzeugt keine
  Warp-Zeile, Pulse schon.
- **E2 · P0:** Balance-/Routing-Test: `OscNDestination` 0/64/127 und
  `FilterLink` parallel/seriell.
- **E3 · P1:** Reverb-Mix-Test: `FXTotalDryWet` statt Matrix-Zeile.
- **E4 · P1:** Analyzer-Smoke-Test mit kleinem Fixture (2 Parameter, 8 npy-Dateien):
  Status, CSV-Zeilen, Kurven-JSON.
- **E5 · P2:** `fine_pitch_norm`-Test um die Grenzwerte 0/64/127 ergänzen
  (✅ Basis-Test existiert seit 2026-11-21).

---

## Erledigt (2026-11-21)

- ✅ **Detune/Fein-Stimmung kalibriert:** `0,5 + (raw − 64)/127` (vorher /254);
  Blofeld ±101 Cent, Iridium 203 Cent/Norm; nachgemessen cos 0,97–0,98.
  `qpat_map.fine_pitch_norm`, Test angepasst, `MAPPING-MASTER` aktualisiert.
- ✅ **Profiling-Sweep** über 121 Parameter / 752 Messungen inkl. Test B/C/D.
- ✅ **Architektur-Dokument** mit Differenzen und Workarounds.
- ✅ **Release-Messung** (`scripts/profile_release_sweep.py`) mit Note-off im Take.
- ✅ **MIDI auf USB-only** umgestellt (Launchpad aus); Ports verifiziert.
- ✅ **Block 4 wiederholt (2026-11-21):** F1-Resonanz bei Cutoff 65 und 85 →
  Iridium reagiert stark (5,6–5,8), aber andere Form (cos 0,06–0,20) → **Mismatch**
  statt „defekt“. F2-Resonanz (Cutoff 65) → Mismatch (cos 0,16). FE-Decay bei
  100 % OK (cos 0,90), kurze Zeiten weichen ab; FE-Attack/Sustain/Release OK.
  Release-Wiederholung mit Sustain 0 war zu verrauscht (Rauschboden 6,4) →
  frühere Messung (OK bei 100 %, cos 0,85) bleibt gültig.
- ✅ **Block 3b gemessen (2026-11-21):** F2 Keytrack mit Noten 48/72, Env Velocity
  mit 40/120, Env Amount bei Cutoff 60/FE-Sustain 60; alle drei jetzt mit Urteil.
- ✅ **Block 0/1/2 gemessen:** SNDD-Readback (`_measure.py`), Keytrack (2 Noten),
  Velocity (2 Anschläge), Pan/Balance (L/R). Neue Befunde: Balance→Pan ist
  semantisch falsch (A11), Filter-Pan-Betrag asymmetrisch (A8),
  Amp-Velocity-Kennlinie zu steil (A6-Umfeld).

---
