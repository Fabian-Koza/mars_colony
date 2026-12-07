# Progress Log

Session log — newest entry first. Every work session ends with an entry here:
what was done, decisions made, what's next, anything left broken.

Format: `## YYYY-MM-DD — <agent> — <one-line summary>`

---

## 2026-12-07 — Hermes — engine 0.5.0: MEDBAY (ADR-0014) + renderer dollhouse cross-ghost + ADR debt closed

**Engine (0.5.0-engine, worldbook 1.3).** New structure `medbay` (cost 20
water, not upgradable). Standing ON a live medbay: `rest` restores +20
energy (vs +10) and fed heal is +2/sol (vs +1). On-tile like repair; dead
medbay = floor patch. Wear is scenario data — w5 declares `medbay: 0.5`.
Byte-identity: no new state keys, no RNG; baseline4/v2/seed-42 still
reproduces `d12ad0f4…`, now pinned AGAIN in `tests/test_medbay.py` so a
regression from this feature names itself. Suite 116/116.
`BUILD_COST_V2` mirror in bots.py updated (mirror test guards it). Bots
UNCHANGED — v4.x does not build medbays; whether LLM crews adopt a service
building is the next experiment (worldbook 1.3 teaches it).
Version bump 0.5.0: pre-0.5 traces must be regenerated (deterministic,
seconds) before replay/render.

**Renderer.** (a) Dollhouse v2: in video modes the NEAR-SIDE cross-axis
walls now ghost at alpha 0.22 (Fabian "we dont need them closed" — the
cross walls were what ate the bean figures at iso-50m; far-side stays
solid for the enclosure read). (b) MEDBAY kit: cot (dark frame + mattress
+ red blanket), IV pole/green bag, ROOFTOP red-cross mast. QA lessons
encoded in code comments: wall-mounted crosses float away with the wall
in the cutaway, and at film distance only skyline-scale crosses read as
crosses; props need contrast against the white floor. Smoke-verified
end-to-end: engine trace with a real medbay (health 40→60 in 10 sols =
+2/sol live) → iso render → vision QA (cross confirmed above skyline).

**Docs debt.** ADR-0011/0012/0013 records written retroactively (they
were shipped with code+tests but never recorded) + new ADR-0014 + README
index rows 0010-0014. Guidebook stamp → 0.5.0; structures table gained
the generator/store/medbay rows it was missing.

**Next:** bot v4.4 (early-water: DEPOSIT_AT vs early storms — 6/11 seeds
die before sol ~105); LLM experiment "does worldbook 1.3 get a medbay
built?"; optional medbay cameo re-film of a w5 seed with the dollhouse v2
renderer.

---

## 2026-12-06b — Hermes — engine 0.4.1a hotfix (missing 0.4.1 hunk) + bot v4.3 REJECTED by ablation

**Worktree note:** Nafi now also lives at `/home/operations/razia/nafi_render`
(git worktree); `~/marscolonycode` stays on the teammate branch `razia-V2`.
The five w5 traces were copied into the worktree's `runs/`.

**Done — 0.4.1a (`136ba57`)**
- ROOT CAUSE of 4 red tests at `2871d90`: the ADR-0013 commit message says
  "extractor/greenhouse never burn into full tank" but only the extractor
  guard was in the commit — the greenhouse hunk stayed uncommitted in the
  previous session's main checkout (suite looked green THERE). Behind it:
  `test_greenhouse_idle_at_full_silo` and BOTH pinned 0.3.0 byte-identity
  hashes failed. Guard restored → hashes reproduce exactly. Lesson: run the
  suite in a CLEAN tree before pinning/committing (a dirty checkout can
  mask a broken commit).
- `trace._git_commit` returned `unknown` inside git worktrees (branch refs
  live in the main gitdir + may be packed) — now resolves via `commondir`
  and `packed-refs`. This was why `test_trace_header_carries_attribution`
  was red only in the worktree. 108/108 green.

**Done — bot v4.3 experiment: REJECTED (patch reverted, lesson kept)**
- Goal (open item from the 5-session log): the base ended 33-40% in all
  five 120-sol runs, never repaired. Built a routine store/base upkeep
  layer in `_logistics_core` below the repair pass. Three variants:
  (a) keeper walks to the low store, (b) on-tile repair whenever due,
  (c) strictly-free gate (pool water >= 20 AND own energy >= 20, on-tile).
- 11-seed A/B (42/44/46/48/50/51/54/56/58/60/62 × 120+240 sols, plain
  v4.2 vs variant (c) — traces `runs/cmp-plain-*` / `cmp-v43-*`):
  plain v4.2 reaches the 120-sol cap on **5/11** seeds, avg survivors 0.73;
  variant (c) — the *gated* one — **2/11**, avg 0.27. Ablation of (b) vs
  (a) proved the regression is the ENERGY BILL, not travel: (b) is
  byte-equal to (a) on the failing seeds. workshop5's water economy is
  knife-edge; any 6-energy spend outside the survival-critical path
  reshuffles the mining schedule and drains the pool -> extractor starves
  -> o2 0 ~10 sols early.
