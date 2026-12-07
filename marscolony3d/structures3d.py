"""Phase 3: walkable structure rooms (Lockdown Protocol / Among Us style).

Every engine structure tile becomes a small pressurised room the beans
actually stand inside (the agent's tile IS the room floor). Rooms join
into a compound because structures cluster on adjacent cells.

Room purposes (Fabian-approved set, 2026-12-05):
  base        -> HUB / COMMAND   (grey-white, task board, holo table)
  greenhouse  -> GREENHOUSE      (green beds; plants wilt as integrity drops)
  extractor   -> ENGINEERING-pump(blue, tanks; beacon reflects integrity)
  panel       -> ENGINEERING-gen (blue, generator + batteries)
  anything else -> STORAGE        (amber crates; colony stockpile readout)
No camera room, no kitchen (consume anywhere), no traitor — per Fabian.
"""
import math
from .c3 import C, lerp
from .terrain import CELL
from ursina import Entity, Text, color
from ursina.models.procedural.cylinder import Cylinder

W_WALL = C(0.88, 0.88, 0.90)
W_SUPP = C(0.25, 0.26, 0.28)
W_MARK = C(0.95, 0.55, 0.10)
W_GLASS = C(0.35, 0.55, 0.70)
W_DARK = C(0.16, 0.17, 0.19)
W_GLOW = C(0.75, 0.85, 1.0)
Z_HUB = C(0.92, 0.93, 0.96)
Z_ENG = C(0.20, 0.45, 0.75)
Z_STO = C(0.95, 0.55, 0.10)
Z_GRN = C(0.25, 0.75, 0.30)
Z_MED = C(0.85, 0.25, 0.28)
WILT = C(0.55, 0.45, 0.15)

ROOM_INFO = {
    "base": ("HUB", Z_HUB),
    "greenhouse": ("GREENHOUSE", Z_GRN),
    "extractor": ("ENGINEERING", Z_ENG),
    "panel": ("ENERGY BAY", Z_ENG),
    "medbay": ("MEDBAY", Z_MED),
    "_": ("STORAGE", Z_STO),
}
W, D, H, T = CELL, CELL, 4.0, 0.35   # footprint = exactly one cell: huts abut


