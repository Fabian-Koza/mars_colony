"""ADR-0014 medbay (engine v0.5): a live medic hut doubles rest energy and
fed health regen on its tile. Compatibility pin: a canonical no-medbay run
still reproduces the reference hash (that pin also lives in
test_maintenance; here we assert medbay stays invisible when unused)."""

import os
import tempfile
import unittest

from marscolony import scenario as scen
from marscolony.rules import step
from marscolony.runner import run_episode
from marscolony.world import make_state


def act(agent, **action):
    return {"agent": agent, "action": action}


def tmp(name="t.jsonl"):
    return os.path.join(tempfile.mkdtemp(), name)


def _st(scenario="baseline", integrity=None):
    """Single agent a1 at (12,12); optional medbay under it."""
    sc = scen.load(scenario)
    st = make_state(1, ["a1"], sc)
    st["agents"][0]["x"] = st["agents"][0]["y"] = 12
    st["structures"].append({"id": "s99", "type": "medbay", "x": 12, "y": 12})
    if integrity is not None:
        st["structures"][-1]["integrity"] = integrity
    st["storage"].update({"power": 40, "water": 90, "o2": 60, "food": 60})
    return st


class TestMedbay(unittest.TestCase):

    def test_build_medbay_costs_water(self):
        st = _st()
        st["structures"] = st["structures"][:-1]        # no medbay in world
        st["agents"][0]["y"] = 13
        before = st["storage"]["water"]
        st, rep = step(st, [act("a1", type="build", structure="medbay")])
        self.assertNotEqual(rep["actions"][0]["status"], "invalid")
        self.assertEqual(before - st["storage"]["water"], 21)  # 20 build +1 sip
        self.assertEqual([s["type"] for s in st["structures"]].count("medbay"),
                         1)

    def test_rest_doubles_on_live_medbay(self):
        st = _st()
        st["agents"][0]["energy"] = 50
        st, rep = step(st, [act("a1", type="rest")])
        self.assertEqual(st["agents"][0]["energy"], 70)

    def test_rest_normal_off_medbay(self):
        st = _st()
        st["structures"][-1]["x"] = 5      # medbay elsewhere
        st["agents"][0]["energy"] = 50
        st, rep = step(st, [act("a1", type="rest")])
        self.assertEqual(st["agents"][0]["energy"], 60)

    def test_dead_medbay_is_just_floor(self):
        st = _st("maint4", integrity=0)
        st["agents"][0]["energy"] = 50
        st, rep = step(st, [act("a1", type="rest")])
        self.assertEqual(st["agents"][0]["energy"], 60)   # no boost

    def test_heal_doubles_on_live_medbay(self):
        st = _st("maint4", integrity=100)
        st["agents"][0]["health"] = 80
        st, rep = step(st, [act("a1", type="wait")])
        self.assertEqual(st["agents"][0]["health"], 82)   # +2 medbay heal

    def test_heal_baseline_without_medbay(self):
        st = _st("maint4", integrity=100)
        st["structures"][-1]["x"] = 5      # medbay elsewhere
        st["agents"][0]["health"] = 80
        st, rep = step(st, [act("a1", type="wait")])
        self.assertEqual(st["agents"][0]["health"], 81)

    def test_upgrade_rejected_on_medbay(self):
        st = _st("maint4", integrity=100)
        st, rep = step(st, [act("a1", type="upgrade")])
        self.assertEqual(rep["actions"][0]["status"], "invalid")
        self.assertEqual(rep["actions"][0]["reason"],
                         "structure_not_upgradeable")


class TestMedbayInvisibleWhenUnused(unittest.TestCase):
    """baseline4 + bot v2 + seed 42 never builds a medbay: the 0.5 engine
    must reproduce the 0.4.1 reference hash exactly (same pin as
    test_maintenance; duplicated on purpose — if medbay code perturbed a
    medbay-free run, THIS is the test that names the feature)."""

    def test_no_medbay_run_hash_reproduces(self):
        from marscolony.bots import scripted_policy_v2, new_memory_v2
        from marscolony.runner import metrics_from_trace
        path = tmp()
        run_episode(seed=42, n_agents=4, max_ticks=120, trace_path=path,
                    scenario="baseline4", policy=scripted_policy_v2,
                    memory_factory=new_memory_v2)
        self.assertEqual(
            metrics_from_trace(path)["final_state_hash"],
            "d12ad0f4ba19b848cefa212de2091f908d0168e48a1161052c19155e3587186c")


if __name__ == "__main__":
    unittest.main()
