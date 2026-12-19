# Wie weit ist die YaneuraOu-Suche ausgereizt? Vergleich mit Stockfish

Stand 2026-12-19. Methodik übernommen aus dem Beyondfish-Projekt (Stockfish-Analyse):
Strukturvergleich, MO-Orakel (Obergrenze der Zugsortierung, `docs/MO_ORACLE.md` dort) und
Pruning-Audit (`docs/PRUNING_AUDIT.md` dort). Die SF-Zahlen unten stammen aus diesen Berichten
(SF-Master c256bd08, 1000 UHO-Stellungen, Tiefe 14 bzw. 16).

**Setup YaneuraOu.** Branch-Basis d45e353, Edition `YANEURAOU_ENGINE_NNUE` (halfkp_256x2-32-32),
Netz Suisho5 (2021, `FV_SCALE=24`), clang, AVX2, 1 Thread, Hash 16 MB, kein Buch.
Stellungen: 1200 Selbstspiel-Stellungen (erste 14 Halbzüge zufällig unter den Top-4 innerhalb 120,
dann 4k Knoten/Zug, Abbruch bei Halbzug 24–110, Median 49, |Bewertung| ≤ 800).
Instrumentierung: `source/mo_oracle.h`, `source/prune_audit.h` und `#ifdef MO_ORACLE` / `#ifdef PRUNE_AUDIT`
in `yaneuraou-search.cpp`, `movepick.*`, `history.h`, `tt.cpp`. Der Standard-Build ist byte-identisch.
Skripte und Rohdaten: `tools/search_audit/` (vollständige Technik-Tabelle mit Zeilennummern: `tools/search_audit/results/struct_compare.md`).

## 0. Kurzfassung

1. **Struktur: Die YO-Suche ist eine fast zeilengenaue Portierung des SF-Masters (Stand etwa 2026-12-06).**
   565 normalisierte Codezeilen von `search()` sind textgleich mit SF. Alle größeren SF-Techniken der letzten
   Jahre sind da (Correction-Histories, ttMoveHistory, lowPly/pawnHistory, Threat-Bonus, priorReduction,
   seekMate, cutoffCnt-LMR …). Es fehlen nur Kleinigkeiten der letzten zwei SF-Wochen.
   **Die Konstanten sind die Schach-SPSA-Werte von SF, praktisch nicht für Shogi nachgetunt**
   (Ausnahmen: Stand-Pat-Mischung im qsearch 441/583 statt 478/546, NMP β ≥ −2000 statt −2028).
2. **Zugsortierung: dieselbe Kopfraum-Signatur wie SF.** Das Orakel spart bei Tiefe 14
   **−21,0 % Knoten** (SF −20,2 %), nur an Cut-Knoten −16,1 % (SF −15,6 %), nur Umsortieren innerhalb
   der Quiet-Stufe −4,1 % (SF −5,4 %). Der Kopfraum ist wie bei SF fast ganz „welcher Zug schneidet an
   Cut-Knoten“ – nicht realistisch erreichbar.
3. **Pruning: Fehlerraten im selben Bereich wie SF, mit denselben Kontextmustern.** Insgesamt eher etwas
   konservativer (TT-Cut 0,5 vs 1,2 %, Razoring 3,8 vs 4,7 %, RFP 2,6 vs 3,2 %); Quiet-Futility ist
   **6× konservativer** (0,1 vs 0,6 %). Die übernommenen Schach-Margen landen also zufällig in einer ähnlichen
   Kalibrierung, nicht deutlich zu weit oder zu eng.
4. **Shogi-spezifisch, einziger echter Unterschied zu SF: die Schlagzüge.** Ein Orakel, das nur Schläge
   vorzieht, spart in YO **−11,1 % Knoten** (fast die Hälfte des gesamten Orakel-Kopfraums von −23,9 % auf
   denselben Stellungen); bei SF sind es −1,2 % (nicht signifikant). Ohne Knoten, an denen die Seite am Zug
   im Schach steht, bleiben davon −9,0 % [−16,2, −0,9]. **Korrektur (Abschnitt 7):** Die Klasse „schlechter
   Schlag“ enthielt alle Ausweichzüge im Schach; 92 % der so gezählten schneidenden „schlechten Schläge“ waren
   Ausweichzüge. Außerhalb des Schachs schneiden echte schlechte Schläge nur selten (1,0 % der durchsuchten).
   Knoten im Schach tragen etwa ein Viertel des gesamten Orakel-Kopfraums (A −23,9 % → ohne Schach −18,3 %).
