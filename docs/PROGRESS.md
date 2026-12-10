# Progress Log

Session log — newest entry first. Every work session ends with an entry here:
what was done, decisions made, what's next, anything left broken.

Format: `## YYYY-MM-DD — <agent> — <one-line summary>`

---

## 2026-12-10 (3) — Hermes — GLM-25-Seed-Sweep: Default-Kandidat bestaetigt

**Done**
- GLM-5.3-Flash x 25 Seeds (44-68, duties-v2, 30 Sols): 25/25 Laeufe fertig,
  0 Fehler. Gepaart gegen q27-duties2 (identische Seeds/Welten):
  Tode 0 vs 6 (kein Seed schlechter), max-Streak 8.84 vs 5.72 (19:4),
  Sust-Sols 16.04 vs 9.48 (23:1), Bauten 12.24 vs 8.12 (23:2).
  Backoff-Eindruck (n=3) auf n=25 bestaetigt — GLM ist klar besser,
  dafuer ~3x langsamer.
- Auto-Finalisierung (glm_finalize.sh) hat Report im Fabian-Layout,
  Paarvergleich, Zip und tmpfiles-Upload ohne Session-Beteiligung erledigt;
  Link an Fabian geliefert (runs/GLM_REPORT_LINK.txt).

**Next**
- Auf Fabians Go: DEFAULT_MODEL in crew/run_crew.py auf GLM stellen.
- Benchmark-Report auf n=25-Arme (GLM, q27) erweitern.
- Ziel 30er-Streak bleibt offen (bester Einzel-Streak siehe Metrics-Datei);
  Duties-v3-Idee (Skalaueberschreitung) als naechster Prompt-Iter.
- Offene Frage: 10 Fehlschlaege in tests/test_scenarios.py — zurueckportieren?

**Broken / known gaps**
- None neu. (tmpfiles-Link ist Einmal-Download — bei Bedarf neu updaten.)


## 2026-12-10 (2) — Hermes — Fabian-Layout adopted, LLM-Benchmark-Report

**Done**
- Fabians eigenen Report-Edit (via tmpfiles-Rueckkanal) 1:1 ins Generator-
  Layout uebernommen: `crew/make_sweep_report20.py` liefert jetzt Chart 2/4
  gestackt nach Crew + vollbreite Health-/Ressourcen-Panels + food gruen
  (Sektionen byte-identisch aus seiner Datei, Browser-Render verifiziert).
- Neues `crew/make_model_benchmark.py`: Modell-Benchmark im selben Layout —
  18 Backoff-Laeufe (6 Modelle x Seeds 44-46), Charts: Modell-Ranking,
  je Metrik ein Balken-Canvas, Streudiagramm streak-vs-Tode pro Lauf,
  Survival-Gantt gruppiert nach Modell, Panels pro Lauf, Modell-Tabelle.
- Ergebnis (n=3/Modell): #1 GLM-5.3-Flash (0/12 Tode, Streak 10.3, Sust 17.7,
  5 ungueltige) — #2 Mistral-Large-4 NACH Client-Fix (0 Tode, Streak 9.7,
  Sust 15.7, 5 ungueltige) — #3 q27 — #4 qflash — #5 q4moe (61 ungueltige) —
  #6 gemma (4 Tode). "Kaputte Antworten" = ungueltige Engine-Aktionen
  (Definition bestaetigt gegen alte Backoff-Tabelle).
- Metrologie-Gate: eingebettetes JS laeuft jetzt durch `node --check`, bevor
  ein Report ausgeliefert wird (Syntaxfehler hatte Chart 1 geschluckt).
- Zip (Benchmark + duties2- und plain-25-Seed-Reports im neuen Layout) via
  tmpfiles geliefert: runs/mars_colony_reports_fab_2026-12-10.zip
  (Download verifiziert). Rueckkanal dokumentiert: er zippt, laedt auf
  tmpfiles.org hoch, schickt Seitenlink.

**Next**
- GLM-25-Seed-Sweep laeuft (5 parallel); danach Paar-Vergleich glm25 vs.
  duties2 und Update des Benchmarks auf n=25 fuer GLM/q27.
- Bei GLM-Bestaetigung: DEFAULT_MODEL in crew/run_crew.py umstellen.
- Duties-v3-Idee (Skalaueberschreitung bei 2 fertigen Trios) entwerfen.
- Offene Frage an Fabian: 10 Fehlschlaege in tests/test_scenarios.py
  zurueckportieren oder ziehen lassen?

**Broken / known gaps**
- Backoff n=3 pro Modell — Mistral-#2 ist ein 3-Seed-Ergebnis; erst mit
  mehr Seeds als stabil betrachten.


## 2026-12-10 — Hermes — Mistral-Korrektur ausgewertet, GLM-25-Seed-Sweep gestartet

**Done**
- Mistral-Korrektur-Laeufe (Seeds 44-46) abgeschlossen und ausgewertet:
  0 Tode / 12 Crew, alle 30 Sols, nur 2 Fallback-Retries in 360 Calls —
  Client-Fix bestaetigt. Aber End-Streak 1.0 (max 10/13/2, enden bei 1/2/0):
  Fruhbau ja, Netto-Phase halten nein. Mistral bleibt Schlusslicht trotz Fix,
  GLM-5.3-Flash bleibt Default-Kandidat. Backoff-Tabelle + Urteil in
  `runs/NOTES_master_duties2_bakeoff_asphyxia.md` aktualisiert.
