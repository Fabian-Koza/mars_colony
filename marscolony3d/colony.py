"""Colony architecture (spec sections 3-4): octagonal command centre,
eight facilities in the agreed compass layout, pressurised corridors,
cutaway roofs, per-building interior kits and ID plates.

Style kit: white/light-grey walls, dark-grey supports, orange industrial
markings, reinforced windows, airlock doors, interior light strips.
"""
import math
from .c3 import C, lerp
from ursina.models.procedural.cone import Cone
from ursina.models.procedural.cylinder import Cylinder
from ursina import Entity, Text, color, Vec3

W_WALL = C(0.88, 0.88, 0.90)     # white/grey metal
W_SUPP = C(0.25, 0.26, 0.28)     # dark-grey supports
W_MARK = C(0.95, 0.55, 0.10)     # orange markings
W_GLASS = C(0.35, 0.55, 0.70)    # reinforced windows
W_DARK = C(0.16, 0.17, 0.19)
W_GLOW = C(0.75, 0.85, 1.0)      # interior light

FACILITIES = {                # name        -> compass offset metres (x, z)
    "command":    ("Command Center",       (0, 0)),
    "quarters":   ("Living Quarters",      (-30, -30)),   # NW
    "greenhouse": ("Greenhouse",           (30, -30)),    # NE
    "oxygen":     ("Oxygen Plant",         (36, 0)),      # E
    "power":      ("Power Station",        (0, 34)),      # S
    "water":      ("Water Processing",     (-36, 0)),     # W
    "workshop":   ("Workshop & Storage",   (-30, 30)),    # SW
    "medlab":     ("Lab & Medical",        (30, 30)),     # SE
    "garage":     ("Rover Garage",         (0, -42)),     # N, outer boundary
}


def octagon_prism(parent, radius, height, y=0.0, color_=W_WALL):
    """Low-poly octagonal drum (command centre shell)."""
    pts = []
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        pts.append((math.cos(a) * radius, math.sin(a) * radius))
    ents = []
    for k in range(8):
        x1, z1 = pts[k]
        x2, z2 = pts[(k + 1) % 8]
        mx, mz = (x1 + x2) / 2, (z1 + z2) / 2
        length = math.hypot(x2 - x1, z2 - z1)
        e = Entity(model="cube", parent=parent,
                   position=(mx, y + height / 2, mz),
                   scale=(length, height, 0.35),
                   rotation_y=-math.degrees(math.atan2(x2 - x1, z2 - z1)),
                   color=color_)
        ents.append(e)
    return ents


