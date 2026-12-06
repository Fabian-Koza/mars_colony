# Extrahiert Messwerte aus duties-Sweep-Traces für Notiz + HTML-Report.
#
# Benutzung:
#     python -m crew.report_sweep runs/duties_s*_s30.trace.jsonl
#
# Druckt eine Text-Tabelle (Tot-Sols, Bauten, Herde, Echo, Speicher) und
# schreibt runs/duties_sweep_report.json (Payload für den HTML-Report).

import glob
import json
import sys
from collections import Counter

RES = ["water", "food", "o2", "power"]


def load(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    head = json.loads(lines[0])
    ticks = [json.loads(l) for l in lines[1:]]
    end = next((t for t in ticks if t["kind"] == "end"), None)
    return head, [t for t in ticks if t["kind"] == "tick"], end


def sweep(path):
    head, ticks, end = load(path)
    seed = head["seed"]
    agents = head["agents"]
    death_sol = {a: None for a in agents}
    health = {a: [] for a in agents}
    stor = {r: [] for r in RES}
    herd, sust, streak, builds_cum, says, build_events = [], [], [], 0, [], []
    action_mix = Counter()
    fail_mix = Counter()
    prev_alive = {a: True for a in agents}
    for t in ticks:
        sol = t["tick"]
        st = t["state"]
        for r in RES:
            stor[r].append(st["storage"][r])
        for ag in st["agents"]:
            health[ag["id"]].append(ag["health"])
        for a in agents:
            ag = next(x for x in st["agents"] if x["id"] == a)
            if prev_alive[a] and not ag["alive"]:
                death_sol[a] = sol
            prev_alive[a] = ag["alive"]
        on_tile = Counter()
        for rec in t["actions"]:
            act = rec["action"] or {}
            action_mix[act.get("type") or rec["status"]] += 1
            if rec["status"] != "ok":
                fail_mix[rec.get("reason") or rec["status"]] += 1
            if act.get("type") == "build" and rec["status"] == "ok":
                builds_cum += 1
                build_events.append({"sol": sol, "agent": rec["agent"],
                                     "structure": act.get("structure")})
            if act.get("type") == "mine" and rec["status"] == "ok":
                ag = next(x for x in st["agents"] if x["id"] == rec["agent"])
                on_tile[(ag["x"], ag["y"])] += 1
            if act.get("say"):
                says.append(act["say"].strip().lower())
        herd.append(max(on_tile.values()) if on_tile else 0)
        sust.append(1 if t.get("sustainable_sol") else 0)
        streak.append(st["sustain"]["streak"])
    uniq = len(set(says))
    return {
        "seed": seed,
        "trace": path,
        "end": (end or {}).get("reason"),
        "deaths_total": sum(v is not None for v in death_sol.values()),
        "death_sol": death_sol,
        "health": health,
        "storage": stor,
        "herd_max": max(herd) if herd else 0,
        "herd": herd,
        "sustainable_sols": sum(sust),
        "first_sustainable_sol": next((ticks[i]["tick"] for i, s in enumerate(sust) if s), None),
        "max_streak": max(streak) if streak else 0,
        "streak": streak,
        "builds": build_events,
        "builds_total": builds_cum,
        "says": len(says),
        "echo": round(1 - uniq / len(says), 2) if says else None,
        "action_mix": dict(action_mix),
        "fail_mix": dict(fail_mix),
        "final_storage": {r: stor[r][-1] for r in RES} if ticks else None,
    }


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    paths = [p for p in argv if not p.endswith(".json")] or \
        sorted(glob.glob("runs/duties_s*_s30.trace.jsonl"))
    out = next((p for p in argv if p.endswith(".json")), "runs/duties_sweep_report.json")
    rows = [sweep(p) for p in paths]
    print(f"{'seed':<6}{'end':<10}{'Tote':<6}{'Tot-Sols':<22}{'Bauten':<8}"
          f"{'sust-Sols':<10}{'max-S streak':<13}{'Herde':<7}{'Echo':<6}{'W/F/O/P Ende'}")
    for r in rows:
        died = ", ".join(f"{a}@{s}" for a, s in sorted(r["death_sol"].items()) if s) or "—"
        fs = r["final_storage"]
        print(f"{r['seed']:<6}{str(r['end']):<10}{r['deaths_total']:<6}{died:<22}"
              f"{r['builds_total']:<8}{r['sustainable_sols']:<10}{r['max_streak']:<13}"
              f"{r['herd_max']:<7}{str(r['echo']):<6}"
              f"{fs['water']}/{fs['food']}/{fs['o2']}/{fs['power']}")
        for b in r["builds"]:
            print(f"    sol {b['sol']:>2}  {b['agent']}  {b['structure']}")
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nPayload: {out}  ({len(rows)} Läufe)")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
