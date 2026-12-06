"""ADR-0011 (workshop: levels + generators) and ADR-0012 (physical
storerooms) engine tests, plus the bot v4 lean-plan mirror guard."""

import os
import tempfile
import unittest

from marscolony import scenario as scen
from marscolony import rules
from marscolony.bots import BUILD_COST_V2, scripted_policy_v4, new_memory_v4
from marscolony.observation import observation
from marscolony.rules import step
from marscolony.runner import run_episode
from marscolony.world import make_state

WS = "workshop4"


def act(agent, **action):
    return {"agent": agent, "action": action}


def tmp(name="t.jsonl"):
    return os.path.join(tempfile.mkdtemp(), name)


def _ws_state(integrity=True):
    sc = scen.load(WS)
    st = make_state(7, ["a1"], sc)
    return st


class TestMirrors(unittest.TestCase):
    def test_build_costs_mirror_engine(self):
        self.assertEqual(BUILD_COST_V2, rules.BUILD_COST)

    def test_max_level_mirror(self):
        from marscolony import bots
        self.assertEqual(bots.MAX_LEVEL_LV, rules.MAX_LEVEL)


class TestWorkshop(unittest.TestCase):
    def test_upgrade_levels_and_scales_output(self):
        st = _ws_state()
        bx, by = st["agents"][0]["x"], st["agents"][0]["y"]
        st["structures"].append({"id": "s2", "type": "greenhouse",
                                 "x": bx + 1, "y": by, "integrity": 100})
        st["storage"].update({"water": 100, "power": 100, "food": 0})
        st["agents"][0]["x"] = bx + 1
        st["agents"][0]["carried"]["water"] = 40          # pay from pocket
        food0 = st["storage"]["food"]
        st, rep = step(st, [act("a1", type="upgrade")])
        gh = rep["state"]["structures"][1]
        self.assertEqual(gh["level"], 2)
        self.assertEqual(rep["actions"][0]["produced"]["water_spent"], 20)
        # level 2 full-tier greenhouse: 2 water + 2 power -> 4 food
        self.assertEqual(rep["state"]["storage"]["food"] - food0, 4)
        self.assertEqual(gh["integrity"], 99)   # service bonus, then 1 wear

    def test_upgrade_guards(self):
        st = _ws_state()
        bx, by = st["agents"][0]["x"], st["agents"][0]["y"]
        st["structures"].append({"id": "s2", "type": "base",
                                 "x": bx, "y": by, "integrity": 100})
        st, rep = step(st, [act("a1", type="upgrade")])
        self.assertEqual(rep["actions"][0]["reason"],
                         "structure_not_upgradeable")
        st["structures"] = [{"id": "s2", "type": "panel", "x": bx, "y": by,
                             "integrity": 100, "level": 3}]
        st["agents"][0]["carried"]["water"] = 50
        st, rep = step(st, [act("a1", type="upgrade")])
        self.assertEqual(rep["actions"][0]["reason"], "structure_max_level")

    def test_upgrade_needs_carried_water_in_store_world(self):
        st = _ws_state()
        bx, by = st["agents"][0]["x"], st["agents"][0]["y"]
        st["structures"].append({"id": "s2", "type": "panel",
                                 "x": bx + 1, "y": by, "integrity": 100})
        st["agents"][0]["x"] = bx + 1
        st["storage"]["water"] = 100
        st["agents"][0]["carried"]["water"] = 5
        st, rep = step(st, [act("a1", type="upgrade")])
        self.assertEqual(rep["actions"][0]["reason"],
                         "insufficient_carried_water_for_upgrade")
        self.assertEqual(st["storage"]["water"], 100)     # pool untouched

    def test_generator_steady_in_storm(self):
        st = _ws_state()
        st["weather"]["storm_ticks_left"] = 2
        st["structures"].append({"id": "s2", "type": "generator",
                                 "x": 10, "y": 10, "integrity": 100})
        p0 = st["storage"]["power"]
        st, rep = step(st, [act("a1", type="wait")])
        self.assertEqual(rep["state"]["storage"]["power"] - p0, 2)


class TestStoreroom(unittest.TestCase):
    def test_agents_start_with_pocket(self):
        st = _ws_state()
        boot = scen.load(WS)["storeroom"]["start_carry"]
        self.assertEqual(st["agents"][0]["carried"], boot)
        obs = observation(st, "a1")
        self.assertEqual(obs["self"]["carried"], boot)
        self.assertEqual(len(obs["storerooms"]), 1)       # the base

    def test_mine_fills_pocket_not_colony(self):
        st = _ws_state()
        a = st["agents"][0]
        a["x"] = a["y"] = 9
        st["deposits"]["9,9"] = {"ice": 40}
        w0 = st["storage"]["water"]
        st, rep = step(st, [act("a1", type="mine")])
        self.assertEqual(rep["actions"][0]["produced"]["into"], "carried")
        self.assertEqual(rep["state"]["storage"]["water"], w0)   # colony untouched
        self.assertEqual(rep["state"]["agents"][0]["carried"]["water"],
                         scen.load(WS)["storeroom"]["start_carry"]["water"]
                         + scen.load(WS)["storeroom"]["mine_yield"]
                         - rules.CONSUME["water"])         # mined, then drank

    def test_fetch_deposit_roundtrip_requires_store(self):
        st = _ws_state()
        st["storage"]["water"] = 80
        st, rep = step(st, [act("a1", type="fetch")])
        self.assertEqual(rep["actions"][0]["status"], "ok")   # standing on base
        self.assertGreater(rep["state"]["agents"][0]["carried"]["water"], 6)
        # walk away and try to deposit -> refused
        a = rep["state"]["agents"][0]
        bx, by = st["structures"][0]["x"], st["structures"][0]["y"]
        a["x"] = bx + 2
        st, rep = step(rep["state"], [act("a1", type="deposit")])
        self.assertEqual(rep["actions"][0]["reason"], "not_at_live_storeroom")

    def test_dead_store_starves_the_crew(self):
        st = _ws_state()
        st["structures"][0]["integrity"] = 0            # base dies
        for a in st["agents"]:
            a["carried"] = {"water": 0, "food": 0}
        st, rep = step(st, [act("a1", type="fetch")])
        self.assertEqual(rep["actions"][0]["reason"], "not_at_live_storeroom")
        self.assertLess(rep["state"]["agents"][0]["health"], 100)
        # storerooms list hides dead stores
        self.assertEqual(observation(rep["state"], "a1")["storerooms"], [])

    def test_consumption_uses_pocket(self):
        st = _ws_state()
        st["storage"].update({"water": 0, "food": 0})
        st["agents"][0]["carried"] = {"water": 3, "food": 3}
        st, rep = step(st, [act("a1", type="wait")])
        self.assertEqual(rep["state"]["agents"][0]["carried"],
                         {"water": 2, "food": 2})
        self.assertEqual(rep["state"]["agents"][0]["health"], 100)


class TestBotV4Lean(unittest.TestCase):
    def test_v4_survives_first_30_sols_of_workshop4(self):
        """Behavioral smoke: the lean logistics crew must at least pay for
        its own rations for a month of sols in the new world."""
        path = tmp()
        res = run_episode(seed=50, n_agents=4, max_ticks=30,
                          trace_path=path, scenario=WS,
                          policy=scripted_policy_v4,
                          memory_factory=new_memory_v4)
        self.assertLessEqual(len(res["deaths"]), 0,
                             f"crew died inside 30 sols: {res}")


if __name__ == "__main__":
    unittest.main()