- KEY DATA FOR THE REJECTION: at 240 sols the plain bot NEVER loses a
  store — the existing <=30 collective emergency pulls the crew off duty
  in time (min base 35% across 11 seeds). Preventive upkeep has ZERO
  upside here and a measurable downside. The 33-40% end-of-run base
  integrity is a COSMETIC issue, not a survival one.
- Verdict rule for future bot features: in storeroom worlds, a new
  behavior must pay for its energy inside the same sol it spends it —
  routine maintenance does not qualify; emergency repair does.

**Next**
- Renderer: crew occluded at iso — walls already retract/ghost in video
  dollhouse mode, so reproduce the occlusion on a real frame first;
  candidate fixes: nameplate/ring drawn on top of everything, near-side
  drum ghosting for the octagonal base.
- Film seed 54 (dies 3 sols short) after the visibility fix.
- Bot v4.4 idea from the 11-seed table: 6/11 plain runs die before sol
  105 — the cliff is EARLY water, not late wear. Worth a look at the
  DEPOSIT_AT=40 bank rule against early storms.

---

## 2026-12-05c — Hermes — bot v3 + agent-camera video modes — phase 2b/2c

**Phase note (Fabian):** the observation target is the AGENT, not the world
panorama — every future viz work serves per-agent visibility.

**Done — phase 2b increment 2 (bot v3, maint4 tuned)**
- `bots.py`: scripted_policy_v3 — division of labour: mechanic = id%4==3
  travels to most-broken machine (panels -20 priority), crew mines +
  opportunistic repair (<=45 integrity, <=2 tiles). v2 stays FROZEN as the
  non-repairing scoring reference.
- maint4 wear retuned to panel/ext/gh 1/sol; REPAIR_TRIGGER 66 keeps
  machines in full-output tier.
- Matrix maint4 (4 agents, 120 sols, seeds 42/7/13/50/51):
  v2: colony_dead sols 60-72 every seed, 0 repairs;
  v3: sols 102-107 + 2x sol_cap, 11-24 repairs, 0 breakdowns,
  seed 50 = sol_cap with ZERO deaths. `TestBotV3` pins baseline4 byte-
  identity (d5e6b6ab...) + seed-50 outcome. Suite green (94 tests).

**Done — phase 2c agent cameras (marscolony3d)**
- `--video-mode follow --video-agent N|all`: chase cam per agent
  (behind-follow yaw lerp, terrain clamp on the CAMERA tile), one mp4 per
  agent per render. `--video-mode director`: one mp4 cutting per sol to the
  agent with the most valuable ok-action (repair 3 > build 2 > mine 1).
  `--video-sols N` previews, `--video-cam-dist` distance. Interactive
  equivalent already existed: [4] third / [5] first + Q next agent.
- ROOT CAUSE of "no agent work visible" in every video so far:
  `Agent3D(root parent=None)` in ursina 8.x = DETACHED entity — astronauts
  were literally never in the render tree. Fixed (root -> scene).
  Also scale 1.4 -> 2.0 for readability; HUD video label now driven via
  rig.mode/rig.follow (app.update rewrites hud2 every tick).
- Verified by vision pass: chase frame shows centered humanoid with orange
  accent on agent ring; smoke suite green after fix.

**Next**
- Full-length follow x4 + director renders of maint4 seed 50 v3 (the
  mechanic repairing machines = the money shot) -> deliver via ~/viz.
- 2b remainder: SQLite event log, Plotly dashboard, transport/eat/sleep,
  LangChain/LM Studio driver (§9).

---

## 2026-12-05b — Hermes — ADR-0010 maintenance loop (engine 0.4.0, worldbook 1.1) — phase 2b increment 1

**Done**
- Engine: scenario-gated `degradation` block -> structures carry `integrity`
  0-100; output tiers full 66+/half 33-65/dead 0-32 (half inputs at half
  tier); wear/sol incl. idle corrosion + `storm_extra`; `breakdown` event at
  0; new `repair` action (6 energy, +35, on-tile, 4 logged rejection
  reasons). Observations expose integrity. `scenario.validate()` checks the
  degradation block. New scenario `maint4` (baseline4 + wear).
- **Compatibility pinned by test**: degradation-off world is byte-identical
  to 0.3.0 (bot v2 seed 42 final hash d5e6b6ab… reproduced from real CLI
  run too). 92/92 tests green (16 new in tests/test_maintenance.py).
- A design hole the tests caught: wear-while-running-only made breakdown
  events unreachable (tier-0 machines could never reach 0) -> wear now
  applies whenever integrity > 0.
- Worldbook 1.1 (repair + EQUIPMENT section; guard test passes), guidebook
  stamp -> 0.4.0-engine + changelog, ADR docs/decisions/0010.
- Narrator knows repairs/breakdowns (`repairs`, `breakdowns` columns in
  `compare`); repair-produced "structure" no longer miscounted as a build.