class Hut:
    def __init__(self, stype, wx, wz, wy, center_world, parent=None):
        name, zone = ROOM_INFO.get(stype, ROOM_INFO["_"])
        self.stype, self.name = stype, name
        self.root = Entity(parent=parent, position=(wx, wy, wz))
        self.footprint = (wx, wz, W / 2 + 0.3, D / 2 + 0.3)

        # floor: dark slab + colored zone pad
        Entity(model="cube", parent=self.root, scale=(W, 0.3, D),
               position=(0, -0.15, 0), color=W_SUPP)
        Entity(model="cube", parent=self.root, scale=(W - 0.6, 0.06, D - 0.6),
               position=(0, 0.02, 0), color=lerp(C(0.55, 0.56, 0.60), zone, 0.25))

        # door faces the colony centre
        dx, dz = center_world[0] - wx, center_world[1] - wz
        self.door_axis = "x" if abs(dx) > abs(dz) else "z"
        self.door_sign = (1 if (dx if self.door_axis == "x" else dz) > 0 else -1)
        self._walls(zone)

        # roof group (cutaway when a camera is inside)
        self.roof_group = Entity(parent=self.root)
        Entity(model="cube", parent=self.roof_group, scale=(W + 0.4, 0.35, D + 0.4),
               position=(0, H + 0.17, 0), color=C(0.75, 0.76, 0.78))
        Entity(model="cube", parent=self.roof_group, scale=(0.3, 0.5, 0.3),
               position=(W / 4, H + 0.5, D / 4), color=W_SUPP)
        Entity(model="cube", parent=self.roof_group, scale=(0.3, 0.5, 0.3),
               position=(-W / 4, H + 0.5, -D / 4), color=W_SUPP)

        # interior light strip + nameplate
        Entity(model="cube", parent=self.root, scale=(W - 1.2, 0.1, 0.3),
               position=(0, H - 0.35, 0), color=W_GLOW)
        Text(text=name, parent=self.root, position=(0, H + 1.0, 0),
             scale=0.9, color=zone, origin=(0, 0), billboard=True)

        self.plants, self.beacon, self.readout = [], None, None
        self._kit(stype, zone)
        self.set_roof(True)

    # ------------------------------------------------------------------
    def _walls(self, zone):
        """Four walls with a door gap on one side + colored trim band."""
        sgn = self.door_sign
        seg = (W - 1.8) / 2          # wall piece length beside the door
        self.walls = {}              # (axis, sign) -> [entities] for dollhouse
        for axis in ("x", "z"):
            for s in (-1, 1):
                ents = self.walls.setdefault((axis, s), [])
                door_here = (axis == self.door_axis and s == sgn)
                if not door_here:
                    # sit walls INSIDE the cell so abutting huts share a wall
                    px = s * (W / 2 - T / 2) if axis == "x" else 0
                    pz = 0 if axis == "x" else s * (D / 2 - T / 2)
                    sw, sd = (T, D) if axis == "x" else (W, T)
                    # reinforced window in one wall
                    ents.append(Entity(model="cube", parent=self.root,
                                       position=(px, H / 2, pz),
                                       scale=(sw, H, sd),
                                       color=lerp(W_WALL, W_GLASS, 0.18)))
                    # trim band
                    ents.append(Entity(model="cube", parent=self.root,
                                       position=(px * 1.02, H - 0.7, pz * 1.02),
                                       scale=(sw * 1.01, 0.35, sd * 1.01),
                                       color=zone))
                else:
                    off = sgn * ((W - T) / 2 if axis == "x" else (D - T) / 2)
                    for t in (-1, 1):
                        if axis == "x":
                            ents.append(Entity(
                                model="cube", parent=self.root,
                                position=(off, H / 2, t * (1.8 / 2 + seg / 2)),
                                scale=(T, H, seg), color=W_WALL))
                        else:
                            ents.append(Entity(
                                model="cube", parent=self.root,
                                position=(t * (1.8 / 2 + seg / 2), H / 2, off),
                                scale=(seg, H, T), color=W_WALL))
                    lintel_pos = ((off, H - 0.5, 0) if axis == "x"
                                  else (0, H - 0.5, off))
                    lintel_scl = ((T, 1.0, 2.2) if axis == "x"
                                  else (2.2, 1.0, T))
                    # lintel stays visible (doorway frame reads from any angle)
                    Entity(model="cube", parent=self.root,
                           position=lintel_pos, scale=lintel_scl, color=W_MARK)

    # ------------------------------------------------------------------
    def _kit(self, stype, zone):
        P = self.root
        box = lambda **kw: Entity(model="cube", parent=P, **kw)
        if stype == "greenhouse":
            for r in range(3):
                z = -1.2 + r * 1.2
                box(position=(0, 0.35, z), scale=(W - 1.4, 0.5, 0.6),
                    color=C(0.35, 0.28, 0.20))
                for c in range(4):
                    p = box(position=(-1.2 + c * 0.8, 0.85, z),
                            scale=(0.4, 0.5, 0.4), color=Z_GRN)
                    self.plants.append(p)
            box(position=(0, 2.4, -D / 2 + 0.55), scale=(W - 1.6, 0.12, 0.25),
                color=C(0.95, 0.95, 0.65))                      # grow light
        elif stype == "extractor":
            Entity(model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1),
                   parent=P, position=(-1.1, 1.3, -1.1), scale=(1.5, 2.6, 1.5),
                   color=C(0.70, 0.78, 0.85))
            box(position=(0.9, 0.5, -1.0), scale=(1.6, 1.0, 1.2), color=W_SUPP)
            box(position=(0.6, 0.35, 1.1), scale=(2.6, 0.25, 0.3),
                color=C(0.20, 0.45, 0.70))                      # pipe
        elif stype == "panel":
            box(position=(-0.8, 0.9, -0.9), scale=(2.0, 1.8, 1.4), color=W_SUPP)
            for c in range(3):
                box(position=(-1.2 + c * 1.2, 0.5, 1.1), scale=(0.8, 1.0, 0.7),
                    color=C(0.10, 0.30, 0.20))                  # batteries
            box(position=(-0.8, 2.0, -0.9), scale=(1.4, 0.15, 0.9),
                color=W_MARK)                                   # warning cap
        elif stype == "medbay":
            # ADR-0014 medic hut. Readability rules learned from QA: props
            # need contrast against the white floor (dark frame, red
            # blanket) and the cross goes on a ROOFTOP mast — wall-mounted
            # signs vanish with the wall in the dollhouse cutaway, and at
            # film distance only a skyline-scale cross reads as a cross.
            cross = C(0.90, 0.20, 0.22)
            box(position=(0, 0.45, -0.4), scale=(W - 1.7, 0.3, D - 2.1),
                color=W_SUPP)                                   # cot frame
            box(position=(0, 0.75, -0.4), scale=(W - 1.9, 0.28, D - 2.3),
                color=C(0.95, 0.95, 0.97))                      # mattress
            box(position=(0, 0.92, 0.35), scale=(W - 2.2, 0.16, 0.75),
                color=cross)                                    # blanket
            box(position=(-1.15, 3.0, 1.15), scale=(0.2, 3.6, 0.2),
                color=W_SUPP)                                   # mast
            box(position=(-1.15, 5.05, 1.15), scale=(1.7, 0.55, 0.45),
                color=cross)                                    # cross —
            box(position=(-1.15, 5.05, 1.15), scale=(0.55, 1.7, 0.45),
                color=cross)                                    # cross |
            Entity(model=Cylinder(resolution=8, radius=0.5, start=-0.5,
                                  height=1),
                   parent=P, position=(1.35, 1.6, 1.05), scale=(0.32, 3.2, 0.32),
                   color=W_SUPP)                                # IV pole
            box(position=(1.35, 3.05, 1.05), scale=(0.55, 0.8, 0.55),
                color=C(0.55, 0.90, 0.60))                      # IV bag
        elif stype == "base":
            Entity(model=Cylinder(resolution=10, radius=0.5, start=-0.5, height=1),
                   parent=P, position=(0, 0.45, 0), scale=(1.8, 0.9, 1.8),
                   color=W_SUPP)                                # holo table
            Entity(model="sphere", parent=P, position=(0, 1.3, 0), scale=0.55,
                   color=C(0.45, 0.80, 1.0))
            self.readout = Text(text="TASKS", parent=P, position=(0, 2.3, -D / 2 + 0.4),
                                scale=0.28, color=W_GLOW, origin=(0, 0))
        else:                                                   # storage
            for r in range(2):
                for c in range(2):
                    box(position=(-0.9 + c * 1.8, 0.45 + r * 0.9, -1.0),
                        scale=(1.4, 0.9, 1.4),
                        color=lerp(W_MARK, W_SUPP, 0.25 * (r + c) % 0.6))
            box(position=(0.6, 0.45, 1.1), scale=(1.3, 0.9, 1.3), color=W_MARK)
            self.readout = Text(text="STOCK", parent=P, position=(0, 2.5, -D / 2 + 0.4),
                                scale=0.28, color=W_MARK, origin=(0, 0))
        self.beacon = box(position=(W / 2 - 0.5, H - 0.55, -D / 2 + 0.5),
                          scale=0.35, color=Z_ENG)

    # ------------------------------------------------------------------
    def set_roof(self, visible):
        self.roof_group.enabled = visible

    def set_view(self, cam, ghost_cross=False):
        """Dollhouse cutaway: BOTH walls on the camera's dominant axis
        retract (Fabian fix 2026-12-06: hiding only the camera-side wall
        left the far-side wall of every hut BETWEEN cam and agent blocking
        the chase sight line).
        ghost_cross=True (iso video dollhouse, Fabian 'we dont need them
        closed' 2026-12-06b): the near-side walls of the OTHER axis go
        semi-transparent instead of staying solid — the cross walls were
        what ate the bean figures at iso-50m. Far-side walls stay solid
        so the rooms still read as enclosed boxes from the camera."""
        dx, dz = cam[0] - self.footprint[0], cam[1] - self.footprint[1]
        axis = "x" if abs(dx) > abs(dz) else "z"
        for (a, s), ents in self.walls.items():
            hide = (a == axis)
            ghost = (ghost_cross and not hide
                     and s == (1 if (dx if a == "x" else dz) > 0 else -1))
            for e in ents:
                e.enabled = not hide
                if hide:
                    continue
                e.transparent = ghost
                e.alpha = 0.22 if ghost else 1.0

    def contains(self, wx, wz):
        x, z, hw, hd = self.footprint
        return abs(wx - x) <= hw and abs(wz - z) <= hd

    def set_integrity(self, v):
        """v 0..100 — maintenance drives what the room LOOKS like."""
        if self.stype == "greenhouse" and self.plants:
            t = max(0.0, min(1.0, v / 100.0))
            col = lerp(WILT, Z_GRN, t)
            for p in self.plants:
                p.color = col
                p.scale_y = 0.35 + 0.75 * t
                p.y = 0.6 + 0.3 * t
        if self.beacon:
            self.beacon.color = (Z_ENG if v >= 66 else
                                 W_MARK if v >= 33 else C(0.95, 0.15, 0.12))
        if self.readout:
            self.readout.text = ("GR %d%%" if self.stype == "greenhouse"
                                 else "STOCK")
            if self.stype == "greenhouse":
                self.readout.color = lerp(WILT, Z_GRN, v / 100.0)

    def set_stock(self, text):
        if self.readout and self.stype not in ("greenhouse",):
            self.readout.text = text


