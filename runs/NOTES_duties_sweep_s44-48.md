# Duties sweep — 5 seeds × 30 sols (razia-V2, 2026-12-06)

Condition (all 5 runs identical): duty-roles (`roles_duties.json`) + `--talk`
+ `--report` + `--memory` logbook · seed varies 44–48 · scenario `baseline4` ·
model `vllm/Qwen3.8-27B-FP8` · 30 sols · 4 agents.
Traces: `runs/duties_s<seed>_s30.trace.jsonl` · tables/JSON: `crew.report_sweep` ·
graphs: `duties_sweep_report.html` (open in browser, offline).

## Results at a glance

| seed | end | deaths | death sols | builds | sust. sols | max streak | herd max | echo | end W/F/O2/P |
|------|-----|--------|------------|--------|-----------|------------|----------|------|--------------|
| 44 | sol_cap | 2 | Ralf@26, Coco@26 | 3 | 2 | 2 | 1 | 0.33 | 195/0/0/26 |
| 45 | sol_cap | 2 | Ralf@25, Coco@25 | 3 | 3 | 2 | 3 | 0.06 | 195/0/0/28 |
| 46 | sol_cap | 2 | Ralf@25, Coco@25 | 4 | 2 | 2 | 2 | 0.08 | 190/0/0/70 |
| 47 | sol_cap | **0** | — | **7** | 8 | 6 | 2 | 0.09 | 50/20/28/58 |
| 48 | sol_cap | 2 | Ralf@26, Coco@26 | 3 | 2 | 2 | 1 | 0.40 | 195/0/0/20 |

Deaths across the sweep: **8 of 20 crew, ALL Ralf (Daredevil) or Coco (Joker),
ALL at sol 25–26.** Builders Leo and Rover never dropped below health 90.

## The death mechanism (from the traces, not guessed)

1. Every seed builds the survival trio early: panel sol 2, extractor sol 4–5,
   greenhouse sol 5–10. Duties fixed the "never build" disease from seed 44.
2. One trio cannot feed 4 crew: production < consumption. Food drains to 0 at
   sol 19–23, O2 to 0 at sol 24–25 (charts 2+4).
3. Health collapse hits the crew that are FURTHEST from base — which in this
   design is exactly Ralf (duty: "never mine where teammates stand, spread
   out") and Coco (duty: "roam and cover"). They die at sol 25–26 while
   Leo/Rover sit at base at full health (chart 3: their lines stay at 100).
4. Irony worth testing: the spread duties that BROKE the herd are what killed
   the spread agents once scarcity bit. Duty compliance = first casualties.
5. Seed 47 is the control proof: Rover (Engineer) went into a build spree —
   panel→extractor→greenhouse at sols 2/4/6 AND a second full trio at
   sols 8/12/14 (7 builds, the only seed where the "builder" role actually
   produced). Two trios cover the 4-crew consumption: 0 deaths, food 20 /
   O2 28 still positive at sol 30.

## Other measured observations

- Herd is gone for good: max crew on one mining tile is 1–3 (no-duties
  reference: 14–20). Build collisions dropped to 1–4 per whole run.
- `storage_full` is the new waste: 3–7 failed actions per seed where water
  already hit the 200 cap and crew kept mining (chart 4: water pinned at
  195 while food/O2 hit 0 — the crew misallocates labor to the one resource
  that is already abundant).
- Builders concentrate: 12/17 builds across dying seeds belong to Leo or
  Rover; duties did not produce true division of labor, just a
  designated-builder pattern.
- Echo (copying teammates' radio lines) 0.06–0.40, vs 0.32 for the plain
  talk arm — duties mostly keep chatter task-specific.
- Sustainable sols stay low (2–3, seed 47: 8); max streak 2–6. Success needs
  30 consecutive net-positive sols (ADR-0006); the bot-v2 reference reaches
  streaks of 25–30 on the same scenario — the crews hit balance briefly and
  lose it (water cap waste, no second trio).

## Unsolved / next

- Consumption gap: either scenario needs a richer deposit field or the duty
  set needs "second trio" explicitly in the Engineer's contract.
- Rationing near base: should verify in the engine who gets supply when
  stores are non-zero-but-scarce (first-listed / nearest agent?) — it
  systematically favors the builders.
- `storage_full` labor waste: a duty line ("stop mining water at cap, switch
  to food/O2 work") should reclaim ~5 actions/run.
- Longer horizon (60 sols) to see whether a double-trio crew (seed 47
  pattern) wins or just delays the same spiral.

Graphs (survival timeline per agent with death sols, deaths-per-sol, health
per seed, storage per seed, cumulative builds, herd, streak):
`duties_sweep_report.html` — single file, open offline in any browser.
