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
    _LEAN["active"] = False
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
BUILD_COST_V2 = {"panel": 10, "extractor": 15, "greenhouse": 20,
                 "generator": 12, "store": 10,
                 "medbay": 20}          # mirror of engine BUILD_COST
# ADR-0011 (workshop): policy context for bot v4 episodes. One policy per
# episode (runner guarantee), so a module flag is safe and keeps v2/v3
# call sites untouched.
_LEAN = {"active": False}
POWER_LV_TRIGGER = 15        # store this low -> workshop act on that ledger
MAX_LEVEL_LV = 3             # mirror of rules.MAX_LEVEL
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
    _LEAN["active"] = False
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
      not drown in structure water-draw they cannot feed.
    ADR-0011: while the LEAN flag is on (bot v4 episodes) the plan is one
    of each core room — duplication only by explicit workshop decision."""
    counts = _built_counts(obs)
    storage = obs["colony_storage"]
    if _LEAN["active"]:
        # ADR-0012: in a storeroom world the death timer is AIR — the trio
        # order becomes extractor first (power without air is heat death;
        # air without power can be bridged by the starting panel pool).
        order = (("extractor", "panel", "greenhouse")
                 if obs["self"].get("carried") is not None
                 else ("panel", "extractor", "greenhouse"))
        for t in order:
            if counts.get(t, 0) < 1:
                return t
        if storage["power"] <= POWER_LV_TRIGGER and \
                not counts.get("generator"):
            return "generator"
        return None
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
    if _LEAN["active"]:
        return all(c.get(t, 0) >= 1
                   for t in ("panel", "extractor", "greenhouse"))
    return all(c.get(t, 0) >= n for t, n in CORE_DONE.items())


def _water_sink(obs: dict) -> int:
    """Water drawn per sol by visible crew consumption + structure inputs.
    ADR-0011: structure inputs scale with room LEVEL (v2/v3 worlds carry no
    levels — get-default keeps those runs byte-identical)."""
    crew = 1 + sum(1 for o in obs["nearby_agents"] if o["alive"])
    w = 0
    for s in obs["structures"]:
        lv = s.get("level", 1)
        if s["type"] == "extractor":
            w += 2 * lv
        elif s["type"] == "greenhouse":
            w += 1 * lv
    return crew + w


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


def new_memory_v4() -> dict:
    return new_memory_v2()


def _lv(s: dict) -> int:
    return s.get("level", 1)


def _workshop_plan(obs: dict):
    """The workshop decision beyond building the trio: upgrade the room
    whose ledger is thinnest. Returns the target structure or None.
    ("thinnest" = store at/below POWER_LV_TRIGGER; otherwise mining
    economics rule and no upgrade is forced.)

    Storeroom-world boot override: a lv1 extractor against 4 crew is
    NET-NEGATIVE air (2 o2/sol in, 4 out), so upgrading it can outrank
    the unfinished trio — the colony dies of asphyxiation before a food
    room ever pays off (three probe runs proved the order, 2026-12-06)."""
    counts = _built_counts(obs)
    st = obs["colony_storage"]
    storeroom = obs["self"].get("carried") is not None
    trio_done = all(counts.get(t, 0) >= 1
                    for t in ("panel", "extractor", "greenhouse"))
    if not trio_done:
        if not (storeroom and st.get("o2", 0) <= BOOT_UPGRADE_AT
                and counts.get("extractor", 0) >= 1):
            return None
        cands = [s for s in obs["structures"]
                 if s["type"] == "extractor" and _lv(s) < 2]   # boot: 1->2
        return min(cands, key=lambda s: (_lv(s), s["x"], s["y"])) if cands \
            else None
    short = {"panel": st.get("power", 0), "extractor": st.get("o2", 0),
             "greenhouse": st.get("food", 0)}
    trig = BOOT_UPGRADE_AT if storeroom else POWER_LV_TRIGGER
    if min(short.values()) > trig:
        return None
    worst = min(short, key=lambda t: short[t])
    # storeroom worlds cap life-support rooms at lv2: lv3 extractor/GH
    # double the water INPUT (6+3/sol) past what mine-hauls can fund —
    # lv2 is the steady state (o2 4 = crew 4, food 4 = crew 4). Panels
    # stay upgradeable: power costs water nothing. (probe 2026-12-06)
    cap_lv = (2 if (storeroom and worst in ("extractor", "greenhouse"))
              else MAX_LEVEL_LV)
    cands = [s for s in obs["structures"]
             if s["type"] == worst and _lv(s) < cap_lv]
    if not cands:
        return None
    return min(cands, key=lambda s: (_lv(s), s["x"], s["y"]))


CARRY_CAP_V4 = 64          # mirror of workshop5 storeroom.carry_cap
                           # (workshop4 worlds run 48 packs; the engine is
                           # the real cap — this only times bot decisions)
NEED_WATER = 5             # pocket rations that trigger a fetch trip —
NEED_FOOD = 5              # sized to survive the WORST walk back to a store
DEPOSIT_AT = 40            # bank only near-full packs (v4.2): one extra
                           # mine per trip (~64 water/store-visit) — the
                           # 120-sol campaigns died ~15% under water demand.
                           # A threshold UNDER fetch_water makes a hungry
                           # crew fetch -> bank -> fetch and starve
                           # standing on a full storeroom (probe, 2026-12-06)
BOOT_UPGRADE_AT = 50       # storeroom boot: upgrade extractor/o2 while the
                           # o2 pool is still above this (lv1 net is negative
                           # against a 4-crew: 2 o2/sol in, 4 out)


def _store_dist(obs: dict):
    """(dist, store) to nearest live storeroom, or (None, None)."""
    me = obs["self"]
    best = None
    for s in obs["storerooms"]:
        d = abs(s["x"] - me["x"]) + abs(s["y"] - me["y"])
        if best is None or d < best[0]:
            best = (d, s)
    return best if best else (None, None)


def _fetch_trip(obs: dict, mem: dict) -> dict:
    """Go to the nearest live storeroom and draw rations/water."""
    me = obs["self"]
    d, s = _store_dist(obs)
    if s is None:
        return {"type": "wait"}           # dead stores: caller routes repair
    if (me["x"], me["y"]) == (s["x"], s["y"]):
        return {"type": "fetch"}
    if me["energy"] < 4:
        return {"type": "rest"}
    return _steer(obs, mem, (s["x"], s["y"]))


def _logistics_policy_v4(obs: dict, mem: dict) -> dict:
    m = _logistics_core(obs, mem)
    mem["_prev"] = m.get("type")
    return m


def _logistics_core(obs: dict, mem: dict) -> dict:
    """ADR-0012: the storeroom-world flow for bot v4. Pockets are life:
    eat/deposit/fetch trips are hard constraints, builds carry their own
    price, and a dead storeroom is the top repair target for ANY crew.

    Order matters (three probe deaths taught us): assign the workshop job
    BEFORE banking, because a deposit banks the WHOLE pocket — a builder
    that deposits loses its build capital (0↔14 oscillation, nothing ever
    got built). So: emergency -> job -> deposit (holders exempt) -> eat
    -> build -> repair -> haul -> travel."""
    me = obs["self"]
    x, y = me["x"], me["y"]
    carried = me["carried"]
    cap = CARRY_CAP_V4

    # 0. stores dead (or dying): collective emergency — the whole crew can
    #    eat only while a store stands. Anyone repairs it, mechanic or not.
    stores = [s for s in obs["structures"]
              if s["type"] in ("base", "store")]
    critical = [s for s in stores if s.get("integrity", 100) <= 30]
    if critical:
        tgt = min(critical, key=lambda s: (s["integrity"], s["x"], s["y"]))
        if (x, y) == (tgt["x"], tgt["y"]):
            return ({"type": "repair"} if me["energy"] >= 8
                    else {"type": "rest"})
        if me["energy"] >= 12:
            return _steer(obs, mem, (tgt["x"], tgt["y"]))
        return {"type": "rest"}

    # 0b. LIFE-SUPPORT EMERGENCY (bot v4.1 — 10-seed sweep 2026-12-06:
    #     every colony died asphyxiation at extractor/panel integrity
    #     36-42, because the emergency block above only guards base/store
    #     <=30 and the fetch intercept further down preempted v3's upkeep
    #     pass — the crew fetched water while the air ran out). panel /
    #     extractor / greenhouse under INTEGRITY_EMERG, or their output
    #     resource at EMERG_RES, pulls the two nearest able crew; once a
    #     resource hits <=8 everyone is a mechanic. Repair is performed
    #     standing ON the structure tile (engine rule).
    INTEGRITY_EMERG, EMERG_RES = 50, 12
    LS_RES = {"panel": "power", "extractor": "o2", "greenhouse": "food"}
    cs = obs["colony_storage"]
    ls_emerg = [s for s in obs["structures"]
                if s["type"] in LS_RES
                and (s.get("integrity", 100) <= INTEGRITY_EMERG
                     or cs.get(LS_RES[s["type"]], 99) <= EMERG_RES)]
    if ls_emerg:
        ls_emerg.sort(key=lambda s: (s.get("integrity", 100), s["x"], s["y"]))
        tgt = ls_emerg[0]
        res_left = cs.get(LS_RES[tgt["type"]], 99)
        if res_left > 8:                     # critical air: whole crew
            crew = sorted(_crewpicture(obs, mem),
                          key=lambda r: (abs(r["x"] - tgt["x"])
                                         + abs(r["y"] - tgt["y"]), r["id"]))
            responders = {r["id"] for r in crew[:2]}
            if me["id"] not in responders:
                pass                          # not my call, keep the flow
            else:
                if (x, y) == (tgt["x"], tgt["y"]):
                    return ({"type": "repair"} if me["energy"] >= REPAIR_MIN_ENERGY
                            else {"type": "rest"})
                if me["energy"] >= 12:
                    return _steer(obs, mem, (tgt["x"], tgt["y"]))
                return {"type": "rest"}
        elif (x, y) != (tgt["x"], tgt["y"]):
            return (_steer(obs, mem, (tgt["x"], tgt["y"]))
                    if me["energy"] >= 12 else {"type": "rest"})
        elif me["energy"] >= REPAIR_MIN_ENERGY:
            return {"type": "repair"}

    # 1. the workshop job and its sticky holder come FIRST. Sticky because
    #    recomputing "nearest crew" every sol makes the job bounce between
    #    diverging crew; the job key comes from the shared observation, so
    #    every private memory derives the same assignment deterministically.
    item = _next_build(obs)
    upg = _workshop_plan(obs)
    if upg is not None and item == "greenhouse":
        item = None                       # boot upgrade beats food start
    site = _build_site(obs, mem) if item else None
    job_id = None
    if item is not None:
        job_id = ["build", item]
    elif upg is not None:
        # no structure ids in the observation — position + type identifies
        job_id = ["upgrade", upg["type"], upg["x"], upg["y"]]
    if (job_id and job_id[0] == "upgrade" and not any(
            s["type"] == job_id[1] and s["x"] == job_id[2]
            and s["y"] == job_id[3] and s.get("level", 1) < MAX_LEVEL_LV
            for s in obs["structures"])):
        mem["job"] = job_id = None            # target gone or maxed: forget it
    if job_id != mem.get("job"):
        mem["job"] = job_id
        mem["job_holder"] = None
        mem["job_spot"] = (list(site) if item is not None
                           else [upg["x"], upg["y"]] if upg is not None
                           else None)
    if job_id and mem.get("job_holder") is None and mem.get("job_spot"):
        # holder chosen ONCE per job: nearest-at-spawn, id tie-break
        crew = _crewpicture(obs, mem)
        jx, jy = mem["job_spot"]
        mem["job_holder"] = min((abs(r["x"] - jx) + abs(r["y"] - jy)
                                 + (0 if r["energy"] >= 12 else 40),
                                 r["id"]) for r in crew)[1]
    holding = (job_id is not None and mem.get("job_holder") == me["id"]
               and mem.get("job_spot"))

    # 2. bank the load. Standing on a store with a heavy pack feeds the
    #    POOL — the extractor and greenhouse drink from the pool, pockets
    #    keep nobody alive at colony scale. The job holder NEVER banks
    #    while holding: its pack is build capital, and with a running
    #    extractor the pool sits below any dry-threshold permanently — the
    #    first such exemption still ate the boot upgrade's 17 water bank
    #    (probe, 2026-12-06). Everyone else banks at DEPOSIT_AT.
    d_store, store = _store_dist(obs)
    at_store = store and (x, y) == (store["x"], store["y"])
    if (at_store and not holding and carried["water"] >= DEPOSIT_AT
            and mem.get("_prev") != "fetch"):   # never bank one's own fetch
        return {"type": "deposit"}

    # 3. personal rations run the schedule
    if carried["water"] < NEED_WATER or carried["food"] < NEED_FOOD:
        return _fetch_trip(obs, mem)

    # 4. the holder walks its job to site and pays from the pocket
    if holding:
        kind = job_id[0]
        cost = BUILD_COST_V2.get(job_id[1], 99)
        target = tuple(mem["job_spot"])
        if carried["water"] >= cost + 2:
            if (x, y) == target:
                if kind == "build":
                    return {"type": "build", "structure": job_id[1]}
                return ({"type": "upgrade"} if me["energy"] >= 10
                        else {"type": "rest"})
            if me["energy"] >= 12:
                return _steer(obs, mem, target)
            return {"type": "rest"}
        if obs["colony_storage"]["water"] >= 4:
            return _fetch_trip(obs, mem)          # fill the pack first
        # dry pool: holder hauls first (falls through); job stays theirs

    # 3. routine machine upkeep: v3 triage for the mechanic, opportunistic
    #    for the rest — but only with pocket margin (nobody dies mid-repair)
    m = scripted_policy_v3(obs, mem)
    if m.get("type") == "repair":
        return m

    # 4. the haul: stand on ice -> mine until the pack is heavy -> walk to
    #    a store (the deposit itself fires from step 1 once we're on it)
    here_amt = _deposit_amount(obs, x, y)
    if here_amt > 0:
        if carried["water"] >= DEPOSIT_AT:
            if store and (x, y) != (store["x"], store["y"]):
                return _steer(obs, mem, (store["x"], store["y"])) \
                    if me["energy"] >= 12 else {"type": "rest"}
        if cap - carried["water"] >= 8 and me["energy"] >= 8:
            return {"type": "mine"}
        if me["energy"] < 8:
            return {"type": "rest"}
        return {"type": "wait"}

    # 5. not on ice: refill margin cheaply at a store if close, else travel
    if me["energy"] < 20:
        return {"type": "rest"}
    tgt = _relocate_target(obs, mem)
    # miners work a radius around the bank (distant fields = slow death by
    # walking) and CLAIM a field by id round-robin — "yield to the nearest
    # peer" collapsed into musical chairs where nobody dug (probe 2026-12-06)
    if store is not None:
        sx, sy = store["x"], store["y"]
        fields = sorted((t for t, amt in mem["known_ice"].items()
                         if amt > 0 and abs(t[0] - sx) + abs(t[1] - sy) <= 8),
                        key=lambda t: (abs(t[0] - sx) + abs(t[1] - sy),
                                       t[0], t[1]))
        if fields:
            tgt = fields[ord(me["id"][-1]) % len(fields)]
        elif tgt is not None and \
                abs(tgt[0] - sx) + abs(tgt[1] - sy) > 8:
            tgt = None                     # nothing workable near the bank
    if tgt is not None:
        return _steer(obs, mem, tgt)
    return _steer(obs, mem, None, ord(me["id"][-1]) % 4)


def scripted_policy_v4(obs: dict, mem: dict) -> dict:
    """ADR-0011 lean crew: one of each room, upgrades and generators instead
    of duplicates. Runs the v2 machinery under the LEAN plan flag (trio
    only, ops mode with one of each) and v3's repair instinct; the extra
    workshop decision is upgrading the room whose ledger runs thinnest."""
    _LEAN["active"] = True
    me = obs["self"]
    x, y = me["x"], me["y"]
    _remember(obs, mem)

    # 0. storeroom worlds (ADR-0012): pockets, hauls and fetches run the
    #    whole schedule — dedicated logistics flow takes over entirely.
    if "carried" in me:
        return _logistics_policy_v4(obs, mem)

    # 1. maintenance first (v3 instinct)
    m = scripted_policy_v3(obs, mem)
    if m.get("type") == "repair":
        return m

    # 2. upgrade assignment (one per sol, nearest capable visible crew)
    tgt_struct = _workshop_plan(obs)
    if tgt_struct is not None \
            and obs["colony_storage"]["water"] >= \
            BUILD_COST_V2.get(tgt_struct["type"], 99) + BUILD_RESERVE:
        crew = _crewpicture(obs, mem)
        uid = min((abs(r["x"] - tgt_struct["x"])
                   + abs(r["y"] - tgt_struct["y"])
                   + (0 if r["energy"] >= 12 else 40), r["id"])
                  for r in crew)[1]
        if uid == me["id"]:
            if (x, y) == (tgt_struct["x"], tgt_struct["y"]):
                if me["energy"] >= 10:
                    return {"type": "upgrade"}
                return {"type": "rest"}
            if me["energy"] >= 12:
                return _steer(obs, mem,
                              (tgt_struct["x"], tgt_struct["y"]))

    # 3. trio/generator build + mining economics (v2 under LEAN flag; the
    #    repair answer above was computed before the flag — re-ask v3 so
    #    the mechanic keeps servicing machines)
    return scripted_policy_v3(obs, mem)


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
