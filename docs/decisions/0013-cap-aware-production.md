# ADR-0013: Cap-aware production — machines idle instead of burning into full stores

Date: 2026-12-06 — Branch `Nafi` — engine 0.4.1, worldbook 1.2

> Recorded retroactively (2026-12-07). Primary artifacts: `rules.py`
> extractor/greenhouse guards, the missing-hunk hotfix `136ba57`
> (0.4.1a restored the greenhouse half, which commit `2871d90` had shipped
> without — a dirty checkout had masked it), re-baselined pin in
> `tests/test_maintenance.py` (`d12ad0f4…`).

## Context

Extractor/greenhouse drew inputs and produced output unconditionally. When
a store sat at its cap the machine consumed water/power into nothing:
baseline4 ran production 4/sol == crew draw 4/sol, yet every sol burned
water+power into the clamp. "Sustainable" colonies silently leaked — and
comparisons between worlds with different caps measured the leak, not the
colony.

## Decision

1. Extractor and greenhouse check their OUTPUT store before consuming:
   `if out[res] >= caps[res]: skip (idle)` — including the tier-scaled
   unit math (level-scaled units compared against the cap).
2. Idle machines still wear (ADR-0010 keeps its semantics).
3. This CHANGES dynamics wherever output pins at the cap, so the seed-42
   bot-v2 reference hash is re-baselined (old hash encodes the leak);
   pre-ADR-0013 traces no longer replay bit-identical — this ADR owns that
   trade.

## Consequences

Sustainability now measures true throughput; cap sizing stops being free
performance. `test_greenhouse_idle_at_full_silo` pins the guard.