5. **Fazit „ausgereizt?“:** Strukturell ist YO genau so weit wie SF. Die gemessenen Obergrenzen
   (Orakel −21 % vs −20 % Knoten, +34 vs +42 Elo bei 50k Knoten; FP-Raten) sehen fast gleich aus, also gibt es **keinen großen strukturellen Rückstand**, den
   man durch „mehr SF portieren“ holen könnte. Das offensichtlich Unausgereizte ist die **Parametrisierung**:
   weit über 100 Konstanten aus dem Schach-SPSA, nie für Shogi optimiert. Das ist der wahrscheinlichste Hebel
   (SPSA-Lauf), nicht neue Suchtechnik. Die Beyondfish-Erfahrung (lokale Vorab-Maße sagen das Elo-Vorzeichen
   nicht voraus, kleine Effekte brauchen ≥ 20k Partien) gilt hier genauso.

## 1. Strukturvergleich (Kurzform)

| Bereich | Status YO vs SF |
|---|---|
| TT-Cutoff inkl. History-Update, Lookahead ab Tiefe 7, penalize | identisch (ohne rule50) |
| Correction-Histories (Pawn, Minor, Non-Pawn, Cont 2/4/6), Gewichte | identisch; Schlüssel für Shogi angepasst (Pawn = Brett-Fu, Minor = L/N/S/G + Beförderte, Handstücke nicht im Schlüssel) |
| Razoring 339·d, RFP (Mult 45+4d…87), IIR, ProbCut (+242−66·impr), Small ProbCut (+404) | identisch |
| Nullzug | identisch bis auf: keine `non_pawn_material`-Bedingung, β ≥ −2000 |
| Singular/Double/Triple/Negative Extension, Multi-Cut | identisch |
| LMP, Capture-Futility, Capture-SEE, Cont-History-Pruning, Quiet-Futility, Quiet-SEE | identisch (Patt-Klausel entfernt) |
| LMR (alle Terme), doDeeper/doShallower | identisch |
| qsearch | identisch bis auf Stand-Pat-Mischung 441/583; YO zusätzlich Mate-in-1 an jedem Nicht-Schach-Knoten ohne TT-Treffer, Eintritts-König-Erklärung |
| History-Updates, MovePicker-Stufen und Scores | identisch (Capture-History-Schlüssel noch vor SF a37ad9c) |
| Killer / Countermove / Check-Extension / Quiet-Checks im qsearch | in beiden nicht vorhanden |
| Zeitmanagement | gleiche Konstanten; YO rundet auf Sekunden, kein Mate-in-3-Stopp |

Skalenhinweis: Alle Margen sind absolute Bewertungseinheiten. SF: Bauer = 208, YO: `PawnValue` = 90.
Nominal sind die YO-Margen also in Bauern-Einheiten > 2× breiter. Das Pruning-Audit (Abschnitt 3) zeigt aber,
dass die tatsächliche Fehlerrate trotzdem nahe bei SF liegt, weil die Bewertungsschwankungen im Shogi
(Suisho5, FV_SCALE 24) entsprechend größer sind.

## 2. MO-Orakel: Obergrenze der Zugsortierung

Methode wie bei Beyondfish: An jedem Nicht-PV-Knoten mit Eintrittstiefe ≥ k wird der Knoten zuerst als
„Schatten“ mit normaler Sortierung durchsucht, alle Seiteneffekte (Histories, TT-Cluster, Stack ss−2…ss+2,
Knotenzähler, selDepth, nmpMinPly) werden exakt zurückgerollt. Modus 1: an Cut-Knoten sucht der Schatten
alle Züge mit Nullfenster; Orakelzug = Zug mit Wert ≥ β und kleinstem Teilbaum. Variante A: Orakelzug vor
allem anderen (auch vor TT-Zug); D: nur an Cut-Knoten; E: nur Bonus innerhalb der Quiet-Stufe; C: nur wenn
der Orakelzug ein Schlag ist. Kontrolle: `MO_K=0` und `MO_K=6 MO_IGNORE=1` ergeben exakt dieselben Knoten wie
der Stock-Build (842.480 bei 30 Stellungen/Tiefe 10).

