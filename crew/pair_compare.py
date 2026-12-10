# Gepaarter Seed-fuer-Seed-Vergleich zweier Sweep-Payloads (report_sweep-JSONs).
#
#     python -m crew.pair_compare runs/glm25_sweep_report.json \
#         runs/duties2_sweep_report.json "GLM-5.3-Flash" "Qwen3.8-27B"
#
# Druckt pro Metrik (Tode, max-Streak, Sust-Sols, Bauten): Mittelwerte,
# Paar-Differenz und Kopf-an-Kopf-Bilanz (gleiche Seeds = gleiche Welt).
# Schreibt runs/pair_compare.json als Unterlage fuer Notiz/Report.

import json
import sys

METRICS = [("deaths_total", "Tode", False), ("max_streak", "max-Streak", True),
           ("sustainable_sols", "Sust-Sols", True), ("builds_total", "Bauten", True)]


def main(a_path, b_path, a_name="A", b_name="B", out="runs/pair_compare.json"):
    A = {r["seed"]: r for r in json.load(open(a_path, encoding="utf-8"))}
    B = {r["seed"]: r for r in json.load(open(b_path, encoding="utf-8"))}
    seeds = sorted(set(A) & set(B))
    res = {"a": a_name, "b": b_name, "seeds": seeds, "metrics": {}}
    print(f"Vergleich: {a_name} vs {b_name}  ({len(seeds)} gemeinsame Seeds)\n")
    hdr = f"{'Metrik':<12}{a_name:>16}{b_name:>16}{'Differenz':>12}{'K.K.':>10}"
    print(hdr)
    for key, label, higher_better in METRICS:
        va = [A[s][key] for s in seeds]
        vb = [B[s][key] for s in seeds]
        ma, mb = sum(va) / len(va), sum(vb) / len(vb)
        wins_a = wins_b = 0
        for x, y in zip(va, vb):
            if x == y:
                continue
            if (x > y) == higher_better:
                wins_a += 1
            else:
                wins_b += 1
        res["metrics"][key] = {"label": label, "mean_a": round(ma, 2),
                               "mean_b": round(mb, 2),
                               "diff_a_minus_b": round(ma - mb, 2),
                               "wins_a": wins_a, "wins_b": wins_b,
                               "per_seed": {str(s): [A[s][key], B[s][key]]
                                            for s in seeds}}
        print(f"{label:<12}{ma:>16.2f}{mb:>16.2f}{ma - mb:>12.2f}{wins_a:>6}:{wins_b}")
    da = sum(A[s]["deaths_total"] for s in seeds)
    db = sum(B[s]["deaths_total"] for s in seeds)
    res["deaths_total"] = {"a": da, "b": db}
    print(f"\nTode gesamt: {a_name} {da} vs {b_name} {db}  "
          f"(Seed-beste: {sum(1 for s in seeds if A[s]['deaths_total'] <= B[s]['deaths_total'])} von {len(seeds)})")
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Payload: {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