class Building:
    def __init__(self, key, name, pos, size=(16, 10, 5), idn=None,
                 glass=0.0, parent=None, drum=True):
        self.key, self.name = key, name
        self.pos = Vec3(pos[0], 0, pos[1])
        w, d, h = size
        self.root = Entity(parent=parent, position=(pos[0], 0, pos[1]))
        self.roof_group = Entity(parent=self.root)
        # floor slab + orange rim stripe
        Entity(model="cube", parent=self.root, scale=(w + 1.2, 0.3, d + 1.2),
               position=(0, 0.05, 0), color=W_SUPP)
        Entity(model="cube", parent=self.root, scale=(w + 0.4, 0.12, d + 0.4),
               position=(0, 0.22, 0), color=W_MARK)
        # walls (solid drum; doors are surface details — §6 interaction later)
        self.wall_color = lerp(W_WALL, W_GLASS, glass)
        if drum:
            self.wall_ents = []
            for sx, sz, sw, sd, in ((0, -d / 2, w, 0.4), (0, d / 2, w, 0.4),
                                     (-w / 2, 0, 0.4, d), (w / 2, 0, 0.4, d)):
                e = Entity(model="cube", parent=self.root, position=(sx, h / 2, sz),
                           scale=(sw, h, sd), color=self.wall_color)
                self.wall_ents.append(e)
        else:
            self.wall_ents = []
        # corner supports + roof ring
        for sx in (-1, 1):
            for sz in (-1, 1):
                Entity(model="cube", parent=self.root,
                       position=(sx * w / 2, h / 2, sz * d / 2),
                       scale=(0.7, h + 0.4, 0.7), color=W_SUPP)
        # roof group (toggleable cutaway)
        Entity(model="cube", parent=self.roof_group, position=(0, h + 0.2, 0),
               scale=(w + 0.8, 0.4, d + 0.8),
               color=C(0.75, 0.76, 0.78))
        Entity(model="cube", parent=self.roof_group, position=(0, h + 0.5, 0),
               scale=(w * 0.5, 0.5, d * 0.5), color=W_SUPP)
        # airlock door on the side facing the centre + orange frame
        dvec = Vec3(-pos[0], 0, -pos[1])
        if key == "command":
            dvec = Vec3(0, 0, 1)
        dvec = Vec3(dvec.x, 0, dvec.z).normalized()
        door_at = Vec3(dvec.x * (w / 2 if abs(dvec.x) > abs(dvec.z) else 0.1 * dvec.x),
                       0, dvec.z * (d / 2 if abs(dvec.z) >= abs(dvec.x) else 0.1 * dvec.z))
        if key != "command":
            door_at = Vec3(dvec.x * max(w, d) / 2, 0, dvec.z * max(w, d) / 2)
        door = Entity(model="cube", parent=self.root,
                      position=(door_at.x, 1.3, door_at.z),
                      scale=(2.6 if abs(dvec.x) > abs(dvec.z) else 0.6,
                              2.6,
                              2.6 if abs(dvec.z) >= abs(dvec.x) else 0.6),
                      color=W_DARK)
        Entity(model="cube", parent=self.root,
               position=(door_at.x, 1.3, door_at.z),
               scale=(door.scale.x * 1.18, door.scale.y * 1.12, door.scale.z * 1.18),
               position_backup=None, color=W_MARK)
        door.backed = True
        Entity(model="cube", parent=self.root,
               position=(door_at.x * 1.001, 2.75, door_at.z * 1.001),
               scale=(door.scale.x * 1.3, 0.25, door.scale.z * 1.3),
               color=W_MARK)
        # window strips
        nwin = max(2, int(w / 4))
        for k in range(nwin):
            fx = -w / 2 + (k + 0.5) * w / nwin
            Entity(model="cube", parent=self.root, position=(fx, h * 0.62, -d / 2 - 0.05),
                   scale=(w / nwin * 0.55, h * 0.3, 0.5), color=W_GLASS,
                   shininess=60)
        # interior light strips (emissive look; no dynamic lights)
        for k in range(3):
            Entity(model="cube", parent=self.root,
                   position=(0, h - 0.5, -d / 2 + (k + 1) * d / 4),
                   scale=(w * 0.7, 0.12, 0.4), color=W_GLOW)
        # exterior vents + ID plate
        Entity(model="cube", parent=self.root, position=(w / 2 + 0.5, h - 0.6, -d / 4),
               scale=(1.0, 1.0, 1.6), color=W_SUPP)
        self.idn = idn if idn is not None else list(FACILITIES).index(key)
        Text(text=f"B-{self.idn:02d}", parent=self.root,
             position=(0, h + 1.3, 0), scale=1.1, color=W_MARK,
             origin=(0, 0), billboard=True)

    def set_roof(self, visible):
        self.roof_group.enabled = visible
        for w in self.wall_ents:          # cutaway mode: ghosts when open
            w.transparent = not visible
            w.alpha = 1.0 if visible else 0.35


def corridor(parent, a, b):
    """Pressurised tube between two building positions."""
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    length = math.hypot(dx, dz)
    mid = ((ax + bx) / 2, (az + bz) / 2)
    rot = math.degrees(math.atan2(dx, dz))
    tube = Entity(parent=parent, position=(mid[0], 1.6, mid[1]),
                  rotation_y=rot)
    Entity(model="cube", parent=tube, scale=(3.0, 2.8, length - 6),
           color=C(0.80, 0.80, 0.83))
    Entity(model="cube", parent=tube, scale=(3.4, 0.25, length - 6),
           position=(0, -1.45, 0), color=W_SUPP)
    Entity(model="cube", parent=tube, scale=(0.35, 0.35, length - 6),
           position=(0, 1.45, 0), color=W_MARK)
    ribs = int((length - 6) / 4)
    for k in range(ribs + 1):
        Entity(model="cube", parent=tube, position=(0, 0, -length / 2 + 3 + k * 4),
               scale=(3.25, 3.0, 0.35), color=W_SUPP)
    return tube


