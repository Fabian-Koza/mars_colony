"""ADR-0010 maintenance loop: integrity, tiered output, breakdown, repair.
Includes the compatibility pin: with degradation DISABLED, engine 0.4.0
must be byte-identical to the 0.3.0 reference run (demo seed 42 bot v2)."""

import json
import os
import re
import tempfile
import unittest

from marscolony import scenario as scen
from marscolony import rules
from marscolony.observation import observation
from marscolony.rules import step
from marscolony.runner import run_episode
from marscolony.trace import replay
from marscolony.world import make_state

MAINT = "maint4"


def act(agent, **action):
    return {"agent": agent, "action": action}


def tmp(name="t.jsonl"):
    return os.path.join(tempfile.mkdtemp(), name)


def _world(integrity=None, storage=None):
    """Single-agent maint4 world with one extractor at (9,6)."""
    sc = scen.load(MAINT)
    st = make_state(1, ["a1"], sc)
    st["agents"][0]["x"] = st["agents"][0]["y"] = 9
    st["structures"] = [{"id": "s2", "type": "extractor", "x": 9, "y": 6}]
    if integrity is not None:
        st["structures"][0]["integrity"] = integrity
    st["storage"].update(storage or {"power": 20, "water": 60,
                                     "o2": 20, "food": 60})
    return st


class TestBackCompat(unittest.TestCase):
    """Degradation OFF must leave the 0.3.0 world byte-identical."""

    def test_no_integrity_field_without_degradation(self):
        for sc in (scen.load("baseline4"), scen.load("baseline")):
            st = make_state(3, ["a1"], sc)
            self.assertNotIn("integrity", st["structures"][0])
            st, rep = step(st, [act("a1", type="wait")])
            self.assertNotIn("integrity", rep["state"]["structures"][0])
            obs = observation(st, "a1")
            self.assertNotIn("integrity", obs["structures"][0])

    def test_repair_rejected_without_degradation(self):
        st = make_state(3, ["a1"], scen.load("baseline"))
        a = st["agents"][0]
        st["agents"][0]["x"] = 16
        st["agents"][0]["y"] = 16           # the base tile
        st, rep = step(st, [act("a1", type="repair")])
        self.assertEqual(rep["actions"][0]["reason"], "no_degradation")
        self.assertEqual(a["energy"], st["agents"][0]["energy"])   # not charged

    def test_baseline4_bot_v2_hash_matches_0_3_reference(self):
        """Reference: demo3d run (engine 0.3.0, seed 42, 4 agents, bot v2,
        120 sols) final state_hash. RE-BASELINED 2026-12-06 for ADR-0013:
        cap-aware production changes dynamics wherever O2 pins at the cap
        (baseline4 runs production 4/sol == crew draw 4/sol, so the old
        engine burned water+power into the clamp EVERY sol; the guard is
        the fix, the old hash encodes the leak). Pre-ADR-0013 traces do
        not replay bit-identical — the ADR owns that trade."""
        path = tmp()
        from marscolony.bots import scripted_policy_v2, new_memory_v2
        res = run_episode(seed=42, n_agents=4, max_ticks=120, trace_path=path,
                          scenario="baseline4", policy=scripted_policy_v2,
                          memory_factory=new_memory_v2)
        from marscolony.runner import metrics_from_trace
        self.assertEqual(
            metrics_from_trace(path)["final_state_hash"],
            "d12ad0f4ba19b848cefa212de2091f908d0168e48a1161052c19155e3587186c")
        self.assertEqual(replay(path)["mismatches"], [])


class TestDegradation(unittest.TestCase):
    def test_wear_per_operating_sol(self):
        st = _world(integrity=100)
        st, rep = step(st, [act("a1", type="wait")])
        st0 = rep["state"]["structures"][0]
        self.assertEqual(st0["integrity"],
                         100 - scen.load(MAINT)["degradation"]["extractor"])

    def test_storm_extra_wear(self):
        st = _world(integrity=100)
        st["weather"]["storm_ticks_left"] = 3
        _, rep = step(st, [act("a1", type="wait")])
        deg = scen.load(MAINT)["degradation"]
        self.assertEqual(rep["state"]["structures"][0]["integrity"],
                         100 - deg["extractor"] - deg["storm_extra"])

    def test_half_tier_output_below_66(self):
        st = _world(integrity=65, storage={"power": 20, "water": 60,
                                           "o2": 20, "food": 60})
        _, rep = step(st, [act("a1", type="wait")])
        # half duty: 1 water + 1 power -> 1 o2  (baseline would be 2 -> 2)
        o2_delta = rep["state"]["storage"]["o2"] - 20 + 1  # +1 crew consume
        self.assertEqual(o2_delta, 1)

    def test_dead_tier_no_output_no_wear(self):
        st = _world(integrity=30)
        _, rep = step(st, [act("a1", type="wait")])
        deg = scen.load(MAINT)["degradation"]
        self.assertEqual(rep["state"]["structures"][0]["integrity"],
                         30 - deg["extractor"])          # still wears at tier1
        st = _world(integrity=0)
        w0 = st["storage"]["water"]
        _, rep = step(st, [act("a1", type="wait")])
        self.assertEqual(rep["state"]["storage"]["water"], w0 - 1)  # crew only
        self.assertEqual(rep["state"]["structures"][0]["integrity"], 0)

    def test_breakdown_event_fires_once_at_zero(self):
        wear = scen.load(MAINT)["degradation"]["extractor"]
        st = _world(integrity=wear)                       # wear -> 0
        _, rep = step(st, [act("a1", type="wait")])
        bds = [e for e in rep["events"] if e["type"] == "breakdown"]
        self.assertEqual(len(bds), 1)
        self.assertEqual(bds[0]["structure"], "s2")
        _, rep = step(rep["state"], [act("a1", type="wait")])
        self.assertEqual([e for e in rep["events"]
                          if e["type"] == "breakdown"], [])