### 2.1 Knoten bis Tiefe 14 (gepaarter Bootstrap über Stellungen, Stock = 210,9 Mio. Knoten / 1000 Stellungen)

| Variante | YO | SF (Beyondfish) |
|---|---|---|
| A m1 k6 (alle) | **−21,0 % [−25,1, −17,0]** (1000) | −20,2 % [−22,8, −17,5] |
| D m1 k6 (nur Cut-Knoten) | −16,1 % [−20,7, −11,1] (1000) | −15,6 % [−18,3, −12,9] |
| E m1 k6 (nur Quiet-Feinsortierung) | −4,1 % [−9,0, +0,5] (1000) | −5,4 % [−8,5, −2,3] |
| C m1 k6 (nur Schlag-Orakel) | **−11,1 % [−18,5, −2,3]** (300; A auf denselben 300: −23,9 %) | −1,2 % [−4,4, +2,1] (k8) |
| A m0 k6 (Stock-Cutzug statt billigster) | −16,0 % [−24,0, −6,5] (300; A m1 dort −23,9 %) | −12,4 % [−15,1, −9,5] |

Reale Kosten des Orakels: ~7× Zeit pro Knoten (wie bei SF). Als Patch unbrauchbar, nur Obergrenze.

### 2.2 Wo steht der Orakelzug heute? (A m1 k6, 1000 × Tiefe 14)

| Knoten | Tiefe | getestet | kein β-Zug | Orakel = erster Zug (davon TT) | guter Schlag | schlechter Schlag | gutes Quiet | schlechtes Quiet | geändert % der β-Knoten | Knoten vor Orakelzug | Orakel-Teilbaum / vorherige |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| non-cut | d6-7 | 1.607.145 | 87,4 % | 7,8 % (2,0 %) | 0,5 % | 0,8 % | 2,8 % | 0,8 % | 38,5 % | 20 | 3,65 |
| non-cut | d8-10 | 1.548.832 | 86,7 % | 7,9 % (2,5 %) | 0,6 % | 0,8 % | 3,1 % | 1,0 % | 40,8 % | 52 | 3,28 |
| non-cut | d11+ | 936.542 | 87,3 % | 7,2 % (3,6 %) | 0,5 % | 0,8 % | 3,0 % | 1,3 % | 43,6 % | 316 | 2,87 |
| cut | d6-7 | 2.519.542 | 11,6 % | 62,1 % (21,4 %) | 2,7 % | 7,2 % | 10,7 % | 5,7 % | 29,8 % | 24 | 1,36 |
| cut | d8-10 | 2.658.571 | 11,7 % | 52,9 % (20,9 %) | 3,1 % | 9,7 % | 14,5 % | 8,2 % | 40,2 % | 45 | 1,29 |
| cut | d11+ | 1.867.962 | 9,0 % | 45,8 % (21,6 %) | 3,9 % | 13,5 % | 17,1 % | 10,6 % | 49,6 % | 153 | 1,56 |

Vergleich SF (A m1 k6, Cut-Knoten): erster Zug = Orakel 35–53 % (TT 15–17 %), guter Schlag 1,3–2,0 %,
schlechter Schlag 3,7–9,0 %, gutes Quiet 18,6–22,5 %, schlechtes Quiet 7,9–15,8 %, geändert 37–58 %.

Lesart:
* YO trifft an Cut-Knoten **öfter** schon mit dem ersten Zug (46–62 % vs 35–53 %), auch der TT-Zug schneidet
  öfter (21 % vs 15–17 %). Der Anteil geänderter β-Knoten ist entsprechend etwas kleiner (30–50 % vs 37–58 %),
  die Knotenersparnis trotzdem gleich groß → die verbleibenden Fehlgriffe sind im Shogi teurer.
