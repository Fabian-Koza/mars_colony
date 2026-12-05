# Mars Colony — Plan

> Living document. Update when scope, goals, or priorities change
> (major changes should also get an ADR). Session log lives in PROGRESS.md.

## Vision

A Mars-colony-inspired simulation environment in which LLM agents live and
act, built to **observe and study LLM behavior** under scarcity, stakes, and
surprise. The simulation is the instrument; behavioral data is the product.

## Goals

- [x] Build a headless, deterministic simulation engine (world state + tick
      rules + full trace logging).  # M2, 2026-11-05
- [x] Agent interface layer: observations in, validated JSON actions out.  # M2, 2026-11-05
- [x] LLM harness: run one or more models as colony agents in scenarios.  # M3, 2026-11-05
- [ ] Metrics computed offline from traces (survival, efficiency, planning
      horizon, response to stress events).

## Non-goals

Things we explicitly will NOT do (keeps scope honest).

- Game-quality graphics or real-time play.
- Physical/thermodynamic realism — resources are abstract quantities we
  tune for interesting decisions, not simulated exactly.
- Rendering inside the simulation loop (visualizer, if ever, reads traces).

## Architecture / approach

Headless deterministic Python tick engine: `state' = f(state, actions)` as a
pure function over plain data; modular subsystems (life support, energy,
production, events); agents interact only through a text/JSON
observation/action API, ≤4 agents per run. Decided in
[ADR-0001](decisions/0001-engine-shape-headless-python-tick-engine.md) and
[ADR-0002](decisions/0002-agent-interface-text-json-api.md); rationale and
layer diagram: [notes/simulation-engine-approach.md](notes/simulation-engine-approach.md).

## Roadmap

| Milestone | Scope | Status |
|-----------|-------|--------|
| M0 — Foundation | Repo scaffolding, agent config, docs system | In progress |
| M1 — Planning | Vision, goals, architecture decided and documented | Done (ADR-0001/0002) |
| M2 — Engine kernel | Grid world, tick loop, 1 scripted bot, resources, death conditions, trace log + replay | Done (2026-11-05) |
| M3 — LLM harness | Observation builder, action validator, run a real model in the sim | Done (2026-11-05) |
| M4 — Scenarios & events | Seeded random events (dust storms etc.), scenario configs, multi-agent if decided | Not started |
| M5 — Analysis | Offline metrics from traces, experiment runner, optional trace visualizer | Partial (visualizer + sweep runner done, 2026-11-05) |
| Phase 3 — Interior view | Walkable structure interiors: rooms with walls/ceilings, color-coded function zones (botany green, maintenance blue, storage amber per Fabian's task-manager reference), interior task stations, crew figures scaled to walk inside; cameras that follow agents indoors | Not started (scoped 2026-12-05; refs in docs/notes/ref_*) |

> **Engine branch (2026-11-26):** `engine` branch carries `0.3.0-engine` —
> the first build implementing the draft ADRs 0004–0008 (deposit layering,
> terminal outcomes, declarative scenarios, trace attribution) plus the
> ADR-0005 harness protocol (versioned worldbook file, verbatim history,
> one repair retry). Merges back to `fabian` once the ADRs are accepted.
>
> **4-crew prototype (2026-11-30):** bot v2 (`--bot v2`) is the
> success-capable reference client scaled to crew size; scenario
> `baseline4` exists because baseline ice mathematically cannot feed 4
> agents over 120 sols (see PROGRESS 2026-11-30 for the water-ledger
> measurement). First scripted `success` demonstrated on seed 50.

## Open questions

- M2 kernel design details — RESOLVED (see `notes/m2-kernel-design.md`).
- Foundational design for the next build phase (spatial rules, deposit
  layers, worldbook/memory protocol, episode semantics, scenario format,
  experiment protocol, comms/ownership deferral) — **RESOLVED: ADR-0003…
  0009 accepted by Fabian 2026-11-26**; `engine` branch implements all of
  them and now merges back to `fabian`.
- Add OpenCode to the agent roster — when, and what changes in AGENTS.md?