- Headline behavior result, FINAL tuned scenario (seeds 42/7/13/50/51, 4
  agents, 120 sols): baseline4 v2 -> sol_cap 0 deaths (unchanged, hash
  pinned). On maint4: **bot v2 (never repairs) dies on 5/5 seeds (sols
  82-95)** — half-tier output starves the ledger; **bot v3 (v2 + one
  dedicated mechanic + storage-aware triage) caps 5/5 seeds**, 18-25
  repairs, 0 breakdowns, <=1 death. Same seeds, same world: the only
  difference is the maintenance instinct. v3 is byte-identical to v2 on
  non-degradation worlds (pinned hash test).
- Bot v3 (`--bot v3`): mechanic = agent id ending '3'; everyone else keeps
  v2 mining + opportunistic repairs (<=45 integrity within 2 tiles).
  Triage orders machines by what storage is LOW on — the first version
  chased lowest integrity and starved the colony beside 100% power.
- maint4 tuning trail (measured): wear 1/2/3 unsurvivable for any scripted
  4-crew (1 mechanic ~6 wear/sol vs ~15 demand); 1/1/1 gives the clean
  v2-dies / v3-caps separation. Details in ADR-0010.
- 3D: delivered run_fluid.mp4 (interpolated agents, ground rings, 8 f/sol,
  48 s) — verified 42% pixel motion + HUD advance.

**Notes**
- Bot v2 stays frozen (baseline); a repairing bot would be v3, not a silent
  v2 edit — LLM crews are scored against the non-repairing baseline.
- Corrected my own false "10 pre-existing test failures" note in the entry
  below — see CORRECTION there.

**Next (phase 2b continuing)**
- Bot v3 (repair-aware scripted baseline) to sanity-prove maint4 winnable;
  maint4 sweep across seeds; then transport/store verb (spec §6 carry),
  eat/sleep in living quarters, spares as materials.
- SQLite event log + plotly observer dashboard (2a leftovers); LangChain /
  LM Studio driver (2c).

---

## 2026-12-05 — Hermes — marscolony3d: Ursina 3D renderer for engine traces (branch `Nafi`, phase 1 of the 3D spec)

**Done**
- New package `marscolony3d/` (renderer ONLY; engine untouched, ADR-0001 kept:
  sim state flows one way — trace ticks -> scene). Implements spec sections
  2,3,4,5,7,10-phase1: deterministic heightfield terrain w/ craters+rocks+
  mountains, octagonal command centre + 8 facilities at the agreed compass
  layout joined by pressurised corridors, per-building interior kits,
  cutaway roofs (OFF by default; walls ghost to 35% alpha so agents inside
  stay visible), 4 astronaut avatars (blue/orange/green/purple, walk anim,
  nameplate + E/H status), 5 cameras (1-5 keys), day/night cycle,
  engine-driven dust-storm fog, HUD (sol/clock/storage/streak/storm),
  sol stepping + play mode.
- Headless CI smoke: `--smoke OUTDIR` under xvfb captures 6 camera modes,
  exit 0 = healthy. Verified visually per capture. Runnable on this
  headless host: `~/.venvs/ursina3d/bin/python -m marscolony3d --trace T`.
- `--video OUT.mp4` (2026-12-05b): records a WHOLE run — N frames/sol, slow
  300° iso orbit, sun sweeps one day per sol (time-lapse), agent tweens
  disabled (agents3d.INSTANT), ffmpeg libx264 encode. Validated end-to-end
  on a 6-sol stub; full demo run rendering.
- `marscolony/narrate.py` + CLI `narrate`/`compare` (spec §10): trace ->
  markdown narrative (builds, mines, invalids w/ reasons, storms, deaths,
  streak start, per-agent action profile + inferred role) + stats .json;
  `compare --stats a.json b.json ...` prints a side-by-side table. Verified
  on 3 baseline4 bot seeds (42/7/13).
- README documents the ursina-8.3.0 API traps (singleton Ursina, no
  color.color(), procedural Cone/Cylinder, animate_* tweens, linear-fog
  tuple for fog_density, screenshot API, frame-counted smoke steps — time
  delays are useless at 2 fps software GL).

**Notes**
- CORRECTION (same day): an earlier note here claimed 10 tests/test_scenarios
  failures were "pre-existing / interpreter-dependent". WRONG — clean-tree
  runs pass 76/76 on this venv python; the failing set (all scenario-
  consuming classes) matches the shared-DEFAULT contamination bug class
  that was fixed via deepcopy in `_deep_merge`. My branch-switch "check"
  only compared tail lines from the same environment — proves nothing.
  Lesson: to attribute a failure, vary ONE factor and show the diff.
- Flat-shaded look: lit shaders (colored_lights) black out terrain on llvmpipe
  without UVs and generally misbehave headless; phase 1 ships unlit.

**Next (phase 2)**
- §6 interactions (doors/repair/transport) as new engine actions + click targets.
- §8 extended resources (materials, spares, hunger/thirst), SQLite event log.
- LangChain + LM Studio drivers; plotly observer dashboard; third/first
  camera polish (currently clips into building geometry); shadows on real GPU.

---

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