* ~~**Schlechte Schläge** sind im Shogi ein großer Teil der verpassten Cutter~~ – **falsch klassifiziert**, siehe
  Abschnitt 7: Die Spalten „schlechter Schlag“ und „schlechtes Quiet“ enthalten alle Ausweichzüge an Knoten im
  Schach (`last_stage()` kennt die EVASION-Stufe nicht). Das gilt genauso für die SF-Tabelle aus Beyondfish.
* Wie bei SF: Non-Cut-Knoten tragen wenig (Orakel-Teilbaum ≈ 3× so groß wie das Übersprungene).
  Feinsortierung der guten Quiets (E) bringt nur ~4 %.

### 2.3 Elo bei festen Knoten (50k Knoten/Zug, A m1 k6 vs Stock, Eröffnungen = erste 16 Halbzüge aus
dem Stellungssatz, Farbtausch je Paar, Adjudikation bei 6 Halbzügen |Bewertung| ≥ 2000 aus Sicht beider)

| Variante | Partien | Ptnml (0–2) | Score | Elo [95 %-KI] |
|---|---:|---|---:|---|
| A m1 k6 vs Stock | 298 (149 Paare) | [23, 5, 79, 4, 38] | 54,9 % | **+33,9 [−2,1, +70,7]** |

Laufende Schätzungen schwankten stark (nach 76 Partien +99, nach 120 +44, nach 262 +43): Shogi-Paare
sind sehr entschieden (viele 0- und 2-Paare), daher das breite KI trotz ähnlicher Partienzahl wie SF.
D und E wurden aus Zeitgründen nicht gespielt (Orakel-Engine ~7× langsamer pro Knoten).

SF: A +41,9 [+20, +64] (300 Partien), D +34,9, E +16,2 (n.s.). Faustregel aus der Knotenersparnis
(−21 % = 0,34 Verdopplungen): +20…+25 Elo; SF hatte gemessen ~2× die Faustregel.

## 3. Pruning-Audit (Fehlerraten der gefeuerten Entscheidungen)

Methode wie Beyondfish (vereinfachter Port): Eine gefeuerte Entscheidung wird mit Wahrscheinlichkeit p
verifiziert, danach wird die Originalentscheidung angewendet. Knotenregeln (TT-Cut, Razoring, RFP, NMP, ProbCut,
Small-ProbCut, Multi-Cut; nur Nicht-PV): derselbe Knoten wird mit Eintrittsfenster und -tiefe neu gesucht, nur
diese Regel an diesem Knoten abgeschaltet. Zugregeln: der geprunte Zug wird mit Nullfenster bei voller `newDepth`
gesucht; LMP: bis zu 3 der danach übersprungenen Quiets werden verifiziert. Alle Verifikationen werden
exakt zurückgerollt. FP = vorhergesagte Schranke verletzt; „big“ bei Zügen = Zug erreicht β, bei Knoten =
Fehler ≥ ½ Bauer (45). 200 Stellungen, Tiefe 14, 1,19 Mio. Verifikationen. SF: 1500 Stellungen, Tiefe 16.

| Technik | n | FP YO [95 %-KI] | FP SF | big YO | gesparte Knoten/Feuer YO (SF) |
|---|---:|---|---:|---:|---|
| TT-Cutoff | 16.259 | 0,5 % [0,4, 0,7] | 1,2 % | 0,0 % | 6,2 (6,3) |
| Razoring | 62.977 | 3,8 % [3,6, 3,9] | 4,7 % | 1,7 % | 2,9 (1,5) |
| Reverse Futility | 122.349 | 2,6 % [2,5, 2,7] | 3,2 % | 0,6 % | 3,0 (2,6) |
| Nullzug | 38.059 | 0,0 % [0,0, 0,1] | 0,1 % | 0,0 % | 11,0 (13,4) |
| ProbCut | 55.806 | 0,1 % | 0,1 % | 0,0 % | 6,8 (3,8) |
| Small ProbCut | 22.427 | 0,1 % | – | 0,0 % | 3,4 |
| Multi-Cut | 35.196 | 0,0 % | 0,3 % | 0,0 % | 2,5 (10,3) |
| Move-Count (LMP) | 482.227 | 1,0 % [0,9, 1,0] | 1,2 % | 0,9 % | 1,4 (1,2) |
| Capture-Futility | 99.353 | 0,9 % | 1,0 % | 0,9 % | 1,5 (1,5) |
| Capture-SEE | 12.057 | 1,3 % [1,1, 1,5] | 0,6 % | 1,3 % | 2,4 (2,0) |
| Cont-History-Pruning | 16.960 | 4,5 % [4,2, 4,8] | 4,9 % | 4,4 % | 1,5 (1,5) |
| Quiet-Futility | 177.802 | **0,1 %** [0,1, 0,2] | 0,6 % | 0,1 % | 1,6 (1,8) |
| Quiet-SEE | 48.405 | 0,6 % | 0,4 % | 0,5 % | 4,0 (2,2) |

