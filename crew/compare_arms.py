# Vergleichswerkzeug für die razia-V2-Experimente.
#
# Vergleicht LLM-Crew-Läufe (Traces aus run_crew) Arm für Arm und beantwortet
# die Branch-Fragen: Baut die Crew? Herdet sie auf eine Eis-Kachel? Wiederholt
# sie beim Funken (Echo-Kammer)?
#
# Benutzung:
#     python -m crew.compare_arms runs/ab_s44_s10_talk.trace.jsonl \
#                                 runs/ab_s44_s10_notalk.trace.jsonl \
#                                 runs/ab_s44_s10_plain.trace.jsonl

import json
import sys
from collections import Counter


def load(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    header = json.loads(lines[0])
    ticks = [json.loads(l) for l in lines[1:] if json.loads(l)["kind"] == "tick"]
    ends = [json.loads(l) for l in lines[1:] if json.loads(l)["kind"] == "end"]
    return header, ticks, ends[0] if ends else None


def analyze(path):
    header, ticks, end = load(path)
    builds, actions_by_agent = [], {}
    mine_tiles, says = [], []
    sustainable = 0
    max_streak = 0
    for t in ticks:
        sustainable += 1 if t.get("sustainable_sol") else 0
        max_streak = max(max_streak, t["state"]["sustain"]["streak"])
        on_tile = Counter()
        for rec in t["actions"]:
            act = rec["action"] or {}
            a = act.get("type")
            actions_by_agent.setdefault(rec["agent"], Counter())[a or rec["status"]] += 1
            if a == "build" and rec["status"] == "ok":
                builds.append((t["tick"], rec["agent"], act.get("structure")))
            if a == "mine" and rec["status"] == "ok":
                ag = next(x for x in t["state"]["agents"] if x["id"] == rec["agent"])
                mine_tiles.append((ag["x"], ag["y"]))
                on_tile[(ag["x"], ag["y"])] += 1
            if act.get("say"):
                says.append(act["say"].strip().lower())
        # Herdenwert: größter Haufen auf einer Kachel in diesem Sol
    herd = max(Counter(mine_tiles).values()) if mine_tiles else 0
    last = ticks[-1]["state"] if ticks else {}
    uniq = len(set(says))
    return {
        "arm": path.split("/")[-1].replace(".trace.jsonl", ""),
        "end": (end or {}).get("reason", "?"),
        "deaths": sum(t.get("deaths") or 0 for t in ticks),
        "builds": len(builds),
        "build_list": ",".join(f"{a}:{s}" for _, a, s in builds) or "—",
        "sustainable_sols": sustainable,
        "max_streak": max_streak,
        "mine_tiles": len(set(mine_tiles)),
        "herd_max": herd,
        "action_mix": "+".join(f"{k}:{v}" for k, v in
                               sorted(Counter(
                                   sum(actions_by_agent.values(), Counter())).items())),
        "says": len(says),
        "echo": (round(1 - uniq / len(says), 2) if says else None),
        "storage": last.get("storage"),
    }


def main(paths):
    rows = [analyze(p) for p in paths]
    keys = [k for k in rows[0] if k != "build_list"]
    w = max(len(r["arm"]) for r in rows) + 2
    print(f"{'metric':<18}" + "".join(f"{r['arm']:<{w}}" for r in rows))
    for k in keys[1:]:
        print(f"{k:<18}" + "".join(f"{str(r[k]):<{w}}" for r in rows))
    for r in rows:
        print(f"{r['arm']}: Bauten -> {r['build_list']}")


if __name__ == "__main__":
    main(sys.argv[1:])
