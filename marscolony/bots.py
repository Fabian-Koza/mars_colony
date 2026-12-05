"""Scripted bot policies — validation drivers and reference clients.

Bots consume ONLY the observation dict and keep private memory, exactly like
an LLM agent will in M3. They exist to prove the engine works before any
model is involved, and to serve as the reference client of the interface.

v1 (scripted_policy, legacy): fixed phase machine sized for a 2-agent crew —
seek -> mine1 (4x) -> site_panel -> mine2 (3x) -> site_extractor
     -> site_greenhouse -> operated
It cannot sustain a 4-agent crew (one extractor/greenhouse covers two
agents); at n=4 the colony asphyxiates around sol 15.

v2 (scripted_policy_v2, success-capable): scales the economy to crew size and
coordinates WITHOUT comms (ADR-0009) — every agent derives the same colony
picture from shared observables (full structures list, colony storage, nearby
crew) and runs the same deterministic policy:
  * build plan (fixed order, cost-ascending-ish): 6 panels, 3 extractors,
    3 greenhouses. 6 panels keep power >= structure draw through a storm
    (2x3 = 6 = 3x1 + 3x1); the 3rd extractor/greenhouse soak water surplus
    into the o2/food stores — with 4 agents mining (>=2 mines/sol = 16
    water/sol) against a 13 water/sol sink, the 200 water cap would
    otherwise jam the sustainability streak (ADR-0006).
  * duty rotation: K agents mine per sol (K=4 ramp, K=2 ops), always the
    K highest-energy crew standing on live ice. Off-duty crew rest to full
    and reposition onto the best known deposit, so the pair rotation keeps
    >=2 mines/sol across deposit hops. Water caps mining at free < 8.
One build per sol, assigned deterministically (nearest visible crew to a
deterministic spiral site near base). Rejected actions cost nothing, so
occasional double-assignment self-heals next sol from the shared structures
list.
"""

DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]


def new_memory() -> dict:
    return {"known_ice": [], "ice_at": None, "target": None,
            "phase": "seek", "mined": 0, "built": [],
            "build_spot": None, "spots_used": [],
            "steps": 0, "last": None, "alt": False}


def _terrain_abs(obs: dict, ax: int, ay: int):
    vis = obs["visible"]
    gx, gy = ax - vis["x0"], ay - vis["y0"]
    rows = vis["terrain"]
    if 0 <= gy < len(rows) and 0 <= gx < len(rows[0]):
        return rows[gy][gx]
    return None


def _deposit_amount(obs: dict, x: int, y: int) -> int:
    """Remaining mineable ice on a tile, per ADR-0004 deposit layer."""
    for d in obs["visible"]["deposits"]:
        if d["x"] == x and d["y"] == y:
            return sum(v for v in d["amount"].values() if v > 0)
    return 0


def _known_ice_from_obs(obs: dict, mem: dict):
    """Track tiles with LIVE ice; a revealed-empty deposit is forgotten."""
    vis = obs["visible"]
    for d in vis["deposits"]:
        t = (d["x"], d["y"])
        if d["amount"].get("ice", 0) > 0:
            if t not in mem["known_ice"]:
                mem["known_ice"].append(t)
        elif t in mem["known_ice"]:
            mem["known_ice"].remove(t)


def _nearest_ice(obs: dict, mem: dict):
    me = obs["self"]
    if not mem["known_ice"]:
        return None
    return min(mem["known_ice"], key=lambda t: abs(t[0] - me["x"]) + abs(t[1] - me["y"]))


def _free_spot(obs: dict, mem: dict):
    """First deterministic adjacent tile: passable, unoccupied, ice-free,
    unused (building on ice would bury a finite deposit — ADR-0003/0004)."""
    me = obs["self"]
    occupied = {(s["x"], s["y"]) for s in obs["structures"]}
    for dx, dy in DIRS:
        spot = (me["x"] + dx, me["y"] + dy)
        if _terrain_abs(obs, *spot) in (".", "b") \
                and _deposit_amount(obs, *spot) == 0 \
                and spot not in occupied and spot not in mem["spots_used"]:
            return spot
    return None


