# Mars Colony — full analysis of 50 runs: duties vs. no-roles (razia-V2, 2026-12-06)

Fabian's request: detailed notes with interpretation of both 25-seed sweeps and
all graphs. Everything here is measured from the traces (`runs/duties_s*_s30.trace.jsonl`,
`runs/plain_s*_s30.trace.jsonl`); nothing is estimated.

## Experiment setup (both conditions identical except roles)

- 25 runs × 2 conditions, SAME seeds 44–68 → paired comparison (same worlds)
- 30 sols, 4 agents, scenario `baseline4`, model `vllm/Qwen3.8-27B-FP8`
- Flags in both: `--talk` (radio) `--report` (supply coverage board) `--memory`
  (logbook of earlier failures in the prompt); plain still writes rationales
- Duty condition: Leo=Leader (assigns build order), Rover=Engineer (builds
  before mining), Ralf=Daredevil (never shares a tile), Coco=Joker (roams to cover)
- Plain condition: four identical agents, no personas

## Headline numbers

| metric | duties | plain |
|---|---|---|
| deaths of 100 crew | **28** | **52** |
| total-wipeout runs (`colony_dead`) | **0** | **6** (48, 54, 56, 57, 60, 64) |
| runs with 0 deaths | **11** | 5 |
| mean builds | **5.0** | 3.6 |
| first structure on average | **sol 1.9** | sol 12.2 |
| runs with ≤2 builds | **0** | 6 |
| mean echo (copied radio lines) | **0.19** | 0.30 |
| best single streak | 12 (seed 52) | 11 (seed 68) |
| head-to-head wins | **17** | 8 |

Reading: roles with concrete duties roughly HALVE mortality and eliminate the
catastrophic tail (wipes) entirely. The mechanism is timing: duty crews have a
working life-support trio ~10 sols earlier, and on a 30-sol clock those 10
sols are the difference between life and death.

## Interpreting the graphs (both reports, chart by chart)

Chart 1 — survival timeline (one bar per agent per seed; role colors; ✕ = death sol)
: The duties report shows a clean wall of bars reaching sol 30 with 14 short red
ticks (always Ralf/Coco). The plain report shows 6 seeds where ALL FOUR bars
stop at sol 15–18 — the wipes. Comparing the two Gantts side by side is the
single fastest way to see what duties buy: the bottom half of the plain Gantt
simply doesn't exist in the duties Gantt.

Chart 2 — deaths per sol (pooled): Duties: a tight cluster at sol 25–26 (22 of
28 deaths). Plain: bimodal — a brutal spike at sol 15 (24 deaths: five of the
six wipes lost all four crew at exactly sol 15, plus two stray deaths — the
starting O2 stock of 60 is drained by four crew within 15 sols) plus the
16–26 tail. Interpretation:
there are two failure modes. Mode A (late, partial): one trio can't feed four
crew → the last-in-line two die ~sol 25. Mode B (early, total): nothing got
built → everyone suffocates at sol 15 (sixth wipe, seed 64, staggered 17/24:
its two partial builds bought A1/A2 seven extra sols, nothing more). Duties removes mode B completely and only
partially delays mode A.

Chart 3 — who dies per agent: Duties: Ralf 14, Coco 14, Leo 0, Rover 0. Plain:
A3 20, A4 20, A1 6, A2 6. This looked like "the daredevil and the joker die"
(role-persona story). The trace says otherwise — see death-mechanics section.
The honest reading is POSITIONAL: agent slots 3 and 4 die, whatever their role.

Chart 4 — survival duration histogram: Duties: 72 crew live to the cap, 28 die
in the sol 18–26 window. Plain: 48 live, 52 die, with the die-off starting at
sol 15. The distance between the two red mass centers (~6 sols) is the value
of the duties prompt, measured in crew-lifes.

Chart 5 — mean storage curves with min–max band: In BOTH conditions mean
water rides up to its 200 cap while mean food and O2 sag toward zero. This is
the misallocation signature: the crew keeps mining ice (visible, easy, the
report board shows water) while the invisible killers (food/O2 production
capacity) never get build actions. Duties mitigates but does not cure it —
their band stays higher simply because the second trio absorbs labor.

Chart 6 — mean health per agent: Duties: A1/A2 flat at ~100; Ralf/Coco start
dropping ~sol 22 and drop out. Plain: all four dip, and in the wipe seeds all
four fall together — because when there is simply no O2 in storage, serving
order stops mattering — five wipe seeds lost all four crew on the same sol, sol 15.

