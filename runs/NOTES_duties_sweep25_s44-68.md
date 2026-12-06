# Duties sweep × 25 seeds (44–68) — 30 sols (razia-V2, 2026-12-06)

Condition (identical for all 25): duty-roles (`roles_duties.json`) + `--talk`
+ `--report` + `--memory` · scenario `baseline4` · model `vllm/Qwen3.8-27B-FP8`
· 30 sols · 4 agents. Seeds 44–48 from the first sweep, 49–68 new (20 runs,
supervisor `runs/sweep20.sh`, 5 parallel).
Traces: `runs/duties_s<seed>_s30.trace.jsonl` · graphs: `duties_sweep20_report.html`.

Crew: Leo (Leader, blue) · Rover (Engineer, orange) · Ralf (Daredevil, red) ·
Coco (Joker, green).

## Results at a glance (aggregates over 25 seeds / 100 crew)

| metric | value |
|---|---|
| seeds ending at sol cap | 25/25 (no early wipe) |
| deaths | 28 of 100 crew |
| who died | Ralf 14/25, Coco 14/25 — Leo 0, Rover 0 |
| death sol window | 18, 21, 22 (one seed each), cluster: sol 25 ×8, sol 26 ×14 |
| seeds with 0 deaths | 11 (47, 49, 52, 55, 58, 59, 60, 62, 64, 65, 66) |
| herd max (crew on one mining tile) | 1–3 everywhere (no-duties baseline: 14–20) |
| mean echo (radio-line copying) | 0.19 (plain-talk baseline: 0.32) |
| best max streak | 12 (seed 52); success needs 30 consecutive net-positive sols — **no seed wins**; bot-v2 reference: 25–30 |

## The headline: builds ≥ 5 ⇒ everyone lives. Builds ≤ 4 ⇒ Ralf and Coco die.

Zero overlap across all 25 seeds:
- 0-death seeds built 5, 6, 6, 6, 6, 7, 7, 7, 7, 11, 11 structures
- 2-death seeds built 3×11 and 4×3 structures
One trio (panel+extractor+greenhouse = 3 builds) mathematically cannot cover
4 crew: food hits 0 around sol 19–23, O2 around 24–25, health drains, the two
crew that are FURTHEST from base starve/suffocate at sol 25–26. The crews that
survived did what seed 47 first did by accident: a second round of structures
(Rover build sprees — seeds 55 and 66 reached 11 builds: 4 panels + 3 extractors
+ 3 greenhouses + 1 spare).

## Who dies and when (charts 1–4)

- Deaths are 100% position-specific: always Ralf and Coco, never Leo or Rover.
  The engine serves O2/food from storage in agent-id order (rules.py §3,
  a1→a4); when stores cover only two crew, a3/a4 are cut off — Ralf and Coco
  die by asphyxiation at full/near-full HP (instant kill, see death causes
  below). Their away-from-base duties are a contributing story, but the
  ordering artifact is the proximate mechanism.
- The death clock is nearly deterministic: median death sol 26. The early
  outliers (seed 67 @18, 50 @21, 63 @22) all had the trio, so slow starvation
  — earlier deaths there come from food hitting zero sooner (weaker production
  timing), not a different mechanism.
- Survival-duration histogram (chart 4): 72 crew reach sol 30, 28 die in the
  sol 18–26 window.

## Honest caveats (what "survived" does NOT mean)

- Seeds 59, 60, 64, 65 ended with food 0–6 and O2 2–18 in stores: zero deaths
  at the 30-sol cap but they were hours from death — at 40 sols they likely die
  like the rest. Survived-the-cap ≠ self-sustaining (seed 60 had 0 sustainable
  sols all run).
- Nobody reached success (30-sol net-positive streak); best streak 12.
- `storage_full` waste persists: mean water rides the 200 cap (chart 5) while
  food/O2 sag — crew still over-mine the abundant resource.
- Builders concentrate: most seeds have one agent (usually Rover or Leo) doing
  5–11 of all builds; duties produce a designated builder, not real division
  of labor.

## What to do with this (actionable)

1. Put "after the trio, immediately start a SECOND trio" into the Engineer
   duty. The sweep just proved 5+ builds is the survival threshold — this is
   the highest-leverage prompt change available, and n=25 says it beats every
   other lever measured on this branch.
2. Add "stop mining water at cap; switch to food/O2 work" duty line (reclaims
   3–7 dead actions/run).
3. Then re-sweep and chase the 30-sol streak (the actual win condition) —
   that needs steady ≥2-miners/sol pair discipline on water, which no LLM crew
   has shown yet (bot-v2 gets it).

## Best seed ranking (chart 8 + per-seed panels in the HTML)

Scored by: deaths ↑, then max streak ↓, then sustainable sols ↓, then final
food+O2. Full ranking is chart 8; every seed gets its own storage+health panel
with scorecard and rank badge.

| rank | seed | deaths | streak | sust | builds | end W/F/O2/P | note |
|---|---|---|---|---|---|---|---|
| 1 | 52 | 0 | 12 | 14 | 6 | 190/16/26/31 | best streak of the whole sweep |
| 2 | 58 | 0 | 10 | 10 | 7 | 146/18/30/42 | |
| 3 | 55 | 0 | 8 | 15 | 11 | 64/42/62/45 | most builds + richest end stores — most robust |
| 4 | 49 | 0 | 8 | 15 | 7 | 190/40/26/53 | |
| 5 | 47 | 0 | 6 | 8 | 7 | 50/20/28/58 | the original double-trio discovery |

If you weight "would survive a longer run" over raw streak, seed 55 is the real
winner (11 structures, food 42 / O2 62 in stores at cap); seed 52 wins the
streak metric but its margin (food 16) is thin.

## Reproduce

    bash runs/sweep20.sh                                   # 20 new seeds, ~12 min
    python -m crew.report_sweep                            # metrics + table
    python -m crew.make_sweep_report20                     # this HTML report
