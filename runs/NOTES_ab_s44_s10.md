# Session notes — razia-V2, A/B: Talk vs. Plain vs. Pflichten (seed 44, 10 Sols)

Vier Arme, identisch: Seed 44, 10 Sols, `baseline4`, `--report --memory`, Modell
`vllm/Qwen3.8-27B-FP8`. Vergleich mit `python -m crew.compare_arms`.

| Arm | Bedingungen | Bauten | Herde max. | Echo | O2/food Ende |
|-----|-------------|--------|-----------|------|--------------|
| talk | Rollen + `--talk` | 1 (panel) | 14 | 0.32 | 20 / 20 |
| notalk | Rollen, ohne `--talk` | 2 (panel+extractor) | 16 | — | 22 / 20 |
| plain | ohne Rollen, ohne `--talk` | 2 (panel+panel) | 20 | — | 20 / 20 |
| duties | **Rollen mit Pflichten** + `--talk` | **3 (panel+extractor+greenhouse)** | **7** | **0.0** | **32 / 24** |

## Befund 1: Talk kostet Taten
Die Talk-Crew baute erst in Sol 8 überhaupt (1 Bau), die Notalk-Crew ab Sol 5.
Funken ersetzt Bauen: 40 Funktexte, Echo-Grad 0.32 — die Crew redet über Panels
und Extractoren, statt sie zu stellen. Kein Arm wurde `sustainable_sol` in 10 Sols.

## Befund 2: Die Herde blockiert die Bauten wörtlich
Builds landen auf der eigenen Kachel. Alle stehen auf derselben Eiskachel ->
jede zweite Bau-Aktion ist `tile_occupied` (talk 1/2, notalk 2/4, plain 2/4
ungültig). Das Herden-Problem ist kein Nebenbefund mehr, es ist der Build-Engpass.

## Befund 3: Pflichten brechen die Herde (duties = einziger Ein-Faktor-Unterschied zu talk)
`crew/roles_duties.json` (neue Option `--roles`): Leo **ordnet** Bauordnung und
Baukacheln zu, Rover ist **Baumeister** (Bau vor Minen), Ralf **verteilt** sich
(nie zu zweit auf einer Kachel), Coco **springt ein**. Ergebnis:
- erstmals die komplette Überlebens-Triade: panel (sol 2), extractor (sol 4), greenhouse (sol 8) — alle von Leo
- Herdenwert 7 statt 14–20, Echo 0.0 (jeder funkt seine eigene Aufgabe)
- O2 32 und food 24 am Ende — der einzige Arm, in dem die Produktion anfängt zu wirken

## Rest-Pathologie
Rover (Engineer) beschattet Leo: er läuft jedes Mal auf exact Leos Kachel
("I'm at (17,16) which is unoccupied" — falsch, Leo steht dort) und vermasselt
alle 4 eigenen Bauten (`tile_occupied` 3x, `insufficient_water` 1x). Die Arbeitsteilung
entsteht als "Chef baut alles, Ingenieur schaut zu und stört". Wasser fiel auf 37
(weniger Minen + Extractor-Verbrauch) — die Wasser-Bilanz ist das nächste Risiko.

## Grenzen
Je Arm n=1, ein Seed, 10 Sols. Richtungen sind konsistent mit seed-44-6-Sol-Lauf
und mechanisch erklärbar (Kachel-Kollision), aber Effektgrößen noch nicht verräumt.

## Nächste Schritte
- duties-Arm auf 30–40 Sols verlängern: überlebt er die Wasser-Bilanz (37 am Sol 10)?
- Schatten-Bug angehen: Pflicht-Text muss "Kachel NUR wählen, die leer IST — prüfe
  `nearby_agents`" erzwingen, oder Leader weist explizit verschiedene Kacheln zu
- duties über 2–3 Seeds wiederholen (44/45/46), dann Echo-Vergleich talk vs. duties-talk sauber machen
- Logbuch (`crew.memory build`) um seed-44-Läufe erweitern, damit --memory davon lernt