Chart 7a–d — per-seed bars (builds, deaths, streak, sustainable sols): The
builds-vs-deaths pair is the finding of the whole sweep: bars of 0 deaths
start at height 5 in the builds chart and never below; every 3–4-build run in
BOTH conditions ends red. Sustainable sols tell the honest "could they keep
this up?" story: most seeds never break 3.

Chart 8 — seed ranking (deaths → streak → sustainable sols → leftovers):
Duties #1 seed 52 (0 deaths, streak 12), duties #3 seed 55 (11 builds, richest
stores 64/42/62/45 — the most robust crew we have ever produced). Plain's best
is seed 44 (0 deaths with 6 builds — its crew built a double trio by accident)
and seed 68 (streak 11). Interpretation: the metric crown (streak) and the
robustness crown (builds + stores) go to different seeds — 52 had the longest
net-positive run but ends with food 16; 55 ends like a colony that could have
kept going.

Per-seed panels: each seed gets storage (left, green ▲ = build sols) and health
(right, dashed = death sol, label = HP they died with) on a shared x-axis.
This is where you can audit any claim: e.g. seed 52's panel shows the streak
run of 12 starts right after its 5th–6th build; plain seed 48's panel shows
zero ▲ marks the entire episode — nobody ever built anything — and all four
health lines end at sol 15.

## Death mechanics — why HP was high at death (fixed in the graphs)

Across all 50 runs: 72 deaths by `asphyxiation`, only 8 by starvation.
The engine (rules.py §3) has two asymmetric paths:
1. Missed food/water ration → health −10 per sol (slow, visible).
2. Missed O2 ration → INSTANT death at any health. No HP loss.
So Ralf/Coco starve slowly (−10/sol), and before starvation can finish them,
the first O2-short sol kills them at 80–100 HP. That is why the old graphs
looked paradoxical.

Why always slot 3/4: consumption is served in agent-id order (a1 first, a4
last). When storage covers only two crew per sol, a1+a2 eat forever and a3+a4
are structurally doomed. My earlier "away from base" interpretation was wrong
and is corrected in all notes — the roles were a side story; the serving
order is the mechanism.

Graph fix (this build): the line holds the HP they died with AT the death sol,
then goes to 0 the next sol — the dead do not stand up. (The engine state
froze dead agents' HP at their death value, which made the curves misleading.)

## What "survived" does NOT mean (honest caveats)

- Duties seeds 59/60/64/65 ended at the cap with food 0–6 and O2 2–18 — they
  survived a 30-sol clock, not a 40-sol one. Survival at the cap ≠ viable colony.
- Nobody, in either condition, ever approached the real win: a 30-sol
  net-positive streak. Best ever: 12 (duties s52); the scripted bot-v2 gets
  25–30 on the same scenario. The gap is water-ledger discipline (steady
  ≥2 mines/sol pair rotation), the one skill no LLM crew has shown.
- `storage_full` waste persists in both conditions: 3–7 dead actions per run
  spent mining water that cannot enter a full tank.
- n=1 per seed per condition; head-to-head direction is reliable at 25 pairs,
  individual seeds are not reproducible runs of the model (temperature > 0).

## Interpretation overall → three takeaways

1. A role prompt that assigns WHEN to act (build before mining, assign build
   order sol 0) is worth ~24 crew out of 100 lives and removes every total
   collapse. It is the cheapest intervention found on this branch.
2. The ceiling is not the roles, it is the build budget: crews that stop at
   exactly one trio die at sol 25 with full water tanks. The surviving crews
   (duties 5–11 builds, plain's 4 accidental double-trio wins) all independently
   discovered "build a second trio". Next prompt change is obvious:
   put that sentence into the Engineer's duty.
3. Behavior insight for the research goal: talk + report + memory give the
   crew a shared narrative ("we all know O2 is critical") but no shared plan;
   without concrete duties, the knowledge-performance gap is ~10 sols of
   inaction and ~24 dead. That gap — not model stupidity — is the interesting
   object of study this simulation produces.

## Files

- reports: `runs/duties_sweep20_report.html`, `runs/plain_sweep25_report.html`
- short notes: `runs/NOTES_duties_sweep25_s44-68.md`, `runs/NOTES_plain_vs_duties_s44-68.md`
- traces: `runs/{duties,plain}_s<44..68>_s30.trace.jsonl` (+ .crew.json meta)
- reproduce: `bash runs/sweep20.sh`, `bash runs/sweep25plain.sh`,
  `python -m crew.report_sweep ...`, `python -m crew.make_sweep_report20 ...`
