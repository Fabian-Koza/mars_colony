# ADR-0011: Workshop — lean buildings, craftable generator, room levels

Date: 2026-12-05 — Branch `engine`/`Nafi` — engine 0.4.0-engine, worldbook 1.1

> Recorded retroactively (2026-12-07): the decision was taken and shipped
> with its tests; this record closes the docs/decisions gap. Primary
> artifacts: `marscolony/rules.py` (UPGRADE_TYPES, MAX_LEVEL), scenario
> `workshop4`, `tests/test_workshop.py`.

## Context

Scenario `workshop` asked whether agents consolidate. Duplication was the
only growth axis: every o2/food unit needed another whole hut. The spec's
"rooms, not machines" (ADR-0003) suggests the room itself should be the
unit of growth, and power had exactly one source (free panel, storm-bound).

## Decision

1. **Levels 1..3 (`MAX_LEVEL`).** The `upgrade` action stands on a machine,
   costs 8 energy + the FULL build price in water again, +10 integrity
   bonus; output and input scale linearly with level. Invalid at level 3 or
   thin stores. Upgradable: panel, extractor, greenhouse.
2. **`generator` (cost 12):** steady +2 power/sol, storm-immune, but paid
   in water up front and wears like any machine. The panel stays free but
   weather-bound — the trade is the agent's to weigh.
3. One big room may replace two small ones; consolidation is a strategy,
   not the plan's default.

## Consequences

Growth is now a curve, not a checkbox; upgrade-vs-build is a real decision
under scarcity. Levels ride inside the existing structure dict (`level`
key, default 1), so 0.3.x semantics are untouched when unused.