Kontext (FP %):

| Technik | cutNode | allNode | TT-Treffer | kein TT | Tiefe ≤ 3 | Tiefe ≥ 4 |
|---|---|---|---|---|---|---|
| TT-Cutoff | 0,2 | 1,2 | – | – | 0,5 | 0,5 |
| Razoring | – | 3,8 | 2,8 | 4,7 | 4,1 | 1,1 |
| RFP | 2,0 | **18,5** | 2,8 | 2,5 | 4,1 | 0,5 |
| ProbCut | 0,1 | 0,8 | 0,1 | 0,1 | 0,0 | 0,1 |
| LMP | 2,4 | 0,4 | 0,5 | 2,2 | 1,7 | 0,1 |
| Capture-Futility | 2,0 | 0,4 | 0,6 | 1,7 | 1,3 | 0,4 |
| Capture-SEE | 2,0 | 0,8 | 1,0 | 1,9 | 1,6 | 0,4 |
| Cont-History-Pruning | 7,6 | 1,8 | 2,8 | 6,4 | 4,7 | 1,1 |
| Quiet-Futility | 0,7 | 0,1 | 0,1 | 0,2 | 0,9 | 0,1 |
| Quiet-SEE | 1,0 | 0,3 | 0,5 | 1,3 | 1,6 | 0,4 |

Die Muster sind dieselben wie bei SF: RFP an allNodes (SF 12,8 vs 2,7 %, YO 18,5 vs 2,0 %),
Razoring ohne TT-Eintrag (SF 10,4 vs 1,5 %, YO 4,7 vs 2,8 % – schwächer), LMP/History-Pruning an Cut-Knoten
und ohne TT-Eintrag. NMP, ProbCut und Multi-Cut sind wie bei SF praktisch fehlerfrei (Lockerung möglich).
Beyondfish hat mehrere dieser Kontextmuster als Patches getestet (u. a. RFP an allNodes, Razoring nur mit
TT-Eintrag): **in Partien neutral oder negativ** (−2,8 bzw. −3,0…−4,2 Elo, innerhalb des Rauschens). Für YO ist nichts anderes zu erwarten, solange
die Muster gleich sind. Ausnahme, die eigens für YO interessant ist: Quiet-Futility mit 6× niedrigerer FP-Rate
als SF – der Kandidat für eine **Lockerung** (Margin 112·lmrDepth+152 kleiner), da sie in YO viel Spielraum hat.

## 4. Was heißt das?

* **Struktureller Rückstand: keiner.** YO hat die SF-Suche fast tagesaktuell. Neue SF-Patches zu portieren
  bringt im Mittel das, was sie in SF bringen (wenige Elo), wenn überhaupt.
* **Kopfraum der Zugsortierung: gleich wie SF (~20 % Knoten, theoretisch).** Er liegt an Cut-Knoten in
  „welcher Zug schneidet“, also in Wissen, das die Suche nicht hat. Beyondfish fand, dass realistische
  Sortiermodelle davon nur einen kleinen Teil holen. Variante C (nur Schlag-Orakel) misst **−11,1 %**,
  ohne Schach-Knoten **−9,0 %**, ~8× so viel wie bei SF. Die erste Vermutung („schlechte Schläge stehen zu
  weit hinten“) hat sich nach der Korrektur in Abschnitt 7 nicht bestätigt, und ein statischer Patch war
  neutral (Abschnitt 6). Neu dazugekommen: **Knoten im Schach** tragen etwa ein Viertel des Orakel-Kopfraums
  (Sortierung der Ausweichzüge, im Shogi mit Zwischendrops besonders vielfältig). Beides sind Obergrenzen,
  kein Elo-Beweis.
