# ADR-0014: Medbay — a place that makes recovery faster

Date: 2026-12-07 — Branch `Nafi` — engine 0.5.0-engine, worldbook 1.3

## Context

Recovery so far was placeless: rest always restores +10 energy and any fed
agent heals +1/sol wherever they stand. "Faster recovery" could only be
bought with more sols resting — no spatial decision, nothing to build,
defend, or lose. Fabian's call (2026-12-07): build the medbay. The ADR-0012
lesson applies: a place-based service must earn its energy bill inside the
sol it is used, and must be invisible to worlds that never build one.

## Decision

1. **`medbay`, cost 20 water** (like the greenhouse). One per tile, built
   like any structure (pool or carried pocket). NOT in `UPGRADE_TYPES`:
   the medbay is a service, not a production room — levels have no clean
   meaning for it.
2. **Standing ON a LIVE medbay tile** (integrity > 0 where tracked):
   `rest` restores `MEDBAY_REST_ENERGY = 20` instead of 10, and the fed
   per-sol health regen becomes `MEDBAY_HEAL = 2` instead of +1.
   On-tile, not adjacency — the same convention as repair, so "who is
   where" stays the whole story.
3. **Wear is scenario data** (ADR-0010): workshop5 declares `medbay: 0.5`;
   a wrecked medbay is a floor patch until repaired — the ADR-0010 repair
   loop extends to it for free.
4. **Byte-identity:** no new state keys, no RNG draws, medbay checks are
   pure reads. baseline4/bot v2/seed 42 still reproduces `d12ad0f4…`, now
   pinned a second time inside `tests/test_medbay.py` so any perturbation
   by this feature names itself.
5. **Teaching:** worldbook 1.3 describes the medbay to agents; bots are
   UNCHANGED (v4.x does not build it) — measuring whether LLM crews adopt
   a service building is the next experiment, not this ADR.

## Consequences

Energy becomes spatially planifiable: mid-sol downtime has a price
gradient (walk 2 + rest 0 near the medbay vs blind rest anywhere). Health
starvation-recovery becomes a decision ("walk to the medbay at health 20
or keep mining?"). The renderer adds a MEDBAY kit (cot, IV rig, rooftop
red-cross mast — skyline scale, because wall-mounted signs vanish in the
dollhouse cutaway); minimap red. Version bump 0.5.0: older traces must be
regenerated (deterministic re-runs, seconds) before replay/render.
