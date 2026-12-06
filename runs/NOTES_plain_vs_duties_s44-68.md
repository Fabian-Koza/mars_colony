# No-roles (plain) × 25 seeds vs Duties × 25 seeds — paired comparison (razia-V2, 2026-12-06)

Both conditions: 25 runs, SAME seeds 44–68, 30 sols, scenario `baseline4`,
model `vllm/Qwen3.8-27B-FP8`, flags `--talk --report --memory`. Only the
roles differ: duty-roles vs `--condition plain` (identical agents, rationale
still requested — fair per d8d1f5b). Traces: `runs/plain_s<seed>_s30.trace.jsonl`.

## Head-to-head (same worlds, different prompt)

| metric | duties | plain (no roles) |
|---|---|---|
| deaths (of 100 crew) | **28** | **52** |
| total-wipeout seeds (colony_dead) | 0 | **6** (48, 54, 56, 57, 60, 64) |
| seeds with 0 deaths | **11** | 5 |
| mean builds per run | **5.0** | 3.6 |
| first build on average at sol | **1.9** | 12.2 |
| runs with ≤2 builds | 0 | 6 |
| mean echo (copied radio lines) | **0.19** | 0.30 |
| best single streak | 12 (s52) | 11 (s68) |
| head-to-head wins (per seed) | **17** | 8 |

## What the plain crews did wrong (and occasionally right)

1. **They never got the buildings up.** First structure averaged sol 12
   (duties: sol 2) — the trio that duties lands by sol 5–10 arrives for plain
   only around sol 13–17 if at all. Six runs built ≤2 structures and the whole
   crew was dead by sol 15–18: the episode ended with `colony_dead` — something
   the duties sweep NEVER produced.
2. **Talk without duties = pure echo chamber.** Echo 0.30 vs 0.19; the plain
   crews radio "we must build!" early (memory logbook makes them say it even
   earlier) and then convert it into action ~10 sols later than duty crews.
3. **Deaths come earlier.** Plain death sols: 24 deaths at sol 15 alone (the
   six wipes) and 52 total in the 15–26 window vs duties' 28 in 18–26. When the
   shortage is severe (total O2 production < crew size), even A1 and A2 die
   (6+6) — storage can't cover anybody and the whole crew asphyxiates within
   a sol or two. The milder seeds reproduce the a3/a4 bias (20+20): the
   agent-id serving order cuts off the last two in line.
4. **But plain has more variance at the TOP too.** Plain's 8 head-to-head wins
   are mostly seeds where the duties crew stopped at exactly 3 builds while a
   plain crew randomly kept building (5–7 builds → 0 deaths: seeds 44, 53, 63,
   68). Duties guarantees the trio and then, too often, STOPS.
   (Seed 68 plain even hit streak 11 with 6 builds — plain's best run.)

## Verdict

Roles with duties are worth it: strictly better floor (no wipes, no 0-build
runs, 17/25 head-to-head wins, first build 10 sols earlier) at a small cost in
variance. The remaining duties weakness is the same one the sweep keeps
showing: stopping after ONE trio — plain accidentally out-builds it when its
agents keep constructing. Combined hypothesis for the next experiment: duties
+ "start a second trio immediately" should dominate both conditions.

## Files

- plain report (same 8 charts + ranking + 25 per-seed panels): `runs/plain_sweep25_report.html`
- duties report: `runs/duties_sweep20_report.html`
- reproduce: `bash runs/sweep25plain.sh` → `python -m crew.report_sweep runs/plain_s*_s30.trace.jsonl runs/plain_sweep_report.json` → `python -m crew.make_sweep_report20 runs/plain_sweep_report.json "no-roles (plain) condition" runs/plain_sweep25_report.html '{"a1":"A1","a2":"A2","a3":"A3","a4":"A4"}'`