def _sign(v: int) -> int:
    return 1 if v > 0 else -1 if v < 0 else 0


def _move(dx: int, dy: int) -> dict:
    return {"type": "move", "dx": dx, "dy": dy}


def _toward(me, tgt) -> dict:
    return _move(_sign(tgt[0] - me["x"]), _sign(tgt[1] - me["y"]))


def scripted_policy(obs: dict, mem: dict) -> dict:
    me = obs["self"]
    x, y = me["x"], me["y"]

    # deposit layer (ADR-0004): know live ice, forget depleted
    _known_ice_from_obs(obs, mem)
    here_dep = _deposit_amount(obs, x, y) > 0
    if here_dep:
        mem["ice_at"] = (x, y)

    if me["energy"] < 7:
        return {"type": "rest"}

    # dispatch with up to a few phase cascades (never returns mid-cascade
    # until an action is produced)
    for _ in range(6):
        p = mem["phase"]

        if p == "seek":
            if here_dep:
                mem["phase"] = _next_phase(mem)
                continue
            return _seek(obs, mem, x, y)

        if p in ("mine1", "mine2"):
            if not here_dep:
                mem["phase"] = "seek"
                mem["target"] = None
                continue
            stop_at = 4 if p == "mine1" else 7
            if mem["mined"] >= stop_at:
                mem["phase"] = "site_panel" if p == "mine1" else "site_extractor"
                continue
            mem["mined"] += 1
            return {"type": "mine"}

        if p in ("site_panel", "site_extractor", "site_greenhouse"):
            need = {"site_panel": "panel", "site_extractor": "extractor",
                    "site_greenhouse": "greenhouse"}[p]
            occupied = {(s["x"], s["y"]) for s in obs["structures"]}
            spot = mem["build_spot"]
            if spot is not None and (_terrain_abs(obs, *spot) in (None, "c")
                                     or spot in occupied):
                spot = None
            if spot is None:
                spot = _free_spot(obs, mem)
                mem["build_spot"] = spot
            if spot is None:
                return {"type": "wait"}
            if (x, y) == spot:
                mem["built"].append(need)
                mem["spots_used"].append(spot)
                mem["build_spot"] = None
                mem["phase"] = "mine2" if need == "panel" else _next_phase(mem)
                mem["target"] = None
                return {"type": "build", "structure": need}
            return _toward(me, spot)

        if p == "operated":
            if not here_dep:
                mem["phase"] = "seek"
                mem["target"] = None
                continue
            if obs["colony_storage"]["water"] >= 200:
                return {"type": "wait"}
            mem["mined"] += 1
            return {"type": "mine"}

        raise AssertionError(f"unknown phase {p!r}")

    raise AssertionError("phase machine failed to settle")


def _next_phase(mem: dict) -> str:
    """Where the survival script should be, given actual progress."""
    if "extractor" not in mem["built"]:
        if "panel" in mem["built"]:
            return "mine2" if mem["mined"] < 7 else "site_extractor"
        return "mine1" if mem["mined"] < 4 else "site_panel"
    if "greenhouse" not in mem["built"]:
        return "site_greenhouse"
    return "operated"