def interior_kit(b: Building):
    """Small per-function primitive kit (spec §4)."""
    w, d = 16, 10
    ents = []
    k = b.key
    P = b.root

    def box(*a, **kw):
        return Entity(model="cube", parent=P, **kw)

    if k == "quarters":
        for i in range(4):
            box(position=(-6 + i * 4, 0.8, -3), scale=(2.2, 0.8, 4),
                color=C(0.85, 0.85, 0.88))
            box(position=(-6 + i * 4, 1.6, -4.4), scale=(2.2, 1.6, 0.6),
                color=W_SUPP)
        box(position=(0, 1.0, 3), scale=(10, 0.5, 3), color=W_MARK)   # dining
    elif k == "greenhouse":
        for r in range(4):
            box(position=(0, 0.7, -3.5 + r * 2.4), scale=(13, 0.5, 1.1),
                color=C(0.15, 0.45, 0.20))
            box(position=(0, 1.4, -3.5 + r * 2.4), scale=(12, 0.9, 0.8),
                color=C(0.25, 0.75, 0.30))
    elif k == "oxygen":
        for i in range(3):
            Entity(model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1), parent=P,
                   position=(-6 + i * 6, 2.2, -2), scale=(2.4, 4.4, 2.4),
                   color=C(0.80, 0.85, 0.90), shininess=70)
        box(position=(0, 0.6, 3.4), scale=(12, 1.2, 1.4), color=W_SUPP)
    elif k == "power":
        for r in range(3):
            for c in range(4):
                Entity(model="cube", parent=b.root,
                       position=(-7.5 + c * 5, 1.6 + r * 0.15, 8 + r * 4),
                       scale=(4.2, 0.25, 2.4), rotation_x=-28,
                       color=C(0.07, 0.09, 0.16), shininess=90)
        box(position=(9, 1.25, 6), scale=(2.5, 2.5, 5), color=W_SUPP)     # batteries
    elif k == "water":
        for i in range(3):
            Entity(model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1), parent=P, position=(-6 + i * 6, 2.0, 0),
                   scale=(3.0, 4.0, 3.0), color=C(0.70, 0.78, 0.85))
        box(position=(0, 0.5, 3.6), scale=(11, 1.0, 1.2),
            color=C(0.20, 0.45, 0.70))
    elif k == "workshop":
        for r in range(3):
            box(position=(-6 + r * 6, 1.4, -2.5), scale=(3.4, 2.8, 1.6),
                color=W_SUPP)
            box(position=(-6 + r * 6, 0.9, 2.5), scale=(3.4, 1.8, 2.2),
                color=W_MARK)
    elif k == "medlab":
        for i in range(3):
            box(position=(-6 + i * 6, 0.75, -3), scale=(2.4, 1.1, 4.4),
                color=C(0.90, 0.92, 0.95))
        box(position=(4, 1.2, 3), scale=(6, 2.4, 1.6), color=W_SUPP)
        Entity(model="sphere", parent=P, position=(-4, 1.0, 3), scale=1.2,
               color=C(0.95, 0.2, 0.2))
    elif k == "garage":
        for i in range(2):
            box(position=(-4 + i * 8, 1.0, 0), scale=(5.5, 1.6, 3.0),
                color=C(0.85, 0.55, 0.10))
            for sx in (-1.8, 1.8):
                Entity(model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1), parent=P,
                       position=(-4 + i * 8 + sx, 0.55, 1.4), rotation_x=90,
                       scale=(1.1, 0.5, 1.1), color=W_DARK)
    return ents


def command_kit(b: Building):
    P = b.root
    Entity(model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1), parent=P, position=(0, 1.0, 0), scale=(6, 0.4, 6),
           color=W_SUPP)                                   # holo table base
    Entity(model=Cone(resolution=6, radius=0.5, height=1), parent=P, position=(0, 3.4, 0), scale=(4.5, 4.5, 4.5),
           color=C(0.30, 0.65, 1.0), transparent=True, alpha=0.30)
    Entity(model="sphere", parent=P, position=(0, 3.2, 0), scale=1.6,
           color=C(0.45, 0.80, 1.0))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        box = Entity(model="cube", parent=P,
                     position=(math.cos(a) * 6.5, 0.9, math.sin(a) * 6.5),
                     rotation_y=-math.degrees(a), scale=(2.4, 1.8, 1.2),
                     color=W_SUPP)
        Entity(model="cube", parent=box, position=(0, 0.8, -0.35),
               scale=(1.8, 1.1, 0.12), color=C(0.20, 0.55, 0.85))
    Text(text="HOLO-MAP", parent=P, position=(0, 6.4, 0), scale=1.0,
         color=W_GLOW, origin=(0, 0), billboard=True)


def build_colony(parent, center_world, roofs=True):
    """Full colony at world position center_world=(cx, cz)."""
    buildings, group = {}, Entity(parent=parent, position=(center_world[0], 0, center_world[1]))
    geom = {
        "command": ((26, 26), "octagon"),
        "quarters": ((16, 10), "box"), "greenhouse": ((18, 12), "glass"),
        "oxygen": ((16, 10), "box"), "power": ((18, 6), "box"),
        "water": ((16, 10), "box"), "workshop": ((16, 10), "box"),
        "medlab": ((16, 10), "box"), "garage": ((18, 12), "box"),
    }
    for i, (key, (name, off)) in enumerate(FACILITIES.items()):
        size, style = geom[key]
        b = Building(key, name, off, size=(size[0], size[1],
                                           6 if style != "glass" else 5),
                     glass=0.55 if style == "glass" else 0.0, idn=i,
                     parent=group, drum=(key != "command"))
        if key == "command":
            b.wall_ents = octagon_prism(b.root, 13, 6)
            Entity(model="cube", parent=b.roof_group, scale=(26, 0.5, 26),
                   position=(0, 6.3, 0), color=C(0.75, 0.76, 0.78))
            command_kit(b)
        else:
            interior_kit(b)
        b.set_roof(roofs)
        buildings[key] = b
    for key, (name, off) in FACILITIES.items():
        if key in ("command", "power", "garage"):
            pass
        if key == "power":      # panel field extends south; corridor anyway
            pass
    for key, (name, off) in FACILITIES.items():
        if key == "command":
            continue
        corridor(group, (0, 0), off)
    return buildings, group