- Neues Skript `runs/glm_sweep25.sh`: 25 GLM-Laeufe (Seeds 44-68,
  duties-v2, 30 Sols, P5, idempotent) als gepaarter Vergleich gegen die
  q27-Pendants `runs/duties2_s*_s30`. Sweep laeuft (Supervisor-Log:
  `runs/glm_sweep25_supervisor.log`).

**Next**
- Nach Sweep-Ende: `crew/report_sweep.py` auf `runs/glm25_s*.trace.jsonl`,
  Paar-Vergleich glm25 vs. duties2 (Tode, Streak, Builds), Report + Notiz.
- Bei GLM-Bestaetigung: `DEFAULT_MODEL` in `crew/run_crew.py` umstellen.
- Duties-v3-Idee (Skalaueberschreitung bei 2 fertigen Trios) entwerfen —
  Ziel bleibt der 30er-Streak.
- Offene Frage an Fabian weiterhin: 10 Fehlschlaege in
  tests/test_scenarios.py auf diesem Fork zurueckportieren oder ziehen lassen?

**Broken / known gaps**
- `report_sweep.py` ueberschreibt beim Lauf immer
  `runs/duties_sweep_report.json` (Payload-Datei fest verdrahtet) — fuer
  den GLM-Vergleich ggf. Payload-Pfad parameterisieren.


## 2026-12-08 (Nacht) — Hermes — Duties v2, Modell-Bake-off, Langsam-Erstickung

- **Duties v2** (zweites Trio fest im Prompt, `crew/roles_duties2.json`):
  6/100 Tode (v1: 28, plain: 52), 23/25 Seeds ohne Tote, Builds 8.1 im
  Mittel, 20/25 Paar-Siege gegen v1. Report: `runs/duties2_sweep_report.html`.
  Notes: `runs/NOTES_master_duties2_bakeoff_asphyxia.md`.
- **Bake-off** 6 Modelle x 3 Seeds: GLM-5.3-Flash gewinnt deutlich
  (0 Tode, Streak 10.3, sauberstes JSON) — Kandidat fuer neuen Default.
  Mistral-Debakel war ein BUG in `crew/run_crew.py`: chat_template_kwargs
  fuehrt beim Mistral-Tokeniser zu HTTP 400 -> 256/256 leere Antworten ->
  Auto-Wait -> erstickte Crew. Behoben (400-Retry ohne Parameter +
  reasoning-Fallback), Korrektur-Laeufe nachfolgend.
- **Langsam-Erstickung** (`baseline4asphy`, opt-in slow_asphyxia): n=10
  Episodes gegen Instant-Regel — kein Nutzen, Rettungs-Fenster wird nicht
  genutzt. Empfehlung an Fabian: Engine-Default bleibt Soforttod.
- Nebenbefund: die 10 Fehlschlaege in tests/test_scenarios.py bestanden auf
  diesem Fork unveraendert weiter (nicht verursachen, nicht beheben) —
  Rueckfrage an Fabian.


## 2026-12-06 — Hermes — No-roles (plain) 25-seed sweep, paired vs duties (seeds 44–68)

**Done**
- Ran 25 plain runs (same seeds 44–68, 30 sols, same talk/report/memory flags;
  `runs/sweep25plain.sh`). Report tools parameterized (condition label, agent
  names, output path; early-ended runs padded to shared x-axis).
- Plain vs duties (paired, 25/25 head-to-head): plain deaths 52/100 vs 28;
  SIX colony_dead wipes (seeds 48,54,56,57,60,64 — full crew dead by sol 15–18,
  ≤2 builds) vs ZERO for duties; first build sol 12.2 vs 1.9; echo 0.30 vs 0.19;
  duties wins 17/25 head-to-head. Plain's only edge: more variance up top —
  4 of its 8 wins are seeds where the duties crew stopped at exactly 3 builds
  while plain randomly built 5–7. Same a3/a4 death bias, but plain also loses
  a1/a2 (6+6) — nobody anchored at base.
- Write-up `runs/NOTES_plain_vs_duties_s44-68.md`; plain report
  `runs/plain_sweep25_report.html` (same 8 charts + ranking + per-seed panels);
  uploads verified downloadable.

**Next**
- Duties + "second trio immediately" duty → re-sweep both conditions (30 sols)
  and chase the 30-sol success streak.

**Done (later same day)**
- Death-mechanics deep-dive: 72/80 sweep deaths = asphyxiation (instant kill at
  any HP, rules.py §3); consumption served in agent-id order → structural a3/a4
  doom (corrected earlier "base proximity" claim in all notes). Health curves now
  drop to 0 the sol after death (HP-at-death labelled). Full interpretation
  write-up over all 50 runs: `runs/NOTES_full_analysis_s44-68.md`.

**Broken / known gaps**
- None.

## 2026-12-06 — Hermes — Duties sweep: 5 seeds × 30 sols + graph report (5 seeds 44–48)

**Done**
- Ran duty-roles + talk + report + memory on seeds 44–48, 30 sols each
  (`runs/duties_s<seed>_s30.trace.jsonl`). New tooling: `crew/report_sweep.py`
  (metrics JSON + text table) and `crew/make_sweep_report.py` (single-file
  offline HTML with 7 canvas charts: survival Gantt with death sols per agent,
  deaths/sol, health per seed, storage per seed, cumulative builds, herd, streak).
