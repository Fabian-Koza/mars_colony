# Master-Notes: Duties v2, Modell-Bake-off, Langsam-Erstickung (2026-12-08)

Alle Laeufe: 30 Sols, 4 Crew (Leo/blau, Rover/orange, Ralf/rot, Coco/gruen),
talk+report+memory, Modell ausser im Bake-off: vllm/Qwen3.8-27B-FP8.

## 1) Duties v2: das zweite Trio fest im Prompt — DER Durchbruch

Prompt-Aenderung gegenueber v1: Leader-Bauordnung "panel, extractor,
greenhouse — und SOFORT das zweite Panel, zweite Extractor, zweite
Greenhouse. EIN Set deckt nie vier Crew ab." Engineer-Duty: "Höre nie nach
einem Set auf." Joker-Duty: baut zweite Sets mit, wenn Builder stecken.
Daredevil-Duty: nie zu zweit auf einer Kachel + Stopp bei Wasser-Cap.

Ergebnis ueber 25 Seeds (44-68), exakt gepaart mit v1:

| Metrik                | plain | duties v1 | duties v2 |
|-----------------------|-------|-----------|-----------|
| Tode (von 100 Crew)   |  52   |    28     |     6     |
| Seeds mit 0 Toten     |  5/25 |   11/25   |   23/25   |
| Total-Wipes           |   6   |    0      |     1     |
| Builds im Mittel      |  3.6  |   5.0     |   8.1     |
| Bester Streak         |  11   |   12      |   13      |
| Erster Build (Sol)    | 12.2  |   1.9     |   1.7     |

Paarvergleich: v2 gewinnt 20/25 Seeds, v1 4/25, 1 Gleichstand.

Bestaetigung der >=5-Builds-Regel: 6 Seeds erreichen >=10 Builds, und fast
alle 0-Toten-Seeds liegen im Bereich >=6 Builds. Die restlichen 6 Tode:
- Seed 67: Ralf+Coco, Sol 17 (6 Builds — knapp unter der Schwelle)
- Seed 54: EINZIGER Total-Wipe (4 Tode, nur 3 Builds, Sol 17-22) — hier hat
  die Crew die Duty ignoriert: niemand uebernahm die Builder-Rolle.

Success (30er-Streak) erreicht weiterhin kein Seed; bester Streak 13.
Die Distanz zum Erfolg ist jetzt kein Prompt-Problem mehr, sondern eine
Ressourcen-/Skalierungsfrage: selbst 8-9 Builds reichen nicht, um 30 Sols
netto-positiv zu bleiben, wenn 4 Crew dauerhaft 12 O2/Water/Food pro Sol
verzehren.

## 2) Modell-Bake-off (6 Modelle x Seeds 44-46, duties-v2-Prompt)

| Modell (Kurz)   | Tode /12 | Streak | Sols netto | kaputte Antworten | Ende-O2 |
|-----------------|----------|--------|------------|-------------------|---------|
| glm             |    0     |  10.3  |   17.7     |        5          |   78    |
| q27 (bisheriger Default) | 0 |   5.7  |    8.0     |       18          |   34    |
| q4moe           |    0     |   2.0  |    9.0     |       61          |   66    |
| qflash          |    0     |   5.0  |    7.3     |       15          |   47    |
| gemma           |    4     |   5.7  |    6.3     |        4          |   11    |
| mistral (initial)|  12     |   0.0  |    0.0     |      256          |    0    |
| mistral (fixed)  |   0     |   1.0  |   15.7     |        2          |   65    |

GLM-5.3-Flash ist der neue Default-Kandidat: 0 Tode, mit Abstand die
laengsten Netto-Phasen (Streak 10.3 vs. 5.7), sauberste JSON-Ausgabe, hohe
End-Reserven. Dafuer langsamstes Modell (~3x). Q4-MoE ueberlebt, baut aber
kaum Streaks und verhaut 15% der Aktionen (61 invalid) — schwach im
JSON-Folgen. Gemma wischte Seed 46 weg.

WICHTIG — Mistral-Ergebnis war ein BUG in UNSEREM Client, nicht das Modell:
der NoThinkClient schickt chat_template_kwargs enable_thinking=false — das
antwortet der Mistral-Tokenizer pauschal mit HTTP 400. Jeder einzelne
Call (256/256) schlug fehl, die Engine zählte automatisch "wait" — die
Crew stand 13 Sols reglos herum und erstickte. Behoben: Retry ohne den
Parameter + JSON-Fallback aus dem reasoning-Feld.

KORRIGTUR ABGESCHLOSSEN (Seeds 44-46 neu, runs/bake_mistral_s4{4,5,6}):
0 Tode / 12 Crew, 30/30 Sols erreicht, 2 Fallback-Retries in 360 Calls —
der Bug war also wirklich nur der Client. ABER: Mistral bleibt Schlusslicht
beim End-Streak (1.0 vs. GLM 10.3). Die Crew baut frueh und viel (Bauten
11/9/7, max-Streaks 10/13/2), verliert die Netto-Phase spaeter wieder —
sustain_streak am Ende 1/2/0. Urteil: Mistral ist NICHT der Bug-Kandidat,
sondern ein echtes Streak-Problem; GLM bleibt Default-Kandidat.

## 3) Langsam-Erstickung (Engine-Variante, n=5 + Replikation)

Neue opt-in-Regel (scenario baseline4asphy, slow_asphyxia=true): verpasste
O2-Ration kostet 25 HP statt Soforttod; Default-Pfad bitgleich +
deterministisch verifiziert.

Instant-Regel (duties-v2) vs. Variante, Seeds 44-48: 0 Tode vs. 4 Tode
(run1: Seed 45 alle 4, synchron bei HP 0, Sol 18) und in der
Zufalls-Replikation (run2) 2 Tode auf demselben Seed. Die 4-Sol-Rettungsf-
enster wird nicht genutzt: die Crew merkt den HP-Verfall, ändert aber ihr
Verhalten nicht — sie stirbt nur 4 Sols spaeter.

Vorlaeufiges Urteil (n=10 Episodes): Engine-Aenderung NEIN. Das Problem ist
nicht die Todesregel, sondern dass zu spaet/zu wenig gebaut wird — und
genau das behebt duties-v2 bereits. Falls Fabian die Variante will: Code
ist auf razia-V2, Default unveraendert.

## Nebenbefund: Test-Suite auf razia-V2
tests/test_scenarios.py hat 10 Fehlschlaege UNABHAENGIG von allen Aenderungen
dieses Tages (aelterer Fork-Code vs. neuere Engine-Branch-Tests). Betaet
werden die 66 gruenen. Rueckfrage an Fabian: Tests zurueckportieren oder
Branch-Code vorziehen?

## Naechste Schritte
1. GLM-5.3-Flash als --model Default testen (25-Seed-Sweep mit GLM).
2. Duties v3-Idee: Skalaueberschreitung einbauen (bei 2 fertigen Trios:
   Wasservorrat > X -> nur noch Wartung + Nahrung), Ziel 30er-Streak.
3. Seed-54-Analyse (warum die Builder-Duty dort niemand uebernahm).
4. Suite-Frage mit Fabian klaeren.