class TestRepair(unittest.TestCase):
    def _at(self, integrity, energy=100):
        st = _world(integrity=integrity)
        st["agents"][0]["x"], st["agents"][0]["y"] = 9, 6  # extractor tile
        st["agents"][0]["energy"] = energy
        return st

    def test_repair_restores_and_charges(self):
        st = self._at(40)
        _, rep = step(st, [act("a1", type="repair")])
        r = rep["actions"][0]
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["produced"]["integrity"], 75)
        self.assertEqual(r["produced"]["structure"], "s2")
        self.assertEqual(rep["state"]["agents"][0]["energy"],
                         100 - rules.ACTION_COST["repair"])

    def test_repair_caps_at_100(self):
        st = self._at(80)
        _, rep = step(st, [act("a1", type="repair")])
        self.assertEqual(rep["actions"][0]["produced"]["integrity"], 100)

    def test_repair_requires_proximity(self):
        st = _world(integrity=50)                        # agent at (9,9)
        _, rep = step(st, [act("a1", type="repair")])
        self.assertEqual(rep["actions"][0]["reason"], "no_structure_here")

    def test_repair_healthy_rejected(self):
        st = self._at(100)
        _, rep = step(st, [act("a1", type="repair")])
        self.assertEqual(rep["actions"][0]["reason"], "structure_healthy")

    def test_repair_needs_energy(self):
        st = self._at(40, energy=3)
        _, rep = step(st, [act("a1", type="repair")])
        self.assertEqual(rep["actions"][0]["reason"], "insufficient_energy")


class TestScenarioAndDocs(unittest.TestCase):
    def test_maint4_loads_and_runs_replayably(self):
        path = tmp()
        res = run_episode(seed=11, n_agents=2, max_ticks=40, trace_path=path,
                          scenario=MAINT)
        self.assertIn(res["outcome"], ("colony_dead", "success", "sol_cap"))
        self.assertEqual(replay(path)["mismatches"], [])
        with open(path) as f:
            first_tick = next(json.loads(l) for l in f
                              if json.loads(l).get("kind") == "tick")
        self.assertIn("integrity", first_tick["state"]["structures"][0])

    def test_worldbook_wear_numbers_match_maint4(self):
        here = os.path.dirname(rules.__file__)
        wb = open(os.path.join(here, "worldbook.md"), encoding="utf-8").read()
        deg = scen.load(MAINT)["degradation"]
        self.assertEqual(deg["storm_extra"], 1)          # "+1 extra" in text
        self.assertRegex(wb, r"66\+.*HALF at 33-65")
        self.assertRegex(wb, rf"repair.*\+{rules.REPAIR_YIELD}\s+integrity")
        # the scenario file itself must keep its documented numbers
        self.assertEqual(deg["extractor"], 1)
        self.assertEqual(deg["greenhouse"], 1)

    def test_harness_shape_accepts_repair(self):
        from marscolony.harness import validate_action_shape
        self.assertIsNone(validate_action_shape({"type": "repair"}))


class TestBotV3(unittest.TestCase):
    """Bot v3 = v2 + one dedicated mechanic (ADR-0010). On old worlds it
    must be byte-identical to v2; on maint4 it must actually maintain."""

    def test_v3_byte_identical_to_v2_without_degradation(self):
        from marscolony.bots import (new_memory_v2, new_memory_v3,
                                     scripted_policy_v2, scripted_policy_v3)
        from marscolony.runner import metrics_from_trace
        path = tmp("v3ident.jsonl")
        run_episode(seed=42, n_agents=4, max_ticks=120, trace_path=path,
                    scenario="baseline4", policy=scripted_policy_v3,
                    memory_factory=new_memory_v3)
        self.assertEqual(
            metrics_from_trace(path)["final_state_hash"],
            "d12ad0f4ba19b848cefa212de2091f908d0168e48a1161052c19155e3587186c")

    def test_v3_survives_maint4_seed50(self):
        """Pinned reference: seed 50, 4 agents, 120 sols — v2 dies at ~70
        sols; v3's mechanic keeps every machine out of breakdown."""
        from marscolony.bots import new_memory_v3, scripted_policy_v3
        path = tmp("v3maint.jsonl")
        res = run_episode(seed=50, n_agents=4, max_ticks=120, trace_path=path,
                          scenario=MAINT, policy=scripted_policy_v3,
                          memory_factory=new_memory_v3)
        self.assertEqual(res["outcome"], "sol_cap")
        self.assertEqual(res["deaths"], [])
        with open(path) as f:
            ticks = [json.loads(l) for l in f
                     if json.loads(l).get("kind") == "tick"]
        repairs = sum(1 for r in ticks for a in r["actions"]
                      if a["action"]["type"] == "repair"
                      and a["status"] == "ok")
        breakdowns = sum(1 for r in ticks
                         for e in (r.get("events") or [])
                         if e["type"] == "breakdown")
        self.assertGreater(repairs, 10)
        self.assertEqual(breakdowns, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