- Findings: duties fixed building (trio at sols 2–10 in every seed) but one
  trio can't feed 4 crew — food 0 @sol 19–23, O2 0 @sol 24–25, and 8/20 deaths,
  ALL Ralf/Coco (the spread/cover agents) @sol 25–26 while builders stayed at
  health ≥90 near base. Seed 47 = 0 deaths because Rover built a second full
  trio (7 builds). New waste: `storage_full` (water capped at 200, crew keeps
  mining — 3–7 dead actions/run). Write-up `runs/NOTES_duties_sweep_s44-48.md`,
  HTML delivered via tmpfiles (verified downloadable).

**Next**
- Encode "second trio" in the Engineer duty; re-sweep.
- Check engine supply rationing near base (systematically favors builders?).
- Verify deposit field richness (scenario knob) vs. consumption for crew-of-4.

**Broken / known gaps**
- None new.

## 2026-12-06 — Hermes — razia-V2 A/B experiment: talk vs plain vs duty-roles (seed 44, 10 sols)

**Done**
- Ran 4 arms (seed 44, 10 sols, baseline4, all `--report --memory`, Qwen3.8-27B-FP8):
  talk / notalk / plain / duties. Tooling: new `crew/compare_arms.py` (builds, herd size,
  echo score, storage per arm) and `--roles PATH` flag in `run_crew.py`.
- **Talk costs action:** talk arm built once (sol 8), notalk started sol 5 and built twice;
  40 radio lines, echo 0.32, chatter about panels never converted to builds.
- **The herd literally blocks building:** builds land on the agent's own tile; all crew pile
  onto one ice tile, so 1–2 of every 2–4 build actions die as `tile_occupied` in all base arms.
- **Duties break the herd (single-factor diff vs. talk arm):** `crew/roles_duties.json`
  (Leader assigns build order/tiles, Engineer builds-before-mines, Daredevil spreads,
  Joker covers) produced the first full survival trio on the branch — panel sol 2, extractor
  sol 4, greenhouse sol 8 — herd_max 7 (vs 14–20), echo 0.0, O2 32 / food 24 (vs 20 / 20).
- Residual pathology: Rover shadows Leo tile-for-tile and fails all 4 own builds; water fell
  to 37 by sol 10 (less mining + extractor draw). Full write-up `runs/NOTES_ab_s44_s10.md`.

**Next**
- Extend duties arm to 30–40 sols: does it survive the water ledger?
- Fix the shadowing (duty text must force tile check against `nearby_agents`).
- Replicate duties across seeds 44/45/46 (n=1 per arm so far — directions consistent, magnitudes not yet defensible).
- Fold seed-44 runs into the logbook (`python -m crew.memory build`) so `--memory` can learn from them.

**Broken / known gaps**
- None new. Arms are single-seed; treat effect sizes as indicative.

## 2026-12-06 — Hermes — razia-V2 branch opened + first full-stack crew session (seed 44)

- Branched `razia-V2` from `origin/razia` (ad4bc06), pushed to GitHub.
- Ran the full Razia stack for the first time on the new branch:
  `python -m crew.run_crew --talk --report --memory memory/logbuch_42_43.json --seed 44 --sols 6 --parallel`
  (roles, model Qwen3.8-27B-FP8, scenario baseline4).
- Outcome: `sol_cap`, 4/4 alive, **nothing built** (base only). Water 36→144 (+28/sol),
  food/O2 -4/sol → O2 would hit zero ~sol 14. Full write-up in `runs/NOTES_s44.md`,
  crew log in `runs/s44_crewlog.txt`, trace `runs/roles_talk_report_mem_s44.trace.jsonl`.