* **Pruning-Kalibrierung: ähnlich SF, also vermutlich nahe am lokalen Optimum der Struktur.** Die
  Schach-Margen passen zufällig ungefähr; Ausnahme Quiet-Futility (zu konservativ).
* **Was wirklich unausgereizt ist: die Parameter.** Fast alle Suchkonstanten (weit über 100) sind Schach-SPSA-Werte.
  SF hat sie mit Millionen Partien auf Schach getunt; für Shogi wurden sie nie optimiert. Ein SPSA-Lauf
  (die Q8/Q10-Platzhalter und `register_tuning_options` deuten auf eine vorbereitete Tuning-Schnittstelle hin,
  die aber leer ist) ist der plausibelste Elo-Hebel. Größenordnung unbekannt; bei SF bringen große SPSA-Runden
  typischerweise einstellige bis niedrige zweistellige Elo.

## 5. Einschränkungen

* Netz Suisho5 (2021, halfkp 256x2-32-32), nicht das aktuelle YO-Standardnetz; andere Netze haben andere
  Bewertungsskalen und damit andere effektive Margen.
* Stellungen aus eigenem Selbstspiel bei 4k Knoten (kein UHO-Äquivalent für Shogi), ein Thread, Hash 16 MB.
* Pruning-Audit vereinfacht: nur gefeuerte Entscheidungen (keine „knapp nicht gefeuert“-Zeilen), keine
  qsearch-Regeln, Verifikation TT-warm (Ersparnis Untergrenze). Mit Stichproben ändert sich die Knotenzahl
  um ~6 % (LMP-Modus sortiert die übersprungenen Quiets anders weiter), deshalb nicht für Knotenvergleiche nutzen.
* Orakel-Elo: kleine Partienzahl, Shogi-Paare sind sehr entschieden (viele 0/2-Paare) → breites KI.

## 6. Nachtrag: Schlagzug-Patch und Hand-Hypothese

**Hypothese (Hand):** Schlechte Schläge schneiden vor allem dann, wenn man den geschlagenen Steintyp noch nicht in
der Hand hat (neue Drop-Möglichkeiten, die SEE nicht sieht). Gemessen in der Schattensuche (`MO_IGNORE=1`,
Modus 1, 150 Stellungen, Tiefe 14, nur Cut-Knoten; `results/cap_hand_stats_d14.txt`):

| schlechter Schlag auf | nicht in Hand: durchsucht / Orakel-Rate | schon in Hand: durchsucht / Orakel-Rate |
|---|---|---|
| alle | 853.235 / 14,7 % | 1.281.447 / 6,6 % |
| Bauer | 142.696 / 2,1 % | 1.049.835 / 2,3 % |
| Lanze | 93.900 / 5,1 % | 12.333 / 11,6 % |
| Springer | 155.890 / 9,6 % | 64.097 / 13,7 % |
| Silber | 195.552 / 12,5 % | 52.963 / 26,0 % |
| Gold | 126.736 / 16,6 % | 49.248 / 24,7 % |
| Läufer | 88.591 / 37,2 % | 43.347 / 44,9 % |
| Turm | 49.870 / 49,0 % | 9.624 / 54,9 % |

Der Gesamteffekt (14,7 vs 6,6 %) ist Simpsons Paradox: Bauern sind fast immer schon in der Hand und schneiden selten.
Innerhalb jedes Typs schneiden Schläge eines **schon vorhandenen** Typs häufiger. Die Hand-Hypothese ist damit
nicht bestätigt. ~~Was trennt, ist der geschlagene Typ (Läufer/Turm 37–55 %, Bauer 2 %).~~ (Diese Typ-Raten
waren fast ganz Ausweichzüge im Schach, z. B. König schlägt schachgebende Figur; siehe Abschnitt 7.) Bei guten Schlägen
gibt es keinen Hand-Effekt (18,0 vs 18,4 %).

