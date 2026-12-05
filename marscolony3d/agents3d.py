"""Four humanoid agents (spec §5): suit, helmet, reflective visor,
backpack, ID number, accent colour, nameplate, walk animation.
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
SUIT = C(0.90, 0.90, 0.92)
VISOR = C(0.30, 0.50, 0.65)
INSTANT = False   # True = snap agents (video mode); False = tween walks


class Agent3D:
    def __init__(self, agent_id, accent, parent=None):
        self.id = agent_id
        self.alive = True
        # 2.0 read as a giant next to the buildings (Fabian, 2026-12-05);
        # 1.6 keeps figures legible while structures dominate the skyline.
        # parent=None in ursina 8.x = DETACHED entity (never in the render
        # tree — agents were invisible in every video until 2026-12-05)
        from ursina import scene as _scene
        self.root = Entity(parent=parent if parent is not None else _scene,
                           scale=1.6)
        c = self.root
        # legs
        self.leg_l = Entity(model="cube", parent=c, position=(-0.22, 0.55, 0),
                            scale=(0.34, 1.1, 0.4), color=SUIT)
        self.leg_r = Entity(model="cube", parent=c, position=(0.22, 0.55, 0),
                            scale=(0.34, 1.1, 0.4), color=SUIT)
        # torso + accent chest plate
        Entity(model="cube", parent=c, position=(0, 1.55, 0),
               scale=(0.95, 1.05, 0.6), color=SUIT)
        Entity(model="cube", parent=c, position=(0, 1.65, 0.31),
               scale=(0.6, 0.5, 0.08), color=accent)
        # arms
        self.arm_l = Entity(model="cube", parent=c, position=(-0.62, 1.6, 0),
                            scale=(0.28, 0.95, 0.34), color=SUIT)
        self.arm_r = Entity(model="cube", parent=c, position=(0.62, 1.6, 0),
                            scale=(0.28, 0.95, 0.34), color=SUIT)
        # backpack (O2) + accent stripe
        Entity(model="cube", parent=c, position=(0, 1.65, -0.45),
               scale=(0.7, 0.9, 0.35), color=C(0.65, 0.66, 0.70))
        Entity(model="cube", parent=c, position=(0, 1.65, -0.64),
               scale=(0.7, 0.15, 0.05), color=accent)
        # helmet + reflective visor + accent ring
        Entity(model="sphere", parent=c, position=(0, 2.45, 0), scale=0.78,
               color=SUIT, smooth=True)
        Entity(model="sphere", parent=c, position=(0, 2.45, 0.24), scale=0.60,
               color=VISOR, shininess=100, smooth=True)
        Entity(model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1), parent=c, position=(0, 2.12, 0),
               scale=(0.62, 0.14, 0.62), color=accent)
        # ID number on chest + nameplate overhead
        Text(text=f"A{agent_id:02d}", parent=c, position=(0, 1.62, 0.37),
             scale=0.28, color=color.black, origin=(0, 0))
        self.name_label = Text(text=f"AGENT {agent_id:02d}", parent=c,
                               position=(0, 3.3, 0), scale=0.9,
                               color=accent, origin=(0, 0), billboard=True)
        self.status_label = Text(text="", parent=c, position=(0, 3.0, 0),
                                 scale=0.7, color=color.white, origin=(0, 0),
                                 billboard=True)
        self._phase = agent_id * 1.7
        self._moving = False
        # ground ring so the agent reads from orbit/iso distance
        Entity(model=Cylinder(resolution=16, radius=0.5, start=-0.5, height=1),
               parent=self.root, position=(0, 0.06, 0), scale=(3.4, 0.12, 3.4),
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
        if not self._moving:
            for part in (self.leg_l, self.leg_r, self.arm_l, self.arm_r):
                part.rotation_x = lerp3(part.rotation_x, 0)
            return
        import ursina
        self._phase += dt * 9
        s = math.sin(self._phase) * 28
        self.leg_l.rotation_x = s
        self.leg_r.rotation_x = -s
        self.arm_l.rotation_x = -s * 0.7
        self.arm_r.rotation_x = s * 0.7

    def set_status(self, energy, health):
        self.status_label.text = f"E{int(energy)} H{int(health)}"


def lerp3(cur, target, speed=12.0):
    return cur + (target - cur) * min(1.0, speed * 0.016)