def _seek(obs, mem, x, y) -> dict:
    tgt = mem["target"] or _nearest_ice(obs, mem)
    me = obs["self"]
    mem["steps"] += 1
    if tgt is None:
        dx, dy = DIRS[(mem["steps"] // 5) % 4]            # serpentine wander
        return _move(dx, dy)
    mem["target"] = tgt
    if mem["last"] == (x, y, tgt):                        # blocked last step
        mem["alt"] = not mem["alt"]
    mem["last"] = (x, y, tgt)
    ddx, ddy = _sign(tgt[0] - x), _sign(tgt[1] - y)
    if ddx and ddy:
        if mem["alt"]:
            ddx = 0
        else:
            ddy = 0
    return _move(ddx, ddy)


# --------------------------------------------------------------------------
# bot v2 — success-capable reference client, scales to crew size
# --------------------------------------------------------------------------

# fixed build order: every prefix keeps power production >= structure draw
# (panel leads each extractor/greenhouse step), survival trio first, then
# scale to 4 crew, then soak capacity, then storm hardening.
# 6 panels: storm power (6 x 1) still covers the 6-unit structure draw;
# 3rd extractor/greenhouse soak water surplus into o2/food caps.
PLAN = ["panel", "extractor", "greenhouse",
        "panel", "extractor", "greenhouse",
        "panel", "extractor", "greenhouse",
        "panel", "panel", "panel"]
# mirror of the engine's build costs (observation does not expose them —
# the worldbook teaches them to LLM agents; a guard test keeps these honest)
BUILD_COST_V2 = {"panel": 10, "extractor": 15, "greenhouse": 20}
CORE_DONE = {"panel": 2, "extractor": 2, "greenhouse": 2}  # crew-of-4 alive
BUILD_RESERVE = 15     # don't spend water below cost + this
MINE_ENERGY = 8        # only volunteer to mine with this margin
REST_TARGET = 95
BRIDGE_AT = 24         # nearly-dry threshold that sends rested crew ahead
SURPLUS_BANK = 60      # bank needed before surplus structures
SITE_RING = 5          # build sites spiral out from base within this radius


def new_memory_v2() -> dict:
    """known_ice: {(x, y): last_seen_ice_amount} — knowledge persists once
    earned (ADR-0004 revealed deposits); out-of-view tiles keep their last
    amount so crew can travel to remembered ice instead of wandering."""
    return {"known_ice": {}, "steps": 0, "last": None, "alt": False,
            "crew_at": None}


def _remember(obs: dict, mem: dict):
    """Update remembered ice amounts from view; forget only SEEN-empty."""
    ki = mem["known_ice"]
    for d in obs["visible"]["deposits"]:
        amt = d["amount"].get("ice", 0)
        t = (d["x"], d["y"])
        if amt > 0:
            ki[t] = amt
        else:
            ki.pop(t, None)


def _built_counts(obs: dict) -> dict:
    counts = {}
    for s in obs["structures"]:
        counts[s["type"]] = counts.get(s["type"], 0) + 1
    return counts


def _next_build(obs: dict):
    """Next PLAN item, with two economic governors:
    * survival emergency: o2 or food stores about to run out -> the fixing
      structure jumps the queue (paid for even from a thin bank);
    * surplus deferral: once the crew-of-4 core is up, extra structures are
      a luxury — build them only from a banked reserve, so thin worlds do
      not drown in structure water-draw they cannot feed."""
    counts = _built_counts(obs)
    storage = obs["colony_storage"]
    if all(counts.get(t, 0) >= n for t, n in CORE_DONE.items()):
        surplus_first_missing = None
        seen = {"panel": 0, "extractor": 0, "greenhouse": 0}
        for item in PLAN:
            seen[item] += 1
            if counts.get(item, 0) < seen[item]:
                surplus_first_missing = item
                break
        # panels are cheap storm insurance — only the water-eating surplus
        # (extra extractor/greenhouse) needs a banked reserve first
        if surplus_first_missing in PLAN[6:] and \
                surplus_first_missing != "panel" and \
                storage["water"] < BUILD_COST_V2[surplus_first_missing] + SURPLUS_BANK:
            return None
        return surplus_first_missing
    seen = {"panel": 0, "extractor": 0, "greenhouse": 0}
    for item in PLAN:
        seen[item] += 1
        if counts.get(item, 0) < seen[item]:
            return item
    return None


def _is_ops(obs: dict) -> bool:
    c = _built_counts(obs)
    return all(c.get(t, 0) >= n for t, n in CORE_DONE.items())


def _water_sink(obs: dict) -> int:
    """Water drawn per sol by visible crew consumption + structure inputs."""
    c = _built_counts(obs)
    crew = 1 + sum(1 for o in obs["nearby_agents"] if o["alive"])
    return crew + 2 * c.get("extractor", 0) + 1 * c.get("greenhouse", 0)


def _base_pos(obs: dict):
    for s in obs["structures"]:
        if s["type"] == "base":
            return (s["x"], s["y"])
    return None


def _site_spiral(base):
    bx, by = base
    for r in range(1, SITE_RING + 1):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if max(abs(dx), abs(dy)) == r:
                    yield (bx + dx, by + dy)


def _build_site(obs: dict, mem: dict):
    """Deterministic free tile for the next structure: spiral from BASE.
    Base is the only anchor every agent sees identically (structures are
    colony-shared; ice memory is private and drifts), so the site is
    globally stable and the builder assignment cannot oscillate."""
    anchor = _base_pos(obs)
    if anchor is None:
        return None
    occupied = {(s["x"], s["y"]) for s in obs["structures"]}
    known_dep = set(mem["known_ice"])
    for d in obs["visible"]["deposits"]:
        known_dep.add((d["x"], d["y"]))
    for spot in _site_spiral(anchor):
        if spot in occupied or spot in known_dep:
            continue
        if _terrain_abs(obs, *spot) == "c":
            continue
        return spot
    return None


def _crewpicture(obs: dict, mem: dict):
    """Self + alive visible others, each flagged for standing on live ice."""
    me = obs["self"]
    rows = [{"id": me["id"], "x": me["x"], "y": me["y"],
             "energy": me["energy"], "here": True}]
    for o in obs["nearby_agents"]:
        if o["alive"]:
            rows.append({"id": o["id"], "x": o["x"], "y": o["y"],
                         "energy": o["energy"], "here": False})
    for r in rows:
        r["on_ice"] = _deposit_amount(obs, r["x"], r["y"]) > 0
    return rows


def _mine_duty(obs: dict, mem: dict):
    """Ids of the K highest-energy crew standing on live ice.

    K = 4 during ramp (bank water fast while build plan unfinished);
    in ops K covers the water sink (crew + structure inputs) plus banking
    margin, bumped when stores run low — so a 2-agent remnant alternates
    one miner instead of burning both to empty simultaneously. Isolated
    crew are their own K-window and mine on a self-paced mine/rest cycle."""
    if not _is_ops(obs):
        k = 4
    elif obs["colony_storage"]["water"] < 30:
        k = 4                                # emergency: everyone mines
    else:
        k = max(1, (_water_sink(obs) + 3 + 7) // 8)
    cands = [r for r in _crewpicture(obs, mem)
             if r["on_ice"] and r["energy"] >= MINE_ENERGY]
    cands.sort(key=lambda r: (-r["energy"], r["id"]))
    return [r["id"] for r in cands[:k]]


def _relocate_target(obs: dict, mem: dict):
    """Best remembered ice tile to stand by: last-seen amount minus travel
    cost. In ops, tiles holding 2+ crew are penalised so the pair rotation
    can hop; during ramp crew swarm the hub instead."""
    me = obs["self"]
    spots = [(o["x"], o["y"]) for o in obs["nearby_agents"] if o["alive"]]
    scored = []
    for (tx, ty), amt in mem["known_ice"].items():
        if (tx, ty) == (me["x"], me["y"]) or amt <= 0:
            continue
        d = abs(tx - me["x"]) + abs(ty - me["y"])
        n_crew = spots.count((tx, ty))
        cluster = 15 if n_crew in (1, 2) else (-25 if n_crew >= 3 else 0)
        scored.append((amt - 3 * d + cluster, -d, tx, ty))
    if not scored:
        return None
    scored.sort(reverse=True)
    (_, _, tx, ty) = scored[0]
    return (tx, ty)


def _steer(obs: dict, mem: dict, tgt, id_off: int = 0) -> dict:
    """v1's greedy steer with blocked-step alternation. Blind seek (tgt is
    None) walks an EXPANDING spiral (run lengths 1,1,2,2,3,3,…) starting
    from an id-derived bearing, so identically-spawned agents fan out on
    different arms and coverage grows instead of looping in place."""
    me = obs["self"]
    x, y = me["x"], me["y"]
    mem["steps"] += 1
    if tgt is None:
        if mem.get("w_left", 0) <= 0:
            k = mem.get("w_k", 0)                  # completed runs
            mem["w_dir"] = (id_off + k) % 4
            mem["w_len"] = k // 2 + 1
            mem["w_k"] = k + 1
            mem["w_left"] = mem["w_len"]
        mem["w_left"] -= 1
        dx, dy = DIRS[mem["w_dir"]]
        return _move(dx, dy)
    if mem["last"] == (x, y, tgt):
        mem["alt"] = not mem["alt"]
    mem["last"] = (x, y, tgt)
    ddx, ddy = _sign(tgt[0] - x), _sign(tgt[1] - y)
    if ddx and ddy:
        if mem["alt"]:
            ddx = 0
        else:
            ddy = 0
    return _move(ddx, ddy)


def scripted_policy_v2(obs: dict, mem: dict) -> dict:
    me = obs["self"]
    x, y = me["x"], me["y"]
    _remember(obs, mem)

    # crew beacon: remember the tile the majority of nearby crew stand on;
    # ops-stranded crew walk back to the swarm across the fog of memory
    seen_crew = [o for o in obs["nearby_agents"] if o["alive"]]
    if seen_crew:
        from collections import Counter as _C
        cc = _C((o["x"], o["y"]) for o in seen_crew)
        mem["crew_at"] = max(cc.items(),
                             key=lambda kv: (kv[1],
                                             -abs(kv[0][0] - obs["self"]["x"])
                                             - abs(kv[0][1] - obs["self"]["y"])))[0]

    storage = obs["colony_storage"]
    free = obs["caps"]["water"] - storage["water"]
    here_amt = _deposit_amount(obs, x, y)
    id_off = ord(me["id"][-1]) % 4

    # 1. build assignment (one per sol, nearest capable visible crew)
    item = _next_build(obs)
    site = _build_site(obs, mem) if item else None
    if item and site and storage["water"] >= BUILD_COST_V2[item] + BUILD_RESERVE:
        crew = _crewpicture(obs, mem)
        bid = [(abs(r["x"] - site[0]) + abs(r["y"] - site[1])
                + (0 if r["energy"] >= 12 else 40), r["id"]) for r in crew]
        builder = min(bid)[1]
        if builder == me["id"]:
            if (x, y) == site:
                return {"type": "build", "structure": item}
            if me["energy"] < 12 and here_amt == 0:
                return {"type": "rest"}
            return _steer(obs, mem, site)

    # 2. mining duty. Gate is free > 0, NOT free >= yield: near the water
    #    cap a mine still withdraws min(yield, free), and ADR-0006 scores
    #    ACTUAL mined vs actual draw — a colony mining exactly its sink at
    #    the cap is sustainable every sol, and the cap self-regulates.
    duty = _mine_duty(obs, mem)
    on_duty = me["id"] in duty
    if free > 0 and here_amt > 0 and on_duty:
        return {"type": "mine"}
    if (free > 0 and here_amt > 0 and not on_duty
            and storage["water"] < 30 and me["energy"] >= MINE_ENERGY):
        return {"type": "mine"}               # emergency: stores running low

    # 3. on a live tile but off duty: refuel; and once refuelled, BRIDGE —
    #    if this tile is nearly dry, a fully-rested off-duty member walks to
    #    the next best deposit NOW, so when the duty pair's tile dies the
    #    bridge pair is already standing on live ice: the swap keeps >=2
    #    mines on every sol, which is what the ADR-0006 streak demands.
    #    Ops CONSOLIDATION first: a 2-agent tile drains its pair in sync and
    #    alternates solo mines (8/sol < sink); 3+ bodies on one tile with a
    #    2-miner energy-rank rotation is an energy-neutral steady state at
    #    exactly 2 mines/sol, so stray rested crew reinforce the crewed tile.
    if here_amt > 0:
        if me["energy"] < REST_TARGET:
            return {"type": "rest"}
        if _is_ops(obs) and here_amt < BRIDGE_AT:
            crew_here_n = sum(1 for o in obs["nearby_agents"]
                              if o["alive"] and (o["x"], o["y"]) == (x, y))
            if (crew_here_n <= 1 and mem.get("crew_at")
                    and mem["crew_at"] != (x, y)):   # swarm back to the crew
                return _steer(obs, mem, mem["crew_at"])
        if here_amt < BRIDGE_AT:
            tgt = _relocate_target(obs, mem)
            if tgt is not None:
                return _steer(obs, mem, tgt)
        return {"type": "wait"}

    # 4. off a live tile: travel to the best known deposit, or seek blindly
    if me["energy"] < 20:
        return {"type": "rest"}
    tgt = _relocate_target(obs, mem)
    if tgt is not None:
        return _steer(obs, mem, tgt)
    return _steer(obs, mem, None, id_off)     # seek: expanding spiral


# ---------------------------------------------------------------- bot v3
# ADR-0010: v2 + a maintenance instinct, so maint4 has a scripted
# reference that MAINTAINS. v2 stays frozen as the non-repairing baseline —
# LLM crews are scored against v2's "mines perfectly, never repairs".

REPAIR_TRIGGER = 66        # mechanic attends machines at/below this integrity
REPAIR_TRIGGER_OPP = 45    # non-mechanics only self-initiate below this…
REPAIR_OPP_RANGE = 2       # …and only for machines within this many tiles
REPAIR_MIN_ENERGY = 8      # repair costs 6; +2 margin to not strand myself


def new_memory_v3() -> dict:
    return new_memory_v2()                   # v3 adds no memory keys


def _repair_priority_key(obs: dict):
    """Triage by WHAT THE COLONY IS RUNNING LOW ON, not lowest integrity:
    a colony drowning in surplus power dies of starvation while the
    mechanic services panels (measured). Urgent type first, then worst."""
    st = obs["colony_storage"]
    urgent = (("greenhouse", st.get("food", 99) <= 12),
              ("extractor", st.get("o2", 99) <= 12),
              ("panel", st.get("power", 99) <= 15))

    def key(s):
        u = any(t == s["type"] and low for t, low in urgent if low)
        return (0 if u else 1, s["integrity"], s["x"], s["y"])
    return key


def scripted_policy_v3(obs: dict, mem: dict) -> dict:
    """v2 + division of labour (ADR-0010): the agent whose id ends in '3'
    (ord % 4 == 3) is the MECHANIC — it travels to the most-broken machine
    and repairs it; everyone else keeps v2's mining economy and only fixes
    a badly-hurt (<=45) machine within 2 tiles in passing. One mechanic
    costs the crew at most 25% of mining throughput; a repair-all crew
    starves the water ledger trying to be tidy (measured under maint4
    tuning: dead by sol 38). With the tuned maint4: v2 dies 5/5 seeds,
    v3 caps 5/5. In non-degradation worlds no structure carries integrity,
    so this is literally scripted_policy_v2 — byte-identical."""
    me = obs["self"]
    x, y = me["x"], me["y"]
    broken = sorted(
        (s for s in obs["structures"]
         if isinstance(s.get("integrity"), int)
         and s["integrity"] <= REPAIR_TRIGGER),
        key=_repair_priority_key(obs))
    if broken:
        mechanic = ord(me["id"][-1]) % 4 == 3
        target = broken[0] if mechanic else next(
            (s for s in broken
             if s["integrity"] <= REPAIR_TRIGGER_OPP
             and abs(s["x"] - x) + abs(s["y"] - y) <= REPAIR_OPP_RANGE),
            None)
        if target is not None:
            tgt = (target["x"], target["y"])
            if (x, y) == tgt:
                if me["energy"] >= REPAIR_MIN_ENERGY:
                    return {"type": "repair"}
                return {"type": "rest"}
            if me["energy"] >= 12:          # one step (2) + reserve
                return _steer(obs, mem, tgt)
            return {"type": "rest"}          # too tired: recover, retry next sol
    return scripted_policy_v2(obs, mem)
