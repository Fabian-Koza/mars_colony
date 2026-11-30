"""Bot v2 (success-capable reference client) — behavioural contracts.

The engine is deterministic, so scripted-bot outcomes are stable and can be
asserted directly: if one of these breaks, either the bot regressed or the
engine/scenario semantics changed under it (which is exactly what we want
caught).
"""

import os
import tempfile
import unittest

from marscolony import rules
from marscolony.bots import (BUILD_COST_V2, PLAN, new_memory, new_memory_v2,
                             scripted_policy, scripted_policy_v2)
from marscolony.observation import observation
from marscolony.runner import run_episode
from marscolony.trace import replay
from marscolony.world import make_state

SCRATCH = tempfile.gettempdir()


def _run(seed, scenario, agents=4, sols=120, tag="v2t"):
    out = os.path.join(SCRATCH, f"bots-test-{tag}-{seed}.jsonl")
    return run_episode(seed, agents, sols, out, scenario=scenario,
                       policy=scripted_policy_v2,
                       memory_factory=new_memory_v2)


class TestBotV2(unittest.TestCase):
    def test_build_costs_mirror_engine(self):
        """Guard: the bot's mirrored build costs match the engine constants
        (observation does not expose them; drift here = silent misplay)."""
        self.assertEqual(BUILD_COST_V2, rules.BUILD_COST)

    def test_plan_is_power_conserving_and_complete(self):
        """Every PLAN prefix keeps panel power >= structure draw (normal
        weather), and totals are 6 panels / 3 extractors / 3 greenhouses."""
        seen = {"panel": 0, "extractor": 0, "greenhouse": 0}
        for item in PLAN:
            seen[item] += 1
            self.assertLessEqual(seen["extractor"] + seen["greenhouse"],
                                 2 * seen["panel"],
                                 f"power-negative prefix at {item}")
        self.assertEqual(seen, {"panel": 6, "extractor": 3, "greenhouse": 3})

    def test_v2_scales_to_4_crew_where_v1_dies(self):
        """On baseline seed 42 the legacy 2-crew bot asphyxiates the whole
        colony at sol ~16; v2 must survive well past that."""
        legacy = run_episode(42, 4, 120,
                             os.path.join(SCRATCH, "bots-test-v1-42.jsonl"),
                             scenario="baseline", policy=scripted_policy,
                             memory_factory=new_memory)
        v2 = _run(42, "baseline", tag="v2vsv1")
        self.assertLess(legacy["sols_survived"], 25)
        self.assertGreater(v2["sols_survived"], legacy["sols_survived"] + 10)

    def test_v2_survives_baseline4_with_zero_deaths(self):
        """On baseline4 (4-crew density) seeds 42-46 must all reach the
        sol cap with no deaths — the survival floor of the prototype."""
        for seed in range(42, 47):
            r = _run(seed, "baseline4", tag="surv")
            self.assertEqual(r["outcome"], "sol_cap",
                             f"seed {seed}: {r['outcome']}")
            self.assertEqual(r["deaths"], [], f"seed {seed}: deaths")

    def test_v2_reaches_success(self):
        """Demonstrable win: seed 50 / baseline4 / 4 agents achieves the
        ADR-0006 success streak end to end (max-streak bar = 30)."""
        r = _run(50, "baseline4", tag="win")
        self.assertEqual(r["outcome"], "success")
        self.assertEqual(r["deaths"], [])
        self.assertGreaterEqual(r["episode_over"]["sustained_streak"], 30)

    def test_success_trace_replays_clean_and_deterministic(self):
        """Winning episode replays hash-clean; a rerun is byte-identical
        (bot consumes only observations; no hidden state)."""
        a = _run(50, "baseline4", tag="detA")
        b = _run(50, "baseline4", tag="detB")
        self.assertEqual(a["episode_over"], b["episode_over"])
        res = replay(a["trace"])
        self.assertEqual(res["mismatches"], [])


class TestObservationExtensions(unittest.TestCase):
    """v2 coordinates through two additions to the observation contract;
    pin them (LLM prompt design may later expose them deliberately)."""

    def test_caps_exposed(self):
        st = make_state(4, ["a1"])
        obs = observation(st, "a1")
        self.assertEqual(obs["caps"]["water"], 200)

    def test_nearby_crew_energy_exposed(self):
        st = make_state(4, ["a1", "a2"])
        obs = observation(st, "a1")
        self.assertTrue(obs["nearby_agents"])
        self.assertIn("energy", obs["nearby_agents"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
