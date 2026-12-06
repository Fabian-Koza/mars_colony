"""2D minimap HUD (Fabian 2026-12-06): a small top-down panel showing the
base layout and one colored dot per agent, so a chase-cam viewer always
knows where every crew member is while watching one of them.

Renderer-only: reads agent world positions + village huts every tick,
never touches the sim. Lives in camera.ui so it overlays everything.
"""
from .c3 import C
from ursina import camera, Entity, Text, color

MAP_W = 0.30          # half-width of the panel in ui space (-1..1)
PANEL = C(0.05, 0.05, 0.07, 0.72)
DOT = 0.028           # agent dot size (ui units)
CELL_COL = {          # structure floor colors on the map (match 3D zones)
    "base": C(0.85, 0.85, 0.88, 0.9),
    "panel": C(0.30, 0.45, 0.85, 0.9),
    "extractor": C(0.55, 0.35, 0.20, 0.9),
    "greenhouse": C(0.25, 0.70, 0.30, 0.9),
    "storage": C(0.85, 0.60, 0.15, 0.9),
    "medbay": C(0.90, 0.30, 0.30, 0.9),
}
UNKNOWN = C(0.5, 0.5, 0.5, 0.9)


class Minimap:
    def __init__(self, app):
        self.app = app
        ui = camera.ui
        self.panel = Entity(parent=ui, model="square",
                            position=(0.64, -0.52), scale=(MAP_W * 2.1, MAP_W * 2.24),
                            color=PANEL, z=0.3, transparent=True)
                                                   # ursina 8.3 smoke captures
                                                   # dropped this panel at
                                                   # z=0.2 (pixel-scan proved
                                                   # terrain at panel centre);
                                                   # matched the caption's z
                                                   # and alpha explicitly
        self.cap = Text(text="BASE MAP", parent=ui, position=(self.panel.x, self.panel.y + MAP_W * 1.06),
             scale=0.9, color=C(1, 1, 1, 0.75), origin=(0, 0), z=0.3)
        self._cells = {}      # (x,y) type -> Entity
        self._dots = []       # per-agent: dot entity + label
        for i, ag in enumerate(app.agents):
            d = Entity(parent=ui, model="square", scale=DOT, color=ag_suit(ag),
                       z=0.5, enabled=False)
            self._dots.append(d)
        self._last_keys = None

    # world metres -> ui position inside the panel
    def _to_ui(self, wx, wz):
        gw, gh = getattr(self.app, "grid_w", 32), getattr(self.app, "grid_h", 32)
        u = (wx / (gw * 4.0) - 0.5) * 2.0 * MAP_W      # CELL = 4 m
        v = (0.5 - wz / (gh * 4.0)) * 2.0 * MAP_W * 1.06
        return self.panel.x + u, self.panel.y + v

    def update(self):
        v = self.app.village
        keys = tuple(sorted(v.huts.keys()))
        if keys != self._last_keys:                    # rebuild on change
            # ursina 8.3.0 has no Entity.destroy() (crashed the first smoke
            # run) — cells are stable small quads, so recycle+disable
            used = set()
            for (x, y), hut in v.huts.items():
                col = CELL_COL.get(hut.stype, UNKNOWN)
                ux, uy = self._to_ui((x + 0.5) * 4.0, (y + 0.5) * 4.0)
                key3 = (x, y, hut.stype)
                e = self._cells.get(key3)
                if e is None:
                    e = Entity(parent=camera.ui, model="square",
                               scale=MAP_W * 0.16, z=0.35)
                    self._cells[key3] = e
                e.color, e.enabled = col, True
                e.position = (ux, uy)
                used.add(key3)
            for k, e in self._cells.items():
                if k not in used:
                    e.enabled = False
            self._last_keys = keys
        for ag, dot in zip(self.app.agents, self._dots):
            p = ag.root.world_position
            if not ag.root.enabled:
                dot.enabled = False
                continue
            ux, uy = self._to_ui(p.x, p.z)
            dot.position = (ux, uy)
            dot.enabled = True
            dot.color = ag_suit(ag) if ag.alive else C(0.35, 0.35, 0.35, 0.8)


def ag_suit(ag):
    # Agent3D stores its accent as the body suit color; reach it via the
    # module table (ids are 1-based ints in AGENT_COLORS order)
    from .agents3d import AGENT_COLORS
    try:
        return AGENT_COLORS[(ag.id - 1) % len(AGENT_COLORS)]
    except Exception:
        return color.white