class Village:
    """Manages one Hut per engine structure + one decorative storage annex."""

    def __init__(self, parent, center_world, terrain):
        self.group = Entity(parent=parent, position=(0, 0, 0))
        self.center = center_world
        self.terrain = terrain
        self.huts = {}                    # (x,y) grid -> Hut
        self.storage = None

    def _floor_y(self, wx, wz):
        cx, cz = self.center
        if abs(wx - cx) < 56 and abs(wz - cz) < 56:
            return 0.35                   # colony pad, same rule as agents
        return self.terrain.height(wx, wz)

    def sync(self, structures, sol, storage):
        for st in structures:
            key = (st["x"], st["y"])
            if key not in self.huts:
                wx = (st["x"] + 0.5) * CELL
                wz = (st["y"] + 0.5) * CELL
                hut = Hut(st["type"], wx, wz, self._floor_y(wx, wz),
                          self.center, parent=self.group)
                self.huts[key] = hut
            hut = self.huts[key]
            integ = st.get("integrity")
            if integ is not None:
                hut.set_integrity(integ)
        totals = (f"SOL {sol}\npw {storage['power']:.0f} wa {storage['water']:.0f}\n"
                  f"o2 {storage['o2']:.0f} fd {storage['food']:.0f}")
        for h in self.huts.values():
            if h.stype == "base":
                h.set_stock(totals)
        if self.storage is None:
            # decorative annex: sits 1.5 cells east of the base centre. The
            # "never collides" claim was WRONG (2026-12-06 blueprint QA): the
            # crew can build onto the two cells its footprint spans — hide it
            # then, instead of drawing rooms through each other.
            base = next((k for k, h in self.huts.items() if h.stype == "base"), None)
            if base and (base[0] + 1, base[1]) not in self.huts \
                    and (base[0] + 2, base[1]) not in self.huts:
                bx, bz = (base[0] + 0.5) * CELL, (base[1] + 0.5) * CELL
                self.storage = Hut("storage", bx + CELL * 1.5, bz,
                                   self._floor_y(bx + CELL * 1.5, bz),
                                   self.center, parent=self.group)

    def set_stock(self, text):
        if self.storage:
            self.storage.set_stock(text)

    def cutaway(self, focus, cam=None):
        """focus=(wx,wz) or None: hide roofs where a camera should look in.
        cam=(wx,wz): dollhouse-retract the camera-side walls everywhere.
        video_dollhouse=True (chase/director videos): roofs OFF colony-wide
        so a chase cam never stares into an intermediate hut's roof slab."""
        huts = list(self.huts.values()) + ([self.storage] if self.storage else [])
        for hut in huts:
            hut.set_roof(False if getattr(self, "video_dollhouse", False)
                         else not (focus and hut.contains(focus[0], focus[1])))
            if cam:
                hut.set_view(cam, ghost_cross=getattr(
                    self, "video_dollhouse", False))

    def set_all_roofs(self, visible):
        for hut in list(self.huts.values()) + ([self.storage] if self.storage else []):
            hut.set_roof(visible)
