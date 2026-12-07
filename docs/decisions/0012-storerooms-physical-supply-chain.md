# ADR-0012: Storerooms are places — physical supply chain with carried pockets

Date: 2026-12-06 — Branch `Nafi` — engine 0.4.0-engine, worldbook 1.2

> Recorded retroactively (2026-12-07). Primary artifacts: `rules.py`
> (STORE_TYPES, fetch/deposit), scenario `workshop5`, `tests/` storeroom
> cases, PROGRESS 2026-12-06 entry.

## Context

Through 0.3/0.4.0 water and food were a global radio pool: mine anywhere,
build anywhere, eat anywhere. Logistics were invisible, so "supply chain"
behavior could not emerge in LLM runs — distance, queues and hoarding had
no representation. o2 stays piped (it is the pressure-gradient resource).

## Decision

1. Scenario flag `storeroom` switches water and food to PHYSICAL goods.
2. Agents carry a pocket (`carried`: water/food caps); `fetch` (2 energy,
   up to 8 water + 4 food) and `deposit` (2 energy) work only standing on
   a LIVE storeroom. Storerooms = base + built `store` huts (cost 10).
3. Consumption draws from the carried pocket; build/upgrade prices are
   paid from carried water while standing on the site.
4. Storerooms wear like machines (w5: 0.5/sol); a dead store means nobody
   eats — maintenance pressure now touches the food chain itself.
5. Worlds without the flag are byte-identical (all pocket code guarded by
   `has_storeroom`); pinned hashes still reproduce.

## Consequences

Travel planning, store siting and stock-on-hand become observable agent
decisions. Bot v4.x (fetch/deposit logistics) exists as the reference
ladder rung; the w5 verdict (2026-12-06b): in storeroom worlds any energy
spend must pay for itself within the sol it is spent — this ADR created
that economy.
