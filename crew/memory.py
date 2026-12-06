"""Gedächtnis über Läufe hinweg: das Logbuch der Vorgänger-Crews.

Idee in einem Satz: Nach einem Lauf liest dieses Skript den Trace und schreibt
FAKTEN auf (wer starb woran, was wurde wann gebaut). Die nächste Crew bekommt
dieses Logbuch in ihren System-Prompt.

Wichtig für das Experiment:
  * Nur Fakten, kein Rat (wie beim Versorgungsbericht).
  * Nichts davon schreiben wir von Hand -> es ist echtes Lernen aus Läufen,
    kein Prompt-Tuning.
  * Keine Koordinaten: die Test-Crew spielt auf einer anderen Karte (Seed).

Benutzung (im Ordner ~/razia/mars_colony):
    # 1) Logbuch aus fertigen Läufen bauen
    python -m crew.memory build runs/A.trace.jsonl runs/B.trace.jsonl --out memory/log.json
    # 2) Ansehen, was die Crew später im Prompt liest
    python -m crew.memory show memory/log.json
    # 3) Läufe vergleichen (Überlebende, erster Tod, O2-Anlagen bis Sol 10)
    python -m crew.memory table runs/*.trace.jsonl
    # 4) Lauf MIT Gedächtnis
    python -m crew.run_crew --talk --report --memory memory/log.json --seed 44 --sols 40 --parallel
"""

import argparse
import json
import os
from collections import Counter

MAX_MISSIONS = 3            # höchstens so viele frühere Missionen im Prompt
O2_PER_EXTRACTOR = 2        # Regelwerk, wie im Versorgungsbericht
FOOD_PER_GREENHOUSE = 2
# Unter diesem Schlüssel steht in einer build-Aktion der Gebäudetyp
BUILD_KEYS = ("structure", "structure_type", "building")


# ---------------------------------------------------------------------------
# 1) FAKTEN aus einem Trace ziehen
# ---------------------------------------------------------------------------

def _structure_of(action: dict) -> str:
    """Welches Gebäude wollte die build-Aktion bauen?"""
    for key in BUILD_KEYS:
        if isinstance(action.get(key), str):
            return action[key]
    return "unknown"


def _load_names(trace_path: str) -> dict:
    """Namen der Agenten aus der .crew.json neben dem Trace (falls vorhanden)."""
    try:
        with open(trace_path + ".crew.json", encoding="utf-8") as f:
            roles = json.load(f).get("roles") or {}
    except (OSError, ValueError):
        roles = {}
    return {agent: r.get("name") for agent, r in roles.items()}


def mission_facts(trace_path: str) -> dict:
    """Liest einen Trace und gibt die wichtigsten Fakten als dict zurück."""
    names = _load_names(trace_path)
    ticks, end = [], {}
    with open(trace_path, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row.get("kind") == "tick":
                ticks.append(row)
            elif row.get("kind") == "end":
                end = row
    if not ticks:
        raise ValueError(f"Keine Sols im Trace: {trace_path}")

    done = Counter()          # erfolgreiche Aktionen je Typ (mine, build, ...)
    rejected = Counter()      # (Typ, Grund) -> wie oft von der Engine abgelehnt
    builds = []               # [Sol, Gebäudetyp], nur erfolgreiche Bauten
    deaths = []
    empty_sol = {}            # "o2" -> Sol, in dem der Vorrat auf 0 fiel
    previous = {}

    for t in ticks:
        sol = t["tick"]
        for a in t.get("actions") or []:
            action = a.get("action") or {}
            kind = action.get("type", "?")
            if a.get("status") == "ok":
                done[kind] += 1
                if kind == "build":
                    builds.append([sol, _structure_of(action)])
            else:
                rejected[(kind, a.get("reason") or "?")] += 1

        for d in t.get("deaths") or []:
            agent = d.get("agent")
            deaths.append({"agent": agent, "name": names.get(agent),
                           "cause": d.get("cause"), "sol": d.get("sol", sol)})

        # Wann ist ein Vorrat leer geworden? (vorher > 0, jetzt <= 0)
        storage = (t.get("state") or {}).get("storage") or {}
        for res in ("o2", "food"):
            now = storage.get(res)
            if isinstance(now, (int, float)):
                if previous.get(res, 0) > 0 and now <= 0:
                    empty_sol.setdefault(res, sol)
                previous[res] = now

    agents = (ticks[-1].get("state") or {}).get("agents") or []
    first_death = min((d["sol"] for d in deaths), default=None)
    # Produktion VOR dem ersten Tod (bzw. am Ende, wenn niemand starb)
    limit = first_death if first_death is not None else float("inf")
    built_before = [s for sol, s in builds if sol < limit]

    return {
        "source": os.path.basename(trace_path),
        "seed": (ticks[0].get("state") or {}).get("seed"),
        "sols": len(ticks),
        "ended": end.get("reason"),
        "crew": len(agents),
        "alive": sum(1 for a in agents if a.get("alive")),
        "first_death_sol": first_death,
        "deaths": deaths,
        "empty_sol": empty_sol,
        "builds": builds,
        "o2_plants_by_sol10": sum(1 for sol, s in builds if s == "extractor" and sol <= 10),
        "o2_for": O2_PER_EXTRACTOR * built_before.count("extractor"),
        "food_for": FOOD_PER_GREENHOUSE * built_before.count("greenhouse"),
        "done": dict(done),
        "rejected": [[kind, reason, n] for (kind, reason), n in rejected.most_common(3)],
    }


# ---------------------------------------------------------------------------
# 2) Fakten -> Text für den System-Prompt (Englisch, wie der Rest des Prompts)
# ---------------------------------------------------------------------------

def render_log(missions: list) -> str:
    lines = ["MISSION LOG of earlier crews (written automatically from their runs; "
             "facts only; their maps were different from yours):"]
    for i, m in enumerate(missions, 1):
        crew = m["crew"]
        lines.append(f"Mission {i}: {crew} astronauts, {m['sols']} sols.")

        result = f"  Result: {m['alive']} of {crew} survived."
        if m["first_death_sol"] is not None:
            result += f" First death in sol {m['first_death_sol']}."
        lines.append(result)

        for d in m["deaths"]:
            who = f"{d['name']} ({d['agent']})" if d.get("name") else d["agent"]
            lines.append(f"  Death: {who}, cause {d['cause']}, sol {d['sol']}.")
        for res, label in (("o2", "Oxygen"), ("food", "Food")):
            if res in m["empty_sol"]:
                lines.append(f"  {label} storage ran empty in sol {m['empty_sol'][res]}.")

        by_type = {}
        for sol, structure in m["builds"]:
            by_type.setdefault(structure, []).append(sol)
        built = ", ".join(f"{s} x{len(sols)} (sol {', '.join(map(str, sols))})"
                          for s, sols in by_type.items()) or "nothing"
        lines.append(f"  Built: {built}.")

        when = "before the first death" if m["first_death_sol"] is not None else "at the end"
        lines.append(f"  Production {when} (if machines had water and power): "
                     f"oxygen for {m['o2_for']} of {crew} astronauts, "
                     f"food for {m['food_for']} of {crew}.")

        lines.append("  Successful actions: "
                     + ", ".join(f"{k} {v}" for k, v in sorted(m["done"].items())) + ".")
        if m["rejected"]:
            lines.append("  Most often rejected: "
                         + "; ".join(f"{k} x{n} ({r})" for k, r, n in m["rejected"]) + ".")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 3) Logbuch speichern / laden