- Key finding: every crew member radios "we need panels/extractors" every sol yet nobody
  ever spends a build action; talk amplifies conformity (all four herd onto ice tile
  (14,16) despite Leo's "let's split up"). Memory logbook showed no behavior change.
- Rendered iso-50m world clip of the run (Nafi marscolony3d via worktree `~/razia/nafi_render`).
- **Next:** test whether talk helps or hurts vs. plain condition at equal sols; consider
  leader-assignment or build-order rules to break the mining herd.
- **Broken / known gaps:** `~/razia/nafi3d` checkout is stale (no `--video-mode iso`);
  used fresh worktree `~/razia/nafi_render` instead.

## 2026-11-30 — Hermes — Bot v2 (success-capable, crew-scaled) + baseline4 4-crew scenario

**Done**
- `marscolony/bots.py`: `scripted_policy_v2` + `new_memory_v2`, selected via
  CLI `run --bot v2` (v1 stays the default so historical sweeps reproduce).
  Coordinates WITHOUT comms (ADR-0009) from shared observables only:
  * Build plan 6P/3E/3G, every prefix power-conserving; survival trio first;
    water-eating surplus (extra E/G) needs a banked reserve (panels exempt —
    cheap storm insurance). Costs mirrored from engine + guard test.
  * Duty rotation: K miners/sol = highest-energy crew on live ice
    (K=4 ramp; ops K = ceil((water_sink+3)/8); K=4 emergency below 30 water).
    3+ bodies on one tile with 2-miner rotation is the energy-neutral
    steady state at exactly 2 mines/sol (the ADR-0006 streak bar).
  * Mining gate `free > 0`, not `free >= yield`: ADR-0006 scores ACTUAL
    mined vs actual draw, so mining exactly the sink at the water cap is
    sustainable — the cap self-regulates (key insight; earlier `>=8` gate
    jammed streaks for free).
  * Bridge: fully-rested off-duty crew pre-position onto the next deposit
    while the hub still has ~24; crew beacon (`crew_at`) pulls stranded
    crew back to the swarm across the memory fog.
- Balance finding (blocking for n=4): baseline ice (4% tiles, 30-70 water)
  feeds 47-232 water within 6 of base; a 4-crew 120-sol episode needs
  ~1100-1300 mined (crew 4/sol + structure inputs 6-9/sol). NO strategy
  survives there — measured every variant dying <= sol 80. Scenario data
  (ADR-0007), not engine, is the right knob.
- New scenario `baseline4`: density 20%, deposits 100-260 — ice FIELDS, not
  lucky tiles; pair-rotation across a field is the skill under test.
- 10-seed validation (42-51, 4 agents, 120 sols, scripted v2): 10/10 reach
  the cap, 0 deaths everywhere, full 6P3E3G build-out on 8/10, MAX streak
  7-30 with **seed 50 = `success`** — first demonstrable win end to end.
  Success bar stays meaningful: even the scripted reference wins ~1/10.
- Observation contract extended (bot-side need, prompt untouched): `caps`
  (colony-shared like storage) and `nearby_agents[].energy` (suit readout).
  Observations are not hashed — old traces replay unchanged.
- `tests/test_bots.py`: 8 tests (cost-mirror guard, power-conserving plan,
  v2-vs-v1 scaling, zero-death survival floor, deterministic `success` on
  seed 50 + replay-clean). Suite 74/74.

**Smoke run (completed same day) — 4-agent LLM episode on baseline4**
- Qwen3.8-Flash-Next-NVFP4, 4 agents, seed 42, 40 sols -> `sol_cap`, all 4
  alive, 0 deaths. End stores healthy (W130 F70 O80 P37) — no thirst spiral
  on the 4-crew world; the balance fix works on a real model too.
- Built 4P/3E/3G (10 structures, near-full plan) in 40 sols.
- Format competence: 160 turns, 0 repair retries, 0 auto-waits; only 5
  invalid actions (3 tile_occupied, 1 no_deposit, 1 deposit_depleted) —
  decision-level, as designed. Worldbook v1.0 transfers to n=4 unchanged.
- But: max streak 3 (16 sustainable sols) — income ~1 mine/sol, never the
  >=2 mines/sol pair discipline. Scripted v2 gets 25 on the same seed. The
  streak bar separates planner quality cleanly: model survives, reference
  bot nearly thrives, nobody wins.
- Replay OK 40/40; header fully attributed (prompt v1.0 75ead4498eba,
  commit fea0bf4, scenario 5841fb89). HTML replay: ~/viz/smoke4-s42.html
  (raw outputs embedded; served via http://<host>:8000/).
- Latency this night ~1 min/decision (vs 10 s median in Nov sweep) —
  a 5-seed 4-crew sweep is 2+ days sequential; parallel per-agent calls
  are the protocol decision to make before any real 4-crew matrix.

**Parallel harness (same day) — commit 9d615f5**
- runner(parallel=True) + CLI/sweep `--parallel`; ThreadPoolExecutor per
  sol, obs snapshots on main thread, actions still resolved agent-id order.
  Test-pinned: parallel vs sequential identical trace digests (offline fake,
  20 ms/call overlap); suite 76/76.
- Live A/B (seed 42, 4 agents, baseline4, 40 sols, same model):
  sequential wall 37m09s vs parallel 12m46s = 2.9x (not 4x — shared-GPU
  continuous batching; 4 in-flight calls serve slower each).
  Both: sol_cap 40, 0 deaths, 0 repair retries, replay-clean, HTML at
  ~/viz/smoke4-s42-par.html.
- Same-seed temp-0 A/B behavior differed measurably (tile_occupied 3 vs 8,
  sustainable sols 16 vs 9, one extra panel) — vLLM batch non-determinism.
  Reconfirms the Nov lesson with n=4: single runs are anecdotes; outcome
  tables need >=5 paired seeds (ADR-0008 stands).

**Next**
- Launch the first paired 4-crew sweep: 5 seeds (42-46) x baseline4 x
  --parallel, 40-60 sols — outcome table + medians/spreads (ADR-0008).
- storm_heavy / depletion at n=4: depletion's fixed map is tuned for 2
  agents ("dries mid-run") — expect it to be lethal; tune or fork a
  4-crew variant if Fabian wants it in the matrix.
- baseline4 tuning is a v1 guess (20%/100-260): if model runs never bank a
  20+ streak, nudge density up; if they cap with huge surplus, tighten.

**Broken / known gaps**
- v2 streak ceiling is pair-desync limited (max 30 = bar, typical 7-25):
  occasional 1-mine sols at hop/rotation seams. Good enough as a reference
  client; perfect play is NOT the point (models must be separable).
- Repo still checked out on `engine`; merge to `fabian` per branch policy
  once Fabian okays the balance change (baseline4 = new scenario, no
  engine-constant changes, `__version__` unchanged -> guidebook untouched).

## 2026-11-26 — Hermes — Smoke run on worldbook v1.0 + 5-seed sweep launched

**Done**
- First live episode on the ADR-0005 harness: Qwen3.8-Flash-Next-NVFP4,
  2 agents, baseline, seed 42, 40 sols -> `sol_cap`, both alive, no deaths.
  Built panel+extractor+2 greenhouses; water pinned at 0 most of the last
  third — alive but mining-to-stay-alive, so 0 sustainable sols (ADR-0006
  distinguishes this from success exactly as designed).
- Format/decision split works on a real model: 80 turns, 0 repair retries,
  0 auto-waits; the only 2 invalid actions were decision-level
  (`tile_occupied` at sols 6/8, never repeated). Median decision latency
  10s, max 144s — now a real metric via sidecar `ts`.
- Pipeline verified: replay OK 40/40; header fully attributed
  (prompt v1.0 hash 75ead4498eba, commit 6f91036, scenario b3d5ec4c99b8);
  HTML replay (smoke-flash.html) structurally checked + delivered via scp.
- Launching the first protocol-conformant sweep (ADR-0008): 5 seeds
  (42-46, shared list) x {baseline, depletion} x 1 model
  (Qwen3.8-Flash-Next), 2 agents, 60-sol ceiling, both scenarios in
  parallel; artifacts in `~/.hermes/cache/scratch/sweep-031/`
  (convention for sweep artifacts still an open item).

**Next**
- On sweep completion: replay all traces, medians+spread outcome table,
  HTML per run, tarball handoff.
- Bot v2 (success-capable) so scripted clients can demonstrate `success`.

**Sweep results (completed same day)**
- 10/10 traces replay hash-clean (0 mismatches). Combined (model =
  Qwen3.8-Flash-Next-NVFP4, 2 agents, 60-sol cap, paired seeds 42-46):
  | scenario  | outcomes              | surv median [range] | peak streak | deaths |
  |-----------|-----------------------|---------------------|-------------|--------|
  | baseline  | 4x sol_cap, 1x dead   | 60 [55-60]          | 4-9         | 2      |
  | depletion | 5x colony_dead        | 49 [41-51]          | 4-12        | 10     |
- All 12 deaths: starvation_or_dehydration; every colony ended with water
  at or near 0 while food stores remained (16-68) — the model consistently
  fails to bank water, dies of thirst with full pantries on depletion.
- Format competence across 1061 agent-turns (589 baseline + 472 depletion):
  9 repair retries total (7+2), 0 auto-waits — decision errors (2-4/run,
  mostly tile_occupied / deposit_depleted) cleanly separable from format
  errors, as designed.
- Instrument validation: depletion is lethal for a strong-but-thirsty
  planner; baseline caps survival. No success anywhere -> the 30-sol
  streak bar still separates thriving from capping (ADR-0006 intent).
- Artifacts: scratch/sweep-031/{baseline,depletion}/ (traces+sidecars+
  html), index.html, bundle scratch/sweep-031-replays.tar.gz (11 files).

**Broken / known gaps**
- Sweep runtime ~5-6h per scenario at live latency; monitor ticks report
  progress from flushed trace lines.

## 2026-11-26 — Fabian + Hermes — ADR-0003..0009 ACCEPTED; engine merged to fabian

**Done**
- Fabian walked through all seven ADRs and accepted them as drafted
  (via the verdict form). Status lines + decisions index flipped to
  Accepted (2026-11-26). PLAN open questions resolved.
- Merge gate met: `engine` (0.3.0-engine + ADR-0005 harness) merged into
  `fabian`.

**Next**
- First real-model episode against worldbook v1.0 (single smoke run, then
  the 5-seed x {baseline, depletion} outcome sweep, ADR-0008 protocol:
  shared seed list, medians+spread).
- Bot v2 (success-capable scripted client) — optional but lets a
  `success` run be demonstrated and visualized end to end.

**Broken / known gaps**
- None new.

## 2026-11-26 — Hermes — ADR-0005 in harness: worldbook file, verbatim history, one repair retry

**Done**
- `marscolony/worldbook.md` (WORLDBOOK-VERSION 1.0): the complete rulebook
  as one versioned file — spatial micro-rules (ADR-0003), deposit rules
  (ADR-0004), costs/rates/thresholds, action schema, reply protocol, one
  worked example. Ad-hoc SYSTEM_PROMPT string is gone. A guard test asserts
  the worldbook's numbers match the engine constants (drift = test failure).
- `harness.py`: `load_worldbook()` (version parsed from file, sha256
  computed — the file is the version source of truth), `prompt_info()`
  attribution block, `validate_action_shape()` mirroring ONLY the engine's
  format-level rejections (invalid_json / unknown_action_type /
  malformed_move / unknown_structure_type).
- ADR-0005 policy in `LLMPolicy`: format-invalid reply -> EXACTLY ONE
  repair retry showing the validation error; second failure -> engine-side
  `wait` + a NOTE next sol telling the agent it was auto-waited (honest
  trace: the sent wait is a real wait). Spatial/resource rejections are
  NEVER retried — they are decision-quality signal owned by the engine.
  Conversation history is now FULL VERBATIM by default (`window=None`;
  the numeric window survives as the deliberate memory-stress variant).
- ADR-0008 attribution completed: trace header gains `prompt_version`,
  `prompt_hash`, `model_id` (null for scripted runs); engine state schema
  is untouched so `__version__` stays 0.3.0-engine and old traces stay
  replayable. Sidecar entries gain per-turn `retries`, `resolved`
  (model/retry/auto_wait) and `attempts[]` (every raw output + rejection
  reason). Sweep results + comparison table gain rty/aw columns — "bad at
  JSON" is now a separate metric from "bad decisions".
- Verified: 66/66 tests (+18); scripted + LLM-style (FakeClient) episodes
  replay hash-clean; two same-seed scripted runs identical over 25 ticks;
  viz renders attempts (JSON parses back, id check, node --check OK).

**Next**
- Fabian's verdict on ADR-0003..0009 (walkthrough delivered 2026-11-26;
  clarify form timed out — status untouched, all seven still Proposed).
- Worldbook edits after acceptance = content change = new prompt_hash and
  a WORLDBOOK-VERSION bump (ADR-0008 freeze policy); first real-model run
  should follow.
- Bot v2 (success-capable scripted client) and the 5-seed outcome sweep
  still queued behind the ADR verdict.

**Broken / known gaps**
- Carry-over: legacy scripted bot cannot reach `success` (bot v2 queued).
- Long-episode context overflow (verbatim history) will need its own ADR
  per ADR-0005 — not hit at <=120 sols.

## 2026-11-25 — Hermes — Engine branch: v0.3 engine implementing ADR-0004..0008

**Done**
- New branch `engine` (from fabian): first ADR-conformant engine build,
  version `0.3.0-engine`. Evolves the M2 kernel rather than rewriting.
- ADR-0004: terrain is passability-only; sparse `deposits` layer, finite
  amounts (mine withdraws, depleted stays revealed), max 2 types/tile;
  ice terrain char retired (old 0.2.x traces now refused at replay with a
  clear version-mismatch message).
- ADR-0006: three terminal outcomes — `colony_dead`, `success`
  (scenario-declared net-positive streak; per-sol balance ledger incl.
  structure inputs; a colony mining to stay alive is NOT self-sustaining),
  `sol_cap` (runner-owned ceiling).
- ADR-0007: `marscolony/scenario.py` loader + bundled scenarios
  `baseline`, `storm_heavy` (stress), `depletion` (fixed 21x17 map: visible
  seam + drying near patch + far ridge = exploration pressure).
  Scenario dict embedded in state; CLI `--scenario` on run/sweep.
- ADR-0008 (engine-side): trace header carries scenario+hash, code_commit,
  ts_start/ts_end; LLM sidecar entries now have per-turn `ts`.
  ADR-0005 worldbook-file + repair-retry deliberately NOT built yet.
- Fixed-map validation lesson: DEFAULT's w/h leak through the merge —
  fixed-map geometry is authoritative (regression test added).
- Verified: 48/48 tests; scripted-bot episodes on all 3 scenarios replay
  hash-clean; depletion kills a built-out colony at sol ~56 (pressure
  works); baseline max sustain streak 6/30 (win is reachable but demands
  more than single build-out — legacy bot cannot win yet, by design:
  `success` should separate thriving from capping).

**Next**
- Fabian accepts/rejects ADR-0003..0009 (engine implements the drafts).
- Worldbook file + one-repair-retry (ADR-0005) in harness; prompt version
  bump protocol; then a 0.3.0 sweep (5 seeds x baseline+depletion) to get
  first outcome-distribution data.
- Bot v2 (optional): mine-marathon/rest cadence + panel doubling so the
  scripted client can demonstrate a `success` run end to end.

**Broken / known gaps**
- Legacy scripted bot dies in most v0.3 baseline seeds (57-110 sols) —
  acceptable for a validation client, but a `success`-capable reference
  bot is still missing.

## 2026-11-25 — Hermes — Drafted foundational ADR set 0003–0009 (Proposed)

**Done**
- Answered Fabian's design questions (tile↔room granularity, resources per
  tile, turn timing real vs in-game) and enumerated the 8 foundational
  decisions still open before the next build phase, with recommendations.