**Patch-Varianten** (Build mit `-DCAP_EXP`, Umschaltung `YO_CAPV`; Standard-Build unverändert), Knoten bis Tiefe 14
auf 300 Stellungen gegenüber Stock:

| Variante | Knoten |
|---|---|
| SEE-Schwelle −value/18 − 1 Bauer | +1,8 % [−5,5, +10,0] |
| SEE-Schwelle −value/18 − 3 Bauern | +7,7 % [−2,4, +19,3] |
| Schläge mit Schach immer „gut“ | −0,6 % [−9,8, +8,7] |
| SEE-Schwelle −value/9 | +4,7 % [−6,6, +19,2] |
| **schlechter Schlag auf Läufer/Turm zählt als gut** (V4) | −3,7 % [−11,0, +4,4] |
| wie V4, zusätzlich Silber/Gold | +10,6 % [−2,8, +26,4] |

**Partien V4 vs Stock** (dieselbe Binary, 30k Knoten/Zug, 1200 Eröffnungen aus dem Stellungssatz mit Farbtausch,
Adjudikation wie oben): 2400 Partien, Ptnml [274, 35, 589, 35, 267], **−2,0 Elo [−15,4, +11,4]**.
Neutral, ein Gewinn über +11 Elo ist ausgeschlossen. Wie bei Beyondfish: Der Orakel-Kopfraum bei den Schlägen
(−11 % Knoten) ist mit einer einfachen statischen Regel nicht abzuholen. Kein Patch empfohlen.

## 7. Korrektur: Ausweichzüge im Schach als „schlechte Schläge“ gezählt

Der Klassifikator `MovePicker::last_stage()` (aus dem Beyondfish-Port übernommen) liefert 1 für GOOD_CAPTURE,
2 für GOOD_QUIET und 3 für alles andere. Steht die Seite am Zug im Schach, sortiert der MovePicker in der Stufe
EVASION (Schläge auf den Schachgeber zuerst), ohne Gut/Schlecht-Teilung. Jeder Ausweichzug wurde daher als
„schlechter Schlag“ bzw. „schlechtes Quiet“ gezählt. Die SF-Zahlen aus Beyondfish haben denselben Fehler.
Aufgefallen ist es daran, dass „König schlägt Turm“ der häufigste schneidende „schlechte Schlag“ war.

Nachmessung (300 Stellungen, Tiefe 14, getrennt nach Schach, `results/F_*.stats`):

| | durchsuchte „schlechte Schläge“ an Cut-Knoten | davon Orakelzug | Anteil an allen so gezählten Orakel-Schlägen |
|---|---:|---:|---:|
| Knoten im Schach (Ausweichzüge) | 752.842 | 319.712 (42,5 %) | **92,3 %** |
| Knoten nicht im Schach | 2.683.135 | 26.656 (1,0 %) | 7,7 % |

Außerhalb des Schachs schneiden echte schlechte Schläge selten (Bauer 0,5–1,5 %, Silber/Gold 1–4 %,
Läufer/Pferd 2–8 %, Turm 2–6 %). Die Hand- und die Typ-Tabellen in Abschnitt 6 sind damit überholt. Neue
Orakelvarianten auf denselben 300 Stellungen:

| Variante | Knoten |
|---|---|
| A (alle Nicht-PV-Knoten) | −23,9 % |
| G (wie A, aber nicht an Knoten im Schach) | −18,3 % [−24,9, −11,1] |
| C (nur Schläge) | −11,1 % [−18,5, −2,3] |
| F (nur Schläge, nicht an Knoten im Schach) | −9,0 % [−16,2, −0,9] |

Folgerungen: Der Schlag-Kopfraum außerhalb des Schachs bleibt (−9 %), liegt aber nicht bei „schlechten Schlägen
zu weit hinten“, sondern verteilt sich auf viele Schläge, die einzeln selten schneiden. Deshalb trifft ihn
keine einfache statische Regel (Abschnitt 6: neutral). Knoten im Schach tragen etwa ein Viertel des gesamten
Orakel-Kopfraums. Die Ausweichsortierung (Schläge auf den Schachgeber nach Figurenwert, sonst nur mainHistory +
eine Continuation-History) ist damit der nächste naheliegende Ansatzpunkt.