# ---------------------------------------------------------------------------

def save_log(missions: list, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"missions": missions}, f, indent=2, ensure_ascii=False)


def load_log(path: str) -> list:
    """Die letzten MAX_MISSIONS Missionen aus der Logbuch-Datei."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)["missions"][-MAX_MISSIONS:]


def print_table(paths: list) -> None:
    """Vergleichstabelle für die Auswertung."""
    print(f"{'Lauf':<44} {'Seed':>4} {'Sols':>5} {'lebt':>5} {'1.Tod':>6} {'O2<=S10':>8} "
          f"{'gebaut':>7} {'abgebaut':>9}")
    for path in paths:
        m = mission_facts(path)
        first = m["first_death_sol"] if m["first_death_sol"] is not None else "-"
        sols = str(m["sols"]) if m["ended"] else f"{m['sols']}*"   # * = läuft noch / abgebrochen
        print(f"{m['source'][:44]:<44} {m['seed']!s:>4} {sols:>5} {m['alive']:>3}/{m['crew']} "
              f"{first!s:>6} {m['o2_plants_by_sol10']:>8} "
              f"{m['done'].get('build', 0):>7} {m['done'].get('mine', 0):>9}")
    print("* = Lauf ist NICHT fertig (kein Ende im Trace) -> noch nicht auswerten!")


def main(argv=None):
    p = argparse.ArgumentParser(description="Logbuch (Gedächtnis) für die Mars-Crew")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="Logbuch aus Trace-Dateien bauen")
    b.add_argument("traces", nargs="+")
    b.add_argument("--out", required=True)
    s = sub.add_parser("show", help="Logbuch so anzeigen, wie es im Prompt steht")
    s.add_argument("file")
    t = sub.add_parser("table", help="Läufe vergleichen")
    t.add_argument("traces", nargs="+")
    args = p.parse_args(argv)

    if args.cmd == "build":
        missions = [mission_facts(path) for path in args.traces]
        # Schutz: Ein halber Lauf würde der Crew falsche Fakten beibringen
        # (z. B. "alle überlebt", obwohl der Lauf erst bei Sol 15 war).
        unfinished = [m["source"] for m in missions if not m["ended"]]
        if unfinished:
            raise SystemExit("Abbruch: Diese Läufe sind noch NICHT fertig (kein Ende im Trace):\n  "
                             + "\n  ".join(unfinished)
                             + "\nWarte, bis sie fertig sind (wc -l -> 42 Zeilen bei 40 Sols).")
        save_log(missions, args.out)
        print(render_log(missions[-MAX_MISSIONS:]))
        print(f"\nGespeichert: {args.out}  ({len(missions)} Missionen)")
    elif args.cmd == "show":
        print(render_log(load_log(args.file)))
    else:
        print_table(args.traces)


if __name__ == "__main__":
    main()
