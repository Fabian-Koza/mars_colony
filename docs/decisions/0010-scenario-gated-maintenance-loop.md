# ADR-0010: Maintenance loop — scenario-gated integrity, tiered output, repair

Date: 2026-12-05 — Branch `Nafi` — engine 0.4.0-engine, worldbook 1.1

## Context

Spec §8/§10 wants equipment that degrades, malfunctions and requires
repairs — "machines that never break make the LLM a spreadsheet-filler".
But every historical trace (all bot baselines, LLM smokes, the 3D demo) was
recorded under 0.3.0 semantics; any silent state change (new keys in
structures) would break replay verification and make cross-session
comparisons meaningless. ADR-0001 says the engine is pure and deterministic;
this decision must not disturb that.

## Decision

1. **Degradation is scenario data, not default.** A scenario may declare a
   `degradation` block (wear per sol per structure type + `storm_extra`).
   Absent/empty => structures have **no `integrity` key at all** and the
   engine is byte-identical to 0.3.0. Pinned by test
   (`tests/test_maintenance.py::test_baseline4_bot_v2_hash_matches_0_3_reference`
   reproduces the seed-42 bot-v2 final hash `d5e6b6ab…`).
2. **Integrity tiers**: output full at 66+, half (with half inputs) at
   33-65, none at 0-32. Half-tier keeps the machine alive but visibly worse —
   a pressure gradient, not a light switch.
3. **Wear every sol while integrity > 0** (running machines wear, wrecks
   corrode; a machine at 0 stays at 0). Wear applies after output
   bookkeeping. Storms add `storm_extra` wear.
4. **Breakdown is an event, not a removal**: `{"type":"breakdown",
   "structure":id,"sol":n}` fires once at zero; the structure stays on the
   map as a repairable wreck. Trace consumers (narrator, 3D) see visible
   stakes without schema churn.
5. **New verb `repair`** (harness ACTION_TYPES + worldbook 1.1): stand on
   the structure's tile, cost 6 energy, +35 integrity capped at 100.
   Rejections are logged, never raised (ADR-0002): `no_structure_here`,
   `no_degradation`, `structure_healthy`, `insufficient_energy`.
6. Observations expose `integrity` per structure **only when present**, so
   agent-facing observation hashes for old scenarios are unchanged.
7. First scenario: `maint4` = baseline4 + wear (panel/extractor/greenhouse
   all 1/sol, storms +1). The FIRST draft (1/2/3) was unsurvivable by any
   4-agent scripted crew: one mechanic neutralises ~6 wear/sol against a
   ~15/sol demand — measured, not assumed. Tuning to 1/1/1 keeps the
   pressure honest: the non-repairing bot still dies on 5/5 seeds (sols
   82-95, starvation as half-tier output undershoots the ledger), while a
   crew with one mechanic caps 5/5 seeds. Numbers live in the scenario
   file and are asserted against the worldbook text by the guard tests.

## Consequences

- Old traces replay bit-exact (degradation absent); 0.4.0 traces from
  maint4 replay only with >= 0.4.0 (engine version pin in trace header
  already refuses mismatches, ADR-0008).
- Bot v2 has **no repair instinct** — on maint4 its machines drop through
  the half-output tiers and the colony starves (5/5 seeds die sols 82-95
  while still producing at half rate — dying of TIERS, not wrecks).
  Bot v3 (one dedicated mechanic) caps the same 5/5 seeds. That gap is
  the behavioral headroom the LLM agents are meant to fill ("noticed
  integrity dropping, walked over, repaired"). A scripted repair policy
  became bot v3 — never a silent v2 change (baselines must stay frozen).
- The maintenance loop is the template for the remaining §6 verbs:
  scenario-gated state keys, tiered/validated effects, logged rejections,
  event on threshold, engine-first + tests + narrator support per verb.
