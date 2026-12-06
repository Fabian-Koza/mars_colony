"""Crew figures — bean-suit style (Fabian's reference, 2026-12-05):
domed pill body (head+torso merged, no arms), silver visor bump front,
backpack box back in a darker suit shade, two stubby legs with boot
bands. Body color = the agent's accent (Among Us style read at distance);
ID on the chest, nameplate overhead, ground ring for iso distance.
Positions are driven ONLY by engine state — this module never moves them
itself; it lerps toward whatever the sim reports.
"""
import math
from .c3 import C, lerp
from ursina.models.procedural.cone import Cone
from ursina.models.procedural.cylinder import Cylinder
from ursina import Entity, Text, color, Vec3, curve

AGENT_COLORS = [C(0.20, 0.45, 0.95),   # 01 blue
                C(0.95, 0.55, 0.10),   # 02 orange
                C(0.20, 0.75, 0.35),   # 03 green
                C(0.65, 0.35, 0.90)]   # 04 purple
VISOR = C(0.78, 0.82, 0.88)
BOOT = C(0.22, 0.22, 0.26)
INSTANT = False   # True = snap agents (video mode); False = tween walks


def _mix(a, b, k):
    return C(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k,
             a.b + (b.b - a.b) * k)


class Agent3D:
    def __init__(self, agent_id, accent, parent=None):
        self.id = agent_id
        self.alive = True
        # parent=None in ursina 8.x = DETACHED entity (never in the render
        # tree — agents were invisible in every video until 2026-12-05).
        # 0.68 x 1.9u bean = 1.3u tall vs 4.0u room ceilings (Fabian fix
        # 2026-12-06: at 0.85 the chase cam still made the crew read taller
        # than the walls). Ref ratio (Lockdown Protocol shots): character
        # ~1/3 of ceiling height — small crew, big heroic facility.
        from ursina import scene as _scene
        self.root = Entity(parent=parent if parent is not None else _scene,
                           scale=0.68)
        c = self.root
        suit = accent
        pack = _mix(accent, C(0.25, 0.25, 0.30), 0.45)
        # --- stubby legs (swing while walking) + boot bands
        self.leg_l = Entity(model=Cylinder(resolution=10, radius=0.13,
                                           start=0, height=0.46),
                            parent=c, position=(-0.14, 0.46, 0), color=suit)
        self.leg_r = Entity(model=Cylinder(resolution=10, radius=0.13,
                                           start=0, height=0.46),
                            parent=c, position=(0.14, 0.46, 0), color=suit)
        for lx in (-0.14, 0.14):
            Entity(model=Cylinder(resolution=10, radius=0.145, start=0,
                                  height=0.13), parent=c,
                   position=(lx, 0.13, 0), color=BOOT)
        # --- bean body: column + dome (head and torso are one mass)
        Entity(model=Cylinder(resolution=14, radius=0.36, start=0,
                              height=0.80), parent=c,
               position=(0, 0.46, 0), color=suit, smooth=True)
        Entity(model="sphere", parent=c, position=(0, 1.26, 0), scale=0.72,
               color=suit, smooth=True)
        # --- visor bump (front, upper third): wide silver capsule
        Entity(model="sphere", parent=c, position=(0, 1.32, 0.28),
               scale=(0.44, 0.28, 0.26), color=VISOR, shininess=90,
               smooth=True)
        # --- backpack box (back, mid height) in a darker suit shade
        Entity(model="cube", parent=c, position=(0, 1.00, -0.40),
               scale=(0.42, 0.44, 0.22), color=pack)
        # --- ID on the belly + nameplate/status overhead
        Text(text=f"A{agent_id:02d}", parent=c, position=(0, 0.85, 0.38),
             scale=0.24, color=color.black, origin=(0, 0))
        self.name_label = Text(text=f"AGENT {agent_id:02d}", parent=c,
                               position=(0, 2.15, 0), scale=0.9,
                               color=accent, origin=(0, 0), billboard=True)
        self.status_label = Text(text="", parent=c, position=(0, 1.95, 0),
                                 scale=0.7, color=color.white, origin=(0, 0),
                                 billboard=True)
        self._phase = agent_id * 1.7
        self._moving = False
        # ground ring so the agent reads from orbit/iso distance
        Entity(model=Cylinder(resolution=16, radius=0.5, start=-0.5, height=1),
               parent=self.root, position=(0, 0.06, 0), scale=(2.6, 0.12, 2.6),
               color=C(accent.r, accent.g, accent.b, 0.5), transparent=True)

    def set_engine_pose(self, x, z, y_ground, facing_deg=None, alive=True):
        target = Vec3(x, y_ground, z)
        dist = (target - self.root.position).length()
        self._moving = dist > 0.3
        self.alive = alive
        self.root.enabled = True
        self.root.alpha = 1.0 if alive else 0.35
        if self._moving and not INSTANT:
            self.root.animate_position(target, 0.45, curve=curve.in_out_quad)
            if facing_deg is not None:
                self.root.animate_rotation_y(facing_deg, 0.3)
        else:
            self.root.position = target
            if facing_deg is not None:
                self.root.rotation_y = facing_deg

    def animate(self, dt):
        # bean walk: leg swing + a slight waddle roll (no arms to pump)
        if not self._moving:
            self.leg_l.rotation_x = lerp3(self.leg_l.rotation_x, 0)
            self.leg_r.rotation_x = lerp3(self.leg_r.rotation_x, 0)
            self.root.rotation_z = lerp3(self.root.rotation_z, 0)
            return
        self._phase += dt * 9
        s = math.sin(self._phase) * 24
        self.leg_l.rotation_x = s
        self.leg_r.rotation_x = -s
        self.root.rotation_z = math.sin(self._phase) * 3

    def set_status(self, energy, health):
        self.status_label.text = f"E{int(energy)} H{int(health)}"


def lerp3(cur, target, speed=12.0):
    return cur + (target - cur) * min(1.0, speed * 0.016)
