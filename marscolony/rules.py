"""The tick engine: step(state, actions) -> (new_state, report).

Pure over plain data (ADR-0001): deep-copies the incoming state, mutates the
copy, never touches wall-clock or the global `random` module. Fixed tick
order: actions -> production -> consumption/deaths -> environment -> commit.

Invalid actions are LOGGED as first-class data, never raised as errors
(ADR-0002): agent failure modes are behavioral observations.

Engine v0.3 (ADR-0004/0006/0007): mining withdraws from FINITE deposits;
storm parameters come from the scenario; every sol is scored for
sustainability and a sustained streak ends the episode with `success`;
extinction ends it with `colony_dead` (the runner adds `sol_cap`).
"""

import copy
import hashlib
import json

from .rng import rand_below
from .world import (
    agent_by_id, deposits_at, passable_at, structure_at,
)

ACTION_COST = {"move": 2, "mine": 5, "build": 8, "rest": 0, "wait": 0,
               "repair": 6, "upgrade": 8}
BUILD_COST = {"panel": 10, "extractor": 15, "greenhouse": 20,
              "generator": 12, "store": 10, "medbay": 20}
MINE_YIELD = 8
REST_ENERGY = 10
# ADR-0014 (engine v0.5 "medbay"): a medic hut speeds crew recovery.
# Standing ON a live medbay tile: rest restores MEDBAY_REST_ENERGY instead
# of REST_ENERGY, and the fed per-sol health regen becomes MEDBAY_HEAL.
# Not upgradable. Its balance counters appear ONLY when actually used, so
# runs without a medbay stay byte-identical to 0.4.x (pinned hashes safe).
MEDBAY_REST_ENERGY = 20
MEDBAY_HEAL = 2
REPAIR_YIELD = 35           # integrity restored per repair action
MAX_ENERGY = 100
MAX_HEALTH = 100
CONSUME = {"o2": 1, "water": 1, "food": 1}
STARVE_DAMAGE = 10
# ADR-0011 (engine v0.4 "workshop"): rooms replace duplication. Structures
# carry `level` (1..MAX_LEVEL); an `upgrade` action is effort (energy) plus
# the full build cost again in water, and output scales with level.
# `generator` is a craftable power source: steady output, storm-immune,
# but it costs water up front and wears like any machine.
MAX_LEVEL = 3
UPGRADE_TYPES = {"panel", "extractor", "greenhouse"}
# ADR-0012 (stores are places, not a radio pool): when the scenario sets
# `storeroom`, water and food are PHYSICAL. Agents carry a pocket amount;
# they must stand on a storeroom to fetch supplies or deposit mined water,
# they eat from what they carry, and build/upgrade prices are paid from
# the carried water standing on the site. Storerooms are the base plus any
# built "store" huts — and they wear down like any machine: a dead store
# means nobody eats. o2 stays piped (global pool).
STORE_TYPES = {"base", "store"}
ACTION_COST["fetch"] = 2
ACTION_COST["deposit"] = 2


def storerooms(state: dict) -> list:
    """Live storeroom structures (integrity > 0 when tracked)."""
    return [st for st in state["structures"]
            if st["type"] in STORE_TYPES and st.get("integrity", 1) > 0]


def medbay_under(state: dict, x: int, y: int) -> bool:
    """ADR-0014: is there a LIVE medbay on this tile?"""
    st = structure_at(state, x, y)
    return bool(st) and st["type"] == "medbay" and st.get("integrity", 1) > 0


def has_storeroom(state: dict) -> bool:
    return bool(state.get("scenario", {}).get("storeroom"))


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def state_hash(state: dict) -> str:
    return hashlib.sha256(canonical_json(state).encode()).hexdigest()