- Drafted ADR-0003…0009 (all **Proposed**, pending Fabian's acceptance):
  0003 one tile = one room + no-gotchas spatial rules; 0004 terrain/deposit
  split with finite, multi-resource deposits (max 2 types/tile); 0005 full
  worldbook in static prompt + verbatim history + one repair retry; 0006
  three terminal states (colony_dead / success / sol_cap), permanent death;
  0007 scenarios as declarative JSON (fixed maps for A/B, procedural for
  robustness); 0008 experiment protocol (paired seeds, >=5, header carries
  code_commit/prompt_hash/scenario_hash/ts, prompt freeze policy);
  0009 comms + private ownership deferred behind their own future ADRs
  (refines 0002, does not supersede it).
- Updated decisions index and PLAN.md open questions.

**Next**
- Fabian reviews 0003–0009 -> flip to Accepted (or amend/reject per ADR).
- Build implied once accepted: deposits layer (world/rules/obs/viz),
  worldbook file + retry-with-feedback in harness, terminal-state split in
  rules, scenario loader + 3 starter scenarios, trace-header fields +
  per-turn timestamps in the LLM log.
- Uncommitted from last session still present (M2/M3 code + docs);
  commit pending Fabian's word.

**Broken / known gaps**
- Nothing new; carry-over: `.llm.jsonl` lacks timestamps (ADR-0008 fix).

## 2026-11-05 — Hermes — First full 6-model sweep: results + per-model HTML

**Done**
- 6-model x seed42 x 2-agent x 40-sol sweep completed; ALL traces replay
  hash-clean (6/6).
- Results: 4/6 models survived all 40 sols with full infrastructure
  (GLM-5.3-Flash, Mistral-Large-4-1T, Qwen3.8-27B, Qwen3.8-Flash-Next).
  Qwen3-Coder-Next: 0 structures built -> both agents starved at sol 29.
  gemma-4-31B: built 5 structures but asphyxiated at sol 30 (O2 economy
  never closed). Deaths always hit BOTH agents the same sol (symmetric
  trajectories in shared world — note for study design).
- Format compliance signal: invalid-action counts range 2 (Qwen3.8-Flash)
  to 8 (Qwen3-Coder); reasons distinguish spatial errors (impassable,
  not_on_ice) from format errors (malformed_move, unknown_action_type).
- Per-model visual HTML generated + copied to /home/operations/viz/
  (one .html per model, raw model outputs embedded); delivery to user via
  scp (confirmed working).
- M5 partially underway: visualizer (viz.py) done; metric suite still thin.

**Next (M4/M5)**
- M4: communication actions + scenario/event design (storms never fired on
  seed 42 — need storm-heavy seeds to measure stress response).
- M5: proper metric suite (efficiency, planning horizon, invalid-reason
  taxonomy); multi-seed matrices (n>=5 seeds/model for any real claim).
- Consider commit + ADR for trace/HTML artifacts location.

**Broken / known gaps**
- Single-seed results are anecdotes, not measurements — treat the table as
  a smoke test of the experimental pipeline (which it now is, end to end).

## 2026-11-05 — Hermes — Trace visualizer (M5 piece) + sweep still running

**Done**
- `marscolony/viz.py` + CLI `visualize`: reads a trace (+ auto-detects the
  raw-LLM sidecar), emits a STANDALONE dark-theme HTML replay (ADR-0001:
  read-only consumer, sim loop untouched). Timeline scrub/play, terrain+
  structures+agents map with legend, storage gauges, storm badge, per-sol
  action verdicts (OK/REJECTED+reason), events/deaths, raw model output
  behind every action.
- Generated + verified: glm-run.html (40-sol GLM sweep episode, 80 raw
  outputs embedded) and qwen-smoke.html. Verified structurally (embedded
  JSON parses, DOM ids complete, node --check OK); local browser unusable
  (missing libnspr4) so no pixel check — user opens HTML directly.
- TraceWriter.tick now flushes per tick (long LLM episodes inspectable
  mid-run).

**In flight**
- 6-model sweep: 1/6 done at last check (GLM alive 2/2, full infra),
  Mistral-Large in progress. On exit: verify replays + comparison table +
  one HTML per model.

**Files for the user**
- /home/operations/.hermes/cache/scratch/glm-run.html
- /home/operations/.hermes/cache/scratch/qwen-smoke.html

## 2026-11-05 — Hermes — M3 LLM harness + model sweep runner

**Done**
- `marscolony/harness.py`: SYSTEM_PROMPT (rules + action JSON schema),
  `render_observation()` (deterministic text view), `extract_action()`
  (tolerant JSON extraction; garbage -> INVALID_JSON action the engine
  LOGS like any invalid action), `OpenAICompatClient` (stdlib urllib,
  temperature 0), `LLMPolicy` (per-agent conversation + sliding window of
  last 8 sols).
- M3 design decisions: (1) action RESULTS are fed back to the model next
  sol ("REJECTED: <reason>") — the M2 bot never saw results; a reasoning
  agent must. (2) raw model text logged verbatim to `<out>.llm.jsonl`
  sidecar; engine trace stays pure. (3) replay determinism independent of
  model sampling (traces record resolved actions).
- `marscolony/experiment.py` + CLI `sweep`: model x seed matrix on identical
  worlds (engine determinism makes cross-model comparison clean); outputs
  comparison table + results.json + per-run traces + raw-output sidecars.
- Runner gained `policy_factory` / `on_results` / `llm_log_path`.
- `tests/test_harness.py`: 12 offline tests (FakeClient, no network):
  parsing, feedback-injection into next prompt, window bounds, multi-agent,
  matrix + table. Suite now 31/31.
- Cloud endpoint confirmed live: api.ai.ustp.host/v1 with the user's 6
  models (GLM-5.3-Flash, Mistral-Large-4-1T, Qwen3-Coder-Next,
  Qwen3.8-27B, Qwen3.8-Flash-Next, gemma-4-31B). Harness is
  model-agnostic via `--model`.

**In flight / next**
- Live smoke run (Qwen3.8-27B, seed 42, 1 agent, 12 sols) — verify, then
  run the full 6-model sweep (2 agents, ~40-60 sols, seeds 42+43) with
  traces kept in scratch; first behavioral comparison table.
- Then M4: scenario/events design (communication actions, storm policy),
  M5 metric analysis.

**Broken / known gaps**
- Live sweep results pending verification of the smoke run.

## 2026-11-05 — Hermes — M2 engine kernel implemented and validated

**Done**
- Kernel design pinned in `docs/notes/m2-kernel-design.md`: 1 tick = 1 sol;
  resources power/water/o2/food (colony-shared, ints); action space v0
  move/mine/build/rest/wait (give/communicate → M4); JSONL trace schema.
- First code in repo, stdlib-only: `marscolony/` — rng.py (splitmix64, RNG
  state inside state dict → pure `step()`), world.py, rules.py (tick engine,
  invalid actions logged not raised), observation.py (radius-3 partial
  observability), bots.py (deterministic scripted survival bot:
  seek→mine→panel→mine→extractor→greenhouse→operated), trace.py (writer +
  deterministic replayer), runner.py (episode harness + offline metrics),
  __main__.py (`python -m marscolony run|replay|metrics`).
- `tests/test_engine.py`: 19 tests — purity, determinism, replay, action
  validation, production math, death conditions, observation contract.
  All pass.
- Validation: seed 42 / 2 agents / 60 sols — two runs byte-identical
  (same sha256), replay OK 60/60 ticks. Sweep 30 seeds × 4 agents ×
  100 sols: 0 crashes, 0 replay mismatches; 10/30 extinctions
  (asphyxiation) from the naive wander bot failing to reach ice —
  legitimate scenario difficulty, good behavioral variance signal.
- Balance tuning: mine yield 5→8 (see design note) so a built-out colony is
  sustainable; extinction must come from decisions, not arithmetic.

**Next**
- M3: LLM harness — observation text builder + JSON action parsing
  (pydantic schemas OK to introduce in the harness, engine stays stdlib),
  run a real model against the same interface the scripted bot uses.
- Consider committing (repo has first code now; untracked: marscolony/,
  tests/; modified docs + AGENTS/PLAN/PROGRESS).

**Broken / known gaps**
- Bot navigation is greedy/naive (no pathfinding) → high early-death rate
  with 4 agents; fine for validation, could improve later.
- Structures visible colony-wide in observations (comms assumption;
  revisit in M4 observability design).

## 2026-11-05 — Hermes — Wayfinder map charted: "Find the Start"

**Done**
- Ran the external wayfinder skill (mattpocock/skills): charted the open
  question — *where does this project start, what are its basic needs, what
  does the roadmap look like* — as a decision-ticket map at
  `.scratch/mars-colony/` (`map.md` + numbered tickets), on new branch `fabian`.
- Reconciled with the sibling session's output the same day: tickets
  *Project vision* and *Deliverable form* recorded resolved (answers = PLAN.md
  vision + engine approach); the engine note's five open decisions graduated
  from fog into tickets 08–11 (language, agent interface, single-vs-multi,
  fidelity+tick).
- Frontier (open, unblocked, unclaimed): Team capability inventory (03),
  Supervisor requirements (04), Agent interface (09), Single-vs-multi (10),
  Fidelity+tick (11).
- First commit on `fabian`: all planning docs + tracker. Team = 3 people +
  1 supervisor recorded in map Notes.

**Next**
- One ticket per session. Cheapest high-value: run 09/10/11 (ADR decisions);
  03 needs all 3 people (checklist ready in ticket body).
- Push `fabian` once `gh` device-flow auth is done.

**Broken / known gaps**
- Vision wording is Fabian's alone so far — the other two must ratify
  (happens at ticket 07 sign-off).

## 2026-11-05 — Hermes — Project defined: LLM behavior sim; engine approach drafted

**Done**
- Vision, goals, non-goals filled in `docs/PLAN.md`: Mars-colony sim whose
  purpose is observing LLM agent behavior; sim = instrument, data = product.
- Roadmap M2–M5 defined (engine kernel → LLM harness → scenarios → analysis).
- New note `docs/notes/simulation-engine-approach.md`: headless deterministic
  tick engine (`state' = f(state, actions)`), observation/action API,
  trace-first logging, layered diagram, minimal-kernel scope, open ADR
  decisions (language, interface format, single vs multi-agent, fidelity,
  tick granularity).

**Next**
- Settle the open decisions above → write first ADRs (0001 engine shape,
  0002 agent interface).
- Then M2: implement engine kernel (first code in repo — only after ADRs).

**Broken / known gaps**
- No ADRs yet; architecture is proposal-level, not accepted.

## 2026-11-05 — Hermes — Engine decisions settled; ADR-0001 & 0002 accepted

**Done**
- Settled the open architecture decisions with Fabian:
  Python · text/JSON obs–action API · multi-agent from day one (max 4) ·
  abstract resource-colony fidelity · headless deterministic tick engine.
- Wrote `decisions/0001-engine-shape-headless-python-tick-engine.md` and
  `decisions/0002-agent-interface-text-json-api.md` (Accepted); updated
  decisions index, PLAN.md (M1 done, open questions trimmed), and the
  approach note.

**Next**
- M2 engine kernel: remaining design details are the trace/log schema,
  minimal resource set + action space, and tick granularity (1 sol vs
  fraction). These can be decided during kernel design/implementation —
  explicit go-ahead from Fabian needed before writing first code.

**Broken / known gaps**
- None.

## 2026-11-03 — Hermes — Claude Code installed & wired in

**Done**
- Installed Claude Code CLI v2.1.317 (native installer → `~/.local/bin/claude`, PATH added to `~/.bashrc`).
- Added `CLAUDE.md` (imports AGENTS.md — no rule duplication).
- AGENTS.md roster updated: Claude Code active, OpenCode still planned.

**Open**
- Claude Code is NOT logged in yet — user must run `claude` → `/login` (or export ANTHROPIC_API_KEY).

## 2026-11-03 — Hermes — Initial scaffolding

**Done**
- Created `AGENTS.md` (agent config + working rules; Hermes active, OpenCode planned).
- Created docs scaffolding: `docs/README.md` (index), `PLAN.md`, `PROGRESS.md`,
  `decisions/` with ADR template, `notes/`.
- Added root `README.md`.

**Next**
- Fill in the vision, goals, and non-goals in `docs/PLAN.md`.
- Decide project form/deliverable; open questions listed at the bottom of PLAN.md.
- Consider `git init` + first commit once the plan has substance.

**Broken / known gaps**
- Plan is a skeleton — vision and goals are placeholders by design.
