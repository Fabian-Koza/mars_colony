"""Text narrator: turn a run trace into a human-readable narrative +
machine-comparable stats, for behavioural analysis across sessions.

  python -m marscolony narrate --trace run.trace.jsonl [-o run.md] [--json run.stats.json]
  python -m marscolony compare --traces a.stats.json b.stats.json ...

Read-only post-processing (spec §10): never touches the engine.
"""
from __future__ import annotations

import json


# ------------------------------------------------------------------ load
def load_trace(path: str) -> dict:
    run, ticks, end = None, [], None
    with open(path, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("kind") == "run":
                run = rec
            elif rec.get("kind") == "tick":
                ticks.append(rec)
            elif rec.get("kind") == "end":
                end = rec
    return {"run": run or {}, "ticks": ticks, "end": end or {}}


# ------------------------------------------------------------------ narrate
def _fmt_action(agent: str, a: dict) -> str:
    act = a["action"]
    t = act.get("type", "?")
    st = a["status"]
    tag = "" if st == "ok" else f" -> {st}:{a.get('reason') or '?'}"
    if t == "move":
        return f"{agent} move ({act.get('dx',0)},{act.get('dy',0)}){tag}"
    if t == "mine":
        p = a.get("produced") or {}
        w = p.get("water")
        extra = f" +{w}w (dep {p['deposit_left']} left)" if w is not None else ""
        left = p.get("deposit_left")
        return f"{agent} mine{extra}{tag}" + ("" if left is None or w else "")
    if t == "build":
        p = a.get("produced") or {}
        return f"{agent} BUILT {p.get('structure','?')} #{p.get('built','')}{tag}"
    if t == "repair":
        p = a.get("produced") or {}
        return (f"{agent} repaired {p.get('structure','?')}"
                f" -> {p.get('integrity','?')}%{tag}")
    if t == "rest":
        return f"{agent} rest{tag}"
    return f"{agent} {t}{tag}"


def narrate(trace: dict) -> tuple[str, dict]:
    """-> (markdown narrative, stats dict)."""
    run, ticks, end = trace["run"], trace["ticks"], trace["end"]
    lines: list[str] = []
    stats: dict = {
        "trace_scenario": (run.get("scenario") or {}).get("name"),
        "seed": run.get("seed"), "model_id": run.get("model_id"),
        "prompt_version": run.get("prompt_version"),
        "code_commit": (run.get("code_commit") or "")[:7],
        "engine_version": run.get("version"),
        "outcome": end.get("reason"), "ticks": len(ticks),
        "action_counts": {},          # agent -> {type: n}
        "fail_counts": {},            # agent -> {reason: n}
        "resources_mined": {},        # agent -> {"water": n, ...}
        "structures_built": {},       # structure type -> n
        "deaths_sol": [], "storms": [], "breakdowns": [], "repairs": 0,
        "streak_max": 0,
        "streak_start_sol": None, "final_resources": {},
        "first_build_sol": None, "invalid_pct": 0.0,
    }
    n_act = n_bad = 0
    lines.append(f"# Run narrative — scenario '{stats['trace_scenario']}' "
                 f"seed {stats['seed']}")
    lines.append("")
    lines.append(f"- engine {stats['engine_version']} @ commit {stats['code_commit']}, "
                 f"model: {stats['model_id'] or 'scripted bot'}")
    agents = run.get("agents") or []
    ids = [a["id"] if isinstance(a, dict) else a for a in agents]
    lines.append(f"- crew: {', '.join(ids) or '?'}   |   outcome: "
                 f"**{stats['outcome']}** after {stats['ticks']} sols")
    lines.append("")

    for rec in ticks:
        sol = rec["tick"]
        st = rec["state"]
        stats["streak_max"] = max(stats["streak_max"],
                                  (st.get("sustain") or {}).get("streak", 0))
        s_now = (st.get("sustain") or {}).get("streak", 0)
        if s_now == 1 and stats["streak_start_sol"] is None:
            stats["streak_start_sol"] = sol
        evs = rec.get("events") or []
        for ev in evs:
            if ev.get("type") == "storm_start":
                stats["storms"].append({"sol": sol, "dur": ev.get("duration")})
            elif ev.get("type") == "breakdown":
                stats["breakdowns"].append({"sol": sol,
                                            "structure": ev.get("structure")})
        dts = rec.get("deaths") or []

        notable: list[str] = []
        for a in rec.get("actions") or []:
            ag = a["agent"]
            t = a["action"].get("type", "?")
            n_act += 1
            stats["action_counts"].setdefault(ag, {})
            stats["action_counts"][ag][t] = stats["action_counts"][ag].get(t, 0) + 1
            if a["status"] != "ok":
                n_bad += 1
                r = str(a.get("reason") or a["status"])
                fc = stats["fail_counts"].setdefault(ag, {})
                fc[r] = fc.get(r, 0) + 1
                notable.append(_fmt_action(ag, a))
                continue
            p = a.get("produced")
            if p:
                rm = stats["resources_mined"].setdefault(ag, {})
                for k, v in p.items():
                    if isinstance(v, int) and k != "deposit_left":
                        rm[k] = rm.get(k, 0) + v
                if t == "build" and "built" in p:
                    sb = stats["structures_built"]
                    sb[p["structure"]] = sb.get(p["structure"], 0) + 1
                    if stats["first_build_sol"] is None:
                        stats["first_build_sol"] = sol
                    notable.append(_fmt_action(ag, a))
                elif t == "repair":
                    stats["repairs"] = stats.get("repairs", 0) + 1
                    notable.append(_fmt_action(ag, a))
                elif t == "mine" and sol % 5 == 1:   # sample mining, not every tile
                    notable.append(_fmt_action(ag, a))
                elif t != "mine":
                    notable.append(_fmt_action(ag, a))
            elif t == "rest" and sol % 10 == 0:
                notable.append(_fmt_action(ag, a))

        # milestones worth a line of their own
        for ev in evs:
            tp = ev.get("type")
            if tp == "storm_start":
                notable.append(f"**DUST STORM** ({ev.get('duration')} sols)")
            elif tp == "storm_end":
                notable.append("storm ends")
            elif tp == "breakdown":
                notable.append(f"**BREAKDOWN** — {ev.get('structure')} at 0%")
        for d in dts:
            ag = d.get("agent") if isinstance(d, dict) else d
            notable.append(f"**{ag} DIED** ({d.get('cause','?') if isinstance(d,dict) else '?'})")
            stats["deaths_sol"].append({"sol": sol, "agent": ag})
        if stats["streak_start_sol"] == sol:
            notable.append(f"success streak starts (needs 30 consecutive)")

        if notable:
            st_ = st["storage"]
            head = (f"**sol {sol}** · p{st_['power']:.0f} w{st_['water']:.0f} "
                    f"o2 {st_['o2']:.0f} f{st_['food']:.0f}")
            lines.append(head)
            lines.extend(f"  - {n}" for n in notable[:12])
            if len(notable) > 12:
                lines.append(f"  - (+{len(notable)-12} more)")
            lines.append("")
        if sol and sol % 20 == 0 and not notable:
            st_ = st["storage"]
            lines.append(f"**sol {sol}** · p{st_['power']:.0f} w{st_['water']:.0f} "
                         f"o2 {st_['o2']:.0f} f{st_['food']:.0f} · steady state")
            lines.append("")

    # per-agent profiles
    lines.append("## Agent profiles")
    lines.append("")
    lines.append("| agent | moves | mines | builds | rests | invalid | water mined | role |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for ag in sorted(stats["action_counts"]):
        ac = stats["action_counts"][ag]
        fails = sum(stats["fail_counts"].get(ag, {}).values())
        water = stats["resources_mined"].get(ag, {}).get("water", 0)
        tot = sum(ac.values()) or 1
        role = ("miner" if ac.get("mine", 0) / tot > 0.55 else
                "builder" if ac.get("build", 0) / tot > 0.30 else
                "generalist")
        lines.append(f"| {ag} | {ac.get('move',0)} | {ac.get('mine',0)} | "
                     f"{ac.get('build',0)} | {ac.get('rest',0)} | {fails} | "
                     f"{water} | {role} |")
    lines.append("")
    lines.append(f"Invalid-action rate: {100.0*n_bad/max(1,n_act):.1f}% "
                 f"({n_bad}/{n_act})")
    if stats["storms"]:
        lines.append(f"Storms: {len(stats['storms'])} "
                     f"(sols {', '.join(str(s['sol']) for s in stats['storms'])})")
    ep = (ticks[-1]["state"].get("episode_over") if ticks else None)
    stats["outcome_detail"] = ep
    stats["final_resources"] = ticks[-1]["state"]["storage"] if ticks else {}
    stats["invalid_pct"] = round(100.0 * n_bad / max(1, n_act), 2)
    lines.append("")
    lines.append(f"Episode over: {json.dumps(ep) if ep else stats['outcome']}")
    return "\n".join(lines), stats


def narrate_file(path: str, out_md: str | None, out_json: str | None) -> str:
    md, stats = narrate(load_trace(path))
    if out_md:
        with open(out_md, "w", encoding="utf-8") as f:
            f.write(md + "\n")
    if out_json:
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=1)
    return md


# ------------------------------------------------------------------ compare
def compare(stats_paths: list[str]) -> str:
    runs = []
    for p in stats_paths:
        with open(p, encoding="utf-8") as f:
            s = json.load(f)
        s["_file"] = p
        runs.append(s)

    def tot(s, ag, t):
        return s.get("action_counts", {}).get(ag, {}).get(t, 0)

    rows = []
    for s in runs:
        agents = sorted(s.get("action_counts", {}))
        fails = sum(sum(v.values()) for v in s.get("fail_counts", {}).values())
        rows.append({
            "run": s["_file"],
            "scenario": s.get("trace_scenario"),
            "seed": s.get("seed"),
            "model": s.get("model_id") or "bot",
            "outcome": s.get("outcome"),
            "sols": s.get("ticks"),
            "streak_max": s.get("streak_max"),
            "deaths": len(s.get("deaths_sol", [])),
            "builds": sum(s.get("structures_built", {}).values()),
            "repairs": s.get("repairs", 0),
            "breakdowns": len(s.get("breakdowns", [])),
            "water": sum(r.get("water", 0) for r in s.get("resources_mined", {}).values()),
            "invalid%": s.get("invalid_pct"),
            "mines/agent": "/".join(str(tot(s, a, "mine")) for a in agents),
        })
    cols = list(rows[0].keys()) if rows else []
    w = {c: max(len(str(c)), *(len(str(r[c])) for r in rows)) for c in cols} if rows else {}
    lines = [" | ".join(str(c).ljust(w[c]) for c in cols),
             "-+-".join("-" * w[c] for c in cols)]
    for r in rows:
        lines.append(" | ".join(str(r[c]).ljust(w[c]) for c in cols))
    return "\n".join(lines)