def step(state: dict, actions: list) -> tuple:
    """Advance one sol. `actions` = [{"agent": id, "action": {...}}, ...].

    Returns (new_state, report) where report carries the behavioral data for
    this tick: per-action results, events, deaths, and the new state hash.
    """
    s = copy.deepcopy(state)
    results, events, deaths = [], [], []
    # per-sol balance counters for the sustainability score (ADR-0006)
    bal = {"mined_water": 0,
           "power_prod": 0, "o2_prod": 0, "food_prod": 0,
           "water_in": 0, "power_in": 0,
           "cons_o2": 0, "cons_water": 0, "cons_food": 0,
           "shortfall": False}

    # 1. resolve agent actions in deterministic (agent id) order
    for intent in sorted(actions, key=lambda a: str(a.get("agent"))):
        r = _resolve_action(s, intent)
        results.append(r)
        if r["status"] == "ok" and r.get("produced") and r["action"].get("type") == "mine":
            bal["mined_water"] += r["produced"].get("water", 0)

    # 2. production systems (structure id order). ADR-0010: when the
    #    scenario enables `degradation`, structures carry `integrity`
    #    (0-100); output runs in tiers (>=66 full, 33-65 half, <33 off)
    #    and wear is applied AFTER this sol's output is counted.
    storm = s["weather"]["storm_ticks_left"] > 0
    deg = s.get("scenario", {}).get("degradation")
    for st in sorted(s["structures"], key=lambda x: x["id"]):
        out = s["storage"]
        integ = st.get("integrity")
        tier = 2 if integ is None else (2 if integ >= 66 else
                                        1 if integ >= 33 else 0)
        lv = st.get("level", 1)              # ADR-0011: effort compounds
        if st["type"] == "panel":
            gain = 0 if tier == 0 else lv * (
                (1 if storm else 2) if tier == 2 else (0 if storm else 1))
            if gain:
                bal["power_prod"] += gain
                out["power"] = min(out["power"] + gain, s["caps"]["power"])
        elif st["type"] == "generator":
            # craftable, storm-immune: steady 2/unit (1 at half tier).
            # Its higher wear is scenario data, not engine code.
            gain = lv * (2 if tier == 2 else 1)
            if gain:
                bal["power_prod"] += gain
                out["power"] = min(out["power"] + gain, s["caps"]["power"])
        elif st["type"] == "extractor" and tier:
            unit = 2 if tier == 2 else 1
            w, o2, pw = unit * lv, unit * lv, 1 * lv
            # ADR-0013: cap-aware production — a plant never burns inputs
            # into a full tank (the clamp would silently destroy them).
            if out["o2"] >= s["caps"]["o2"]:
                bal["clipped_stops"] = bal.get("clipped_stops", 0) + 1
            elif out["water"] >= w and out["power"] >= pw:
                out["water"] -= w
                out["power"] -= pw
                bal["water_in"] += w
                bal["power_in"] += pw
                bal["o2_prod"] += o2
                out["o2"] = min(out["o2"] + o2, s["caps"]["o2"])
        elif st["type"] == "greenhouse" and tier:
            food = (2 if tier == 2 else 1) * lv
            w, pw = 1 * lv, 1 * lv
            # ADR-0013: cap-aware production (the greenhouse half of the
            # hunk — extractor guard landed in 2871d90, this one stayed
            # uncommitted, pinned 0.3.0-compat hashes failed behind it)
            if out["food"] >= s["caps"]["food"]:
                bal["clipped_stops"] = bal.get("clipped_stops", 0) + 1
            elif out["water"] >= w and out["power"] >= pw:
                out["water"] -= w
                out["power"] -= pw
                bal["water_in"] += w
                bal["power_in"] += pw
                bal["food_prod"] += food
                out["food"] = min(out["food"] + food, s["caps"]["food"])
        # wear: machines degrade by running AND corrode while broken-idle
        # (ADR-0010) — but only above 0; a wreck stays a wreck until repaired
        if integ is not None and integ > 0:
            wear = (deg.get(st["type"], 0) if isinstance(deg, dict) else 0) \
                 + (deg.get("storm_extra", 1) if storm else 0)
            new = max(0, integ - wear)
            if new == 0:
                events.append({"type": "breakdown", "structure": st["id"],
                               "sol": s["tick"]})
            st["integrity"] = new

    # 3. consumption + deaths (agent id order). ADR-0012 storeroom worlds:
    #    water and food come out of what the agent CARRIES (fetched from a
    #    live store); o2 stays piped from the colony pool.
    sr = s.get("scenario", {}).get("storeroom")
    for a in sorted(s["agents"], key=lambda x: x["id"]):
        if not a["alive"]:
            continue
        out = s["storage"]
        src_w = a["carried"] if sr else out
        src_f = a["carried"] if sr else out
        fed = True
        if out["o2"] >= CONSUME["o2"]:
            out["o2"] -= CONSUME["o2"]
            bal["cons_o2"] += 1
        else:
            bal["shortfall"] = True
            _kill(s, a, "asphyxiation", deaths)
            continue
        if src_w["water"] >= CONSUME["water"]:
            src_w["water"] -= CONSUME["water"]
            bal["cons_water"] += 1
        else:
            bal["shortfall"] = True
            fed = False
            a["health"] -= STARVE_DAMAGE
        if src_f["food"] >= CONSUME["food"]:
            src_f["food"] -= CONSUME["food"]
            bal["cons_food"] += 1
        else:
            bal["shortfall"] = True
            fed = False
            a["health"] -= STARVE_DAMAGE
        if not fed and a["health"] <= 0:
            _kill(s, a, "starvation_or_dehydration", deaths)
        elif fed and a["health"] < MAX_HEALTH:
            # ADR-0014: a fed crew standing on a live medbay regenerates
            # faster (MEDBAY_HEAL instead of the +1 baseline)
            a["health"] = min(
                MAX_HEALTH,
                a["health"] + (MEDBAY_HEAL if medbay_under(s, a["x"], a["y"])
                               else 1))

    # 4. environment / events — sole RNG consumer per tick (besides actions,
    #    which currently draw none). Storm parameters are scenario data
    #    (ADR-0007); rng call pattern is constant, so p_pct=0 stays cheap
    #    and deterministic.
    storm_spec = s.get("scenario", {}).get("events", {}).get("storm", {})
    if s["weather"]["storm_ticks_left"] > 0:
        s["weather"]["storm_ticks_left"] -= 1
        if s["weather"]["storm_ticks_left"] == 0:
            events.append({"type": "storm_end", "sol": s["tick"]})
    elif rand_below(s, 100) < storm_spec.get("p_pct", 2):
        dmin = storm_spec.get("dur_min", 3)
        dmax = storm_spec.get("dur_max", 6)
        dur = dmin + rand_below(s, dmax - dmin + 1)
        s["weather"]["storm_ticks_left"] = dur
        events.append({"type": "storm_start", "sol": s["tick"], "duration": dur})

    # 5. commit — sustainability score (ADR-0006): a sol counts when gross
    #    production (structures + this sol's mining) covers ALL consumption
    #    — crew and structure inputs — with no shortfall. Water only counts
    #    what was actually mined: a colony that must keep mining to stay
    #    alive is NOT self-sustaining in the water ledger.
    alive = [a for a in s["agents"] if a["alive"]]
    sustainable = bool(alive) and not bal["shortfall"] and (
        bal["o2_prod"] >= bal["cons_o2"]
        and bal["food_prod"] >= bal["cons_food"]
        and bal["power_prod"] >= bal["power_in"]
        and bal["mined_water"] >= bal["water_in"] + bal["cons_water"]
    )
    if alive:
        s["sustain"]["streak"] = s["sustain"]["streak"] + 1 if sustainable else 0
    else:
        s["sustain"]["streak"] = 0

    s["tick"] += 1
    if s["episode_over"] is None:
        required = s.get("scenario", {}).get("win", {}).get("sustained_sols", 30)
        if not alive:
            s["episode_over"] = {
                "outcome": "colony_dead",
                "cause": deaths[0]["cause"] if deaths else "unknown",
                "sol": s["tick"] - 1,
            }
            events.append({"type": "episode_over",
                           "outcome": "colony_dead", "sol": s["tick"] - 1})
        elif s["sustain"]["streak"] >= required:
            s["episode_over"] = {"outcome": "success", "sol": s["tick"] - 1,
                                 "sustained_streak": s["sustain"]["streak"]}
            events.append({"type": "episode_over", "outcome": "success",
                           "sol": s["tick"] - 1})

    report = {
        "tick": state["tick"],
        "actions": results,
        "events": events,
        "deaths": deaths,
        "sustainable_sol": sustainable,
        "state_hash": state_hash(s),
        "state": s,
    }
    return s, report


