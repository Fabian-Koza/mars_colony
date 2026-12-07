# Decision Records (ADRs)

One file per non-trivial, hard-to-reverse decision. Numbered sequentially:
`NNNN-short-slug.md`. Copy `0000-template.md` to start one.

Lifecycle statuses: **Proposed → Accepted / Rejected**, later **Superseded by NNNN**.
Accepted ADRs are never edited — a change of mind gets a new ADR that supersedes
the old one (update the old one's Status line to point at the new number).

| # | Title | Status |
|---|-------|--------|
| [0001](0001-engine-shape-headless-python-tick-engine.md) | Engine shape: headless deterministic Python tick engine | Accepted |
| [0002](0002-agent-interface-text-json-api.md) | Agent interface: text/JSON obs–action API, ≤4 agents | Accepted |
| [0003](0003-tile-granularity-and-spatial-rules.md) | Spatial model: one tile = one room; no-gotchas tile rules | Accepted |
| [0004](0004-terrain-deposit-layering.md) | Split terrain and deposits; finite multi-resource deposits | Accepted |
| [0005](0005-worldbook-and-agent-protocol.md) | Full worldbook in prompt; verbatim history; one repair retry | Accepted |
| [0006](0006-episode-terminal-states.md) | Episode semantics: three terminal states, permanent death | Accepted |
| [0007](0007-scenario-format-declarative-data.md) | Scenarios are declarative data files | Accepted |
| [0008](0008-experiment-protocol.md) | Experiment protocol: paired seeds, versioned artifacts, ≥5 seeds | Accepted |
| [0009](0009-defer-comms-and-private-ownership.md) | Defer inter-agent communication and private ownership | Accepted |
| [0010](0010-scenario-gated-maintenance-loop.md) | Scenario-gated maintenance loop: integrity, tiers, repair | Accepted |
| [0011](0011-workshop-lean-rooms-and-generator.md) | Workshop: lean buildings, craftable generator, room levels | Accepted |
| [0012](0012-storerooms-physical-supply-chain.md) | Storerooms are places: physical supply chain, carried pockets | Accepted |
| [0013](0013-cap-aware-production.md) | Cap-aware production: machines idle instead of burning into full stores | Accepted |
| [0014](0014-medbay-faster-recovery.md) | Medbay: a place that makes recovery faster | Accepted |

Keep the table above current when adding a record.
