"""Ursina app: assembles terrain + colony + agents + env + cameras and
drives them from engine snapshots. Renderer-side only.
"""
import os
import math
from .c3 import C, lerp
from ursina.models.procedural.cone import Cone
from ursina.models.procedural.cylinder import Cylinder
from ursina import Ursina, Text, color, Vec3, Entity, invoke
from .c3 import C, lerp
from ursina.models.procedural.cone import Cone
from ursina.models.procedural.cylinder import Cylinder
from ursina import time as utime

from . import __version__
from .sim_bridge import TraceSource
from .terrain import MarsTerrain, scatter_rocks, build_mountains, CELL
from .colony import build_colony
from .structures3d import Village
from .agents3d import Agent3D, AGENT_COLORS
from .camera_rig import CameraRig
from .env import MarsEnv

HELP = ("[1]iso [2]free [3]top [4]third [5]first  Q next agent  "
        "[ / ] prev/next sol  SPACE play/pause  R roofs  V storm")


class MarsColonyApp(Entity):
    def __init__(self, trace_path, start_sol=0, speed=2.0, roofs=False,
                 window_size=(1280, 720), **kw):
        self.engine = Ursina(title=f"Mars Colony 3D — {os.path.basename(trace_path)}",
                             size=window_size, fullscreen=False, audio=False,
                             editor_ui_enabled=False, development_mode=False,
                             **kw)
        super().__init__()
        self.source = TraceSource(trace_path)
        snap0 = self.source.snapshot(start_sol)
        self.sol = start_sol
        self.speed = speed
        self.playing = False
        self.roofs_on = roofs

        # engine grid centre -> world centre
        gw, gh = snap0["grid"]["w"], snap0["grid"]["h"]
        self.grid_w, self.grid_h = gw, gh
        self.colony_center = (gw * CELL / 2, gh * CELL / 2)

        self.terrain = MarsTerrain(snap0["grid"], snap0["deposits"])
        scatter_rocks(self.terrain)
        build_mountains(self.terrain)
        if kw.pop("big_colony", False):     # legacy phase-1 architecture
            self.buildings, self.colony_group = build_colony(
                scene_root(), self.colony_center, roofs=roofs)
        else:
            self.buildings, self.colony_group = {}, None
        self.village = Village(scene_root(), self.colony_center, self.terrain)
        self._deposit_marks = {}
        self._struct_props = {}
        self.env = MarsEnv(self)
        self.playing = False
        self.agents = [Agent3D(i + 1, AGENT_COLORS[i]) for i in range(4)]
        self.rig = CameraRig(self)
        from .minimap import Minimap
        self.minimap = Minimap(self)

        # Edge-anchored (Fabian frame QA 2026-12-07): the old center-anchored
        # positions were tuned on 16:9 and clipped BOTH screen edges at
        # 1100x900 viewport. origin=(±1,0) pins text to its own left/right
        # edge, so it can never run off-screen regardless of text width.
        self.hud = Text(position=(-0.42, 0.46), scale=1.15,
                        color=color.white, origin=(0, 0))
        self.hud2 = Text(position=(-0.42, 0.32), scale=0.9,
                         color=C(0.75, 0.8, 0.88), origin=(0, 0))
        self.help = Text(position=(0.0, -0.46), scale=0.8,
                         color=C(0.6, 0.65, 0.7), origin=(0, 0))
        self.help.text = HELP
        self._acc = 0.0
        self.crew_markers = None    # list[agents3d.CrewMarker] | None
        self.update_snapshot(self.sol)

    def enable_crew_markers(self):
        """On-screen dot+ID crew tags that geometry can never occlude."""
        from .agents3d import CrewMarker
        if self.crew_markers is None:
            self.crew_markers = [
                CrewMarker(k + 1, AGENT_COLORS[k]) for k in
                range(len(self.agents))]
        self._sync_crew_markers()

    def _sync_crew_markers(self):
        if not self.crew_markers:
            return
        for ag, m in zip(self.agents, self.crew_markers):
            m.set_pose(ag.root, ag.alive)

    # ------------------------------------------------------------------
    def agent_positions(self, i):
        """World positions of the 4 agents at trace index i (no side effects)."""
        s = self.source.snapshot(max(0, min(i, len(self.source) - 1)))
        cx, cz = self.colony_center
        out = []
        for k in range(4):
            eng = None
            for a in s["agents"]:
                if a["id"] in (f"a{k + 1}", f"agent_{k}"):
                    eng = a
            if eng is None and k < len(s["agents"]):
                eng = s["agents"][k]
            if eng is None:
                out.append(None)
                continue
            wx = (eng["x"] + 0.5) * CELL
            wz = (eng["y"] + 0.5) * CELL
            y = 0.35 if abs(wx - cx) < 56 and abs(wz - cz) < 56 \
                else self.terrain.height(wx, wz)
            out.append((wx, wz, y, eng["alive"], eng))
        return out

    def update_snapshot(self, i):
        self.sol = max(0, min(i, len(self.source) - 1))
        s = self.source.snapshot(self.sol)
        cx, cz = self.colony_center
        # agents
        for k, ag in enumerate(self.agents):
            eng = None
            for a in s["agents"]:
                if a["id"] == f"a{k + 1}" or a["id"] == f"agent_{k}" or k == 0 and a["id"] == "a1":
                    eng = a
            if eng is None and k < len(s["agents"]):
                eng = s["agents"][k]
            if eng is None:
                ag.root.enabled = False
                continue
            wx = (eng["x"] + 0.5) * CELL - cx + self.colony_center[0]
            wz = (eng["y"] + 0.5) * CELL - cz + self.colony_center[1]
            y = self.terrain.height(wx, wz)
            if y > 4:            # buildings sit on the flat pad; keep visible
                y = 0.35
            ag.set_engine_pose(wx, wz, 0.35 if abs(wx - cx) < 56 and abs(wz - cz) < 56 else y,
                               alive=eng["alive"])
            ag.set_status(eng.get("energy", 0), eng.get("health", 0))
        self._sync_crew_markers()
        # engine-built structures -> walkable rooms (phase 3)
        self.village.sync(s["structures"], s["sol"], s["storage"])
        # deposits glow / depletion
        for dkey, dep in s["deposits"].items():
            gx, gy = (int(v) for v in dkey.split(","))
            live = any(v > 0 for v in dep.values())
            mark = self._deposit_marks.get(dkey)
            if mark is None:
                wx = (gx + 0.5) * CELL
                wz = (gy + 0.5) * CELL
                y = self.terrain.height(wx, wz) + 0.06
                mark = Entity(position=(wx, y, wz), scale=(CELL * 0.8, 0.1, CELL * 0.8),
                              color=C(0.2, 0.55, 0.9, 0.45),
                              model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1))
                self._deposit_marks[dkey] = mark
            mark.color = C(0.2, 0.55, 0.9, 0.55) if live \
                else C(0.25, 0.25, 0.28, 0.25)
        # storm from engine weather
        self.env.set_storm(s["weather"].get("storm_ticks_left", 0) > 0)
        # HUD
        stor = s["storage"]
        sus = s.get("sustain") or {}
        hud = (f"SOL {s['sol']} / {len(self.source)}   "
               f"time {int(self.env.t*24):02d}:{int(self.env.t*24%1*60):02d}\n"
               f"power {stor['power']:.0f}   water {stor['water']:.0f}   "
               f"o2 {stor['o2']:.0f}   food {stor['food']:.0f}\n"
               f"streak {sus.get('streak','-')}   "
               f"storm: {'ACTIVE' if s['weather'].get('storm_ticks_left',0)>0 else 'clear'}")
        if s["episode_over"]:
            hud += f"\nEPISODE OVER: {s['episode_over']['outcome'].upper()}"
        self.hud.text = hud
        self.hud2.text = f"camera: {self.rig.mode}" + (" (following a%02d)" % (self.rig.follow + 1)
                       if getattr(self.rig, "hud_follow", True) else "")

    def _struct_prop(self, stype, x, y, z):
        if stype == "panel":
            p = Entity(position=(x, y + 0.8, z), rotation_x=-28,
                       model="cube", scale=(3.2, 0.18, 2.0),
                       color=C(0.07, 0.09, 0.16), shininess=90)
            Entity(model="cube", parent=p, position=(0, -0.5, 0),
                   scale=(0.3, 1.0, 0.3), color=C(0.3, 0.3, 0.33))
            return p
        if stype == "extractor":
            p = Entity(position=(x, y, z), model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1),
                       scale=(2.2, 2.6, 2.2), color=C(0.25, 0.45, 0.75))
            return p
        if stype == "greenhouse":
            p = Entity(position=(x, y, z), model="sphere", scale=(3.2, 1.8, 3.2),
                       color=C(0.3, 0.7, 0.4, 0.65), transparent=True)
            return p
        return Entity(position=(x, y + 1, z), model="cube", scale=2.4,
                      color=C(0.85, 0.65, 0.15))

    # ------------------------------------------------------------------
    def focus_agent_pos(self, idx):
        p = self.agent_positions(self.sol)
        a = p[idx] if 0 <= idx < len(p) else None
        return (a[0], a[1]) if a else None

    def update(self):
        dt = time_step = utime.dt
        self.rig.handle_input(dt)
        self.rig.update()
        if not getattr(self, "_manual_roofs", False):
            from ursina import camera as _cam
            self.village.cutaway(self.focus_agent_pos(self.rig.follow),
                                 (_cam.world_position.x, _cam.world_position.z))
        sun_el = self.env.update(dt)
        for ag in self.agents:
            ag.animate(dt)
        self._sync_crew_markers()
        self.minimap.update()
        self.hud2.text = f"camera: {self.rig.mode}" + (" (following a%02d)" % (self.rig.follow + 1)
                       if getattr(self.rig, "hud_follow", True) else "")
        # day/night inside a sol, 1 sol = self.speed real seconds
        if self.playing:
            self._acc += dt
            if self._acc >= self.speed:
                self._acc = 0
                if self.sol < len(self.source) - 1:
                    self.update_snapshot(self.sol + 1)
                else:
                    self.playing = False
        self.sun_el = sun_el

    def input(self, key):
        if key == "[":
            self.update_snapshot(self.sol - 1)
        elif key == "]":
            self.update_snapshot(self.sol + 1)
        elif key == "space":
            self.playing = not self.playing
        elif key == "r":
            self.roofs_on = not self.roofs_on
            self._manual_roofs = True       # stop auto cutaway
            self.village.set_all_roofs(self.roofs_on)
            for b in self.buildings.values():
                b.set_roof(self.roofs_on)
        elif key == "v":
            self.env.set_storm(self.env.storm_target < 0.5)
        elif key == "escape":
            invoke(sys.exit, delay=0.1)


import sys  # noqa: E402  (used in input())


def scene_root():
    return Entity()