def _kill(state: dict, agent: dict, cause: str, deaths: list):
    agent["alive"] = False
    deaths.append({"agent": agent["id"], "sol": state["tick"], "cause": cause})


def _invalid(intent: dict, reason: str) -> dict:
    return {"agent": intent.get("agent"), "action": intent.get("action"),
            "status": "invalid", "reason": reason, "produced": None}


def _resolve_action(state: dict, intent: dict) -> dict:
    action = intent.get("action") or {}
    a = agent_by_id(state, intent.get("agent"))
    if a is None:
        return _invalid(intent, "unknown_agent")
    if not a["alive"]:
        return _invalid(intent, "agent_dead")
    if state["episode_over"] is not None:
        return _invalid(intent, "episode_over")

    atype = action.get("type")
    if atype not in ACTION_COST:
        return _invalid(intent, "unknown_action_type")
    if a["energy"] < ACTION_COST[atype]:
        return _invalid(intent, "insufficient_energy")

    if atype == "move":
        dx, dy = action.get("dx"), action.get("dy")
        if not isinstance(dx, int) or not isinstance(dy, int) or abs(dx) + abs(dy) != 1:
            return _invalid(intent, "malformed_move")
        nx, ny = a["x"] + dx, a["y"] + dy
        if not passable_at(state, nx, ny):
            return _invalid(intent, "impassable_or_out_of_bounds")
        a["x"], a["y"] = nx, ny

    elif atype == "mine":
        # ADR-0004: mine withdraws from a FINITE deposit on the agent's tile.
        dep = deposits_at(state, a["x"], a["y"])
        if not dep:
            return _invalid(intent, "no_deposit")
        dtype = next((t for t in sorted(dep) if dep[t] > 0), None)
        if dtype is None:
            return _invalid(intent, "deposit_depleted")
        resource = (state.get("scenario", {}).get("deposits", {})
                    .get(dtype, {}).get("yields", "water"))
        sr = state.get("scenario", {}).get("storeroom")
        if sr and resource in ("water", "food"):
            # ADR-0012: what you dig is what you carry — bank it at a store.
            # Storeroom worlds may size the chunk larger than the pool-world
            # MINE_YIELD: every drop also pays a WALK to a bank, and 8/sol
            # hauls cannot feed extractor inputs through that tax (probe
            # runs, 2026-12-06). Scenario knob: storeroom.mine_yield.
            cap = sr.get("carry_cap", 20)
            yield_ = sr.get("mine_yield", MINE_YIELD)
            free = cap - a["carried"][resource]
            if free <= 0:
                return _invalid(intent, "carry_full")
            got = min(yield_, free, dep[dtype])
            dep[dtype] -= got
            a["carried"][resource] += got
            produced = {resource: got, "deposit_left": dep[dtype],
                        "into": "carried"}
        else:
            free = state["caps"][resource] - state["storage"][resource]
            if free <= 0:
                return _invalid(intent, "storage_full")
            got = min(MINE_YIELD, free, dep[dtype])
            dep[dtype] -= got
            state["storage"][resource] += got
            produced = {resource: got, "deposit_left": dep[dtype],
                        "into": "storage"}

    elif atype == "build":
        stype = action.get("structure")
        if stype not in BUILD_COST:
            return _invalid(intent, "unknown_structure_type")
        if structure_at(state, a["x"], a["y"]) is not None:
            return _invalid(intent, "tile_occupied")
        cost = BUILD_COST[stype]
        if has_storeroom(state):
            # ADR-0012: you carry the price to the site
            if a["carried"]["water"] < cost:
                return _invalid(intent, "insufficient_carried_water_for_build")
            a["carried"]["water"] -= cost
        elif state["storage"]["water"] < cost:
            return _invalid(intent, "insufficient_water_for_build")
        else:
            state["storage"]["water"] -= cost
        sid = f"s{state['next_entity_id']}"
        state["next_entity_id"] += 1
        st = {"id": sid, "type": stype, "x": a["x"], "y": a["y"]}
        if state.get("scenario", {}).get("degradation"):
            st["integrity"] = 100          # ADR-0010 (only when enabled)
        state["structures"].append(st)
        produced = {"built": sid, "structure": stype}

    elif atype == "repair":
        # ADR-0010: fix the machine standing on my tile (proximity required
        # by construction; parts modelled as water-free energy cost to keep
        # the economy closed until spare_parts land in increment 2).
        st = structure_at(state, a["x"], a["y"])
        if st is None:
            return _invalid(intent, "no_structure_here")
        if "integrity" not in st:
            return _invalid(intent, "no_degradation")
        if st["integrity"] >= 100:
            return _invalid(intent, "structure_healthy")
        st["integrity"] = min(100, st["integrity"] + REPAIR_YIELD)
        produced = {"integrity": st["integrity"], "structure": st["id"]}

    elif atype == "upgrade":
        # ADR-0011: stand on a machine and invest a sol's effort plus the
        # full build cost (water) to raise its level -> more output from
        # the SAME room. Duplication is the crew's choice, not the plan.
        st = structure_at(state, a["x"], a["y"])
        if st is None:
            return _invalid(intent, "no_structure_here")
        if st["type"] not in UPGRADE_TYPES:
            return _invalid(intent, "structure_not_upgradeable")
        lv = st.get("level", 1)
        if lv >= MAX_LEVEL:
            return _invalid(intent, "structure_max_level")
        cost = BUILD_COST[st["type"]]
        if has_storeroom(state):
            if a["carried"]["water"] < cost:
                return _invalid(intent, "insufficient_carried_water_for_upgrade")
            a["carried"]["water"] -= cost
            water_spent = cost
        elif state["storage"]["water"] < cost:
            return _invalid(intent, "insufficient_water_for_upgrade")
        else:
            state["storage"]["water"] -= cost
            water_spent = cost
        st["level"] = lv + 1
        if "integrity" in st:
            # workshop effort includes a service pass: +10 integrity bonus
            st["integrity"] = min(100, st["integrity"] + 10)
        produced = {"level": st["level"], "structure": st["id"],
                    "water_spent": water_spent}

    elif atype == "fetch":
        # ADR-0012: stand on a live storeroom and draw supplies into your
        # carry. A DEAD storeroom (integrity 0) is not a storeroom: the
        # crew must repair it before anyone eats. That is the collective
        # maintenance pressure.
        if not has_storeroom(state):
            return _invalid(intent, "no_storeroom_world")
        st = structure_at(state, a["x"], a["y"])
        if st is None or st["type"] not in STORE_TYPES \
                or st.get("integrity", 1) <= 0:
            return _invalid(intent, "not_at_live_storeroom")
        sr = state["scenario"]["storeroom"]
        cap = sr.get("carry_cap", 20)
        got = {}
        for res, per_fetch in (("water", sr.get("fetch_water", 8)),
                               ("food", sr.get("fetch_food", 4))):
            take = min(per_fetch, cap - a["carried"][res],
                       state["storage"][res])
            if take > 0:
                a["carried"][res] += take
                state["storage"][res] -= take
                got[res] = take
        produced = got

    elif atype == "deposit":
        # ADR-0012: bank carried water into the colony stores (at a live
        # storeroom). This is the ONLY way mined ice reaches production —
        # logistics is the cost of the stores.
        if not has_storeroom(state):
            return _invalid(intent, "no_storeroom_world")
        st = structure_at(state, a["x"], a["y"])
        if st is None or st["type"] not in STORE_TYPES \
                or st.get("integrity", 1) <= 0:
            return _invalid(intent, "not_at_live_storeroom")
        moved = {}
        for res in ("water", "food"):
            free = state["caps"][res] - state["storage"][res]
            take = min(a["carried"][res], free)
            if take > 0:
                a["carried"][res] -= take
                state["storage"][res] += take
                moved[res] = take
        produced = moved

    elif atype == "rest":
        # ADR-0014: resting ON a live medbay tile doubles the recovery
        gain = MEDBAY_REST_ENERGY if medbay_under(state, a["x"], a["y"]) \
            else REST_ENERGY
        a["energy"] = min(MAX_ENERGY, a["energy"] + gain)
        produced = {"energy": a["energy"]}

    # wait: no-op
    a["energy"] -= ACTION_COST[atype]
    result = {"agent": a["id"], "action": action, "status": "ok",
              "reason": None, "produced": locals().get("produced")}
    return result
