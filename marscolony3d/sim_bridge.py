"""Load engine truth: replay a trace .jsonl (or live-step a scenario).

The engine is imported read-only. A TraceSource yields one snapshot dict
per sol in exactly the shape the renderer needs.
"""
import json


class TraceSource:
    """Replays an engine trace file tick by tick."""

    def __init__(self, path):
        self.meta, self.ticks = None, []
        with open(path, encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if rec["kind"] == "run":
                    self.meta = rec
                elif rec["kind"] == "tick":
                    self.ticks.append(rec)

    def snapshot(self, i):
        rec = self.ticks[max(0, min(i, len(self.ticks) - 1))]
        st = rec["state"]
        return {
            "sol": st["tick"],
            "grid": st["grid"],
            "storage": st["storage"],
            "caps": st.get("caps") or {},
            "deposits": st.get("deposits", {}),
            "structures": st["structures"],
            "agents": st["agents"],
            "weather": st["weather"],
            "sustain": st.get("sustain") or {},
            "episode_over": st["episode_over"],
            "events": rec["events"],
            "deaths": rec["deaths"],
            "actions": rec["actions"],
        }

    def __len__(self):
        return len(self.ticks)
