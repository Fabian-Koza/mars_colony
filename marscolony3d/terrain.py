"""Martian landscape: heightfield terrain, craters, rocks, distant
mountains. Heights are deterministic functions of the engine grid, so the
same trace always rebuilds the same world.
"""
import math
import random
from .c3 import C, lerp
from ursina.models.procedural.cone import Cone
from ursina.models.procedural.cylinder import Cylinder
from ursina import Entity, Mesh, Vec3, color

CELL = 4.0            # metres per engine grid cell
MARGIN = 24           # explorable cells outside the engine grid
NOISE_SEED = 1337

# ---------------------------------------------------------------- noise
def vnoise(ix, iy, seed=NOISE_SEED):
    """Deterministic 2D value noise -> [0,1]."""
    x = (ix * 374761393 + iy * 668265263 + seed * 972711) & 0xFFFFFFFF
    x = ((x >> 13) ^ x) * 1274126177 & 0xFFFFFFFF
    x = (x ^ (x >> 16)) & 0xFFFFFFFF
    return x / 0xFFFFFFFF


def smooth_noise(x, y, scale, seed=NOISE_SEED):
    ix, iy = int(math.floor(x / scale)), int(math.floor(y / scale))
    fx, fy = x / scale - ix, y / scale - iy
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    n00, n10 = vnoise(ix, iy, seed), vnoise(ix + 1, iy, seed)
    n01, n11 = vnoise(ix, iy + 1, seed), vnoise(ix + 1, iy + 1, seed)
    return (n00 * (1 - sx) + n10 * sx) * (1 - sy) + (n01 * (1 - sx) + n11 * sx) * sy


def fbm(x, y, seed=NOISE_SEED):
    return (smooth_noise(x, y, 30, seed) * 0.6
            + smooth_noise(x, y, 11, seed + 7) * 0.3
            + smooth_noise(x, y, 4, seed + 13) * 0.1)


# ---------------------------------------------------------------- world
class MarsTerrain:
    """Builds the heightfield once from the engine grid; exposes height(x,z)
    in world metres (engine cell (gx,gy) -> world (gx*CELL, gy*CELL))."""

    def __init__(self, grid, deposits=None):
        self.w = grid["w"]
        self.h = grid["h"]
        self.gx0, self.gy0 = -MARGIN, -MARGIN
        self.gx1, self.gy1 = self.w + MARGIN, self.h + MARGIN
        self.min_x = self.gx0 * CELL
        self.min_y = self.gy0 * CELL
        self.span_x = (self.gx1 - self.gx0) * CELL
        self.span_y = (self.gy1 - self.gy0) * CELL
        self.craters = [(x, y) for y, row in enumerate(grid["terrain"])
                        for x, ch in enumerate(row) if ch == "c"]
        self.ice = set((deposits or {}).keys())
        self.step = 1.0
        self.nx = int(self.span_x / self.step) + 1
        self.ny = int(self.span_y / self.step) + 1
        self._heights = [0.0] * (self.nx * self.ny)
        self._build()
        self.rock_entities = []
        self.mountain_entities = []

    # -- height model ---------------------------------------------------
    def _cell_height(self, wx, wy):
        gx, gy = wx / CELL, wy / CELL
        hgt = fbm(wx, wy) * 3.2 - 1.0                       # dunes & hills
        if 0 <= int(gx) < self.w and 0 <= int(gy) < self.h:   # flatten colony pad
            d = max(abs(gx - self.w / 2), abs(gy - self.h / 2))
            k = min(1.0, max(0.0, (d - 13.0) / 6.0))         # flat near centre
            hgt *= k
        for cx, cy in self.craters:                          # carve bowls
            dx, dy = wx - (cx + 0.5) * CELL, wy - (cy + 0.5) * CELL
            r = math.hypot(dx, dy)
            rad = CELL * 0.9
            if r < rad:
                t = r / rad
                hgt -= (1 - t * t) * 1.1
            elif r < rad * 1.35:                             # raised rim
                t = (r - rad) / (rad * 0.35)
                hgt += (1 - t) * 0.5
        return hgt

    # -- mesh -----------------------------------------------------------
    def _build(self):
        H = self._heights
        for j in range(self.ny):
            wy = self.min_y + j * self.step
            base = j * self.nx
            for i in range(self.nx):
                H[base + i] = self._cell_height(self.min_x + i * self.step, wy)
        verts, tris, cols, uvs = [], [], [], []
        for j in range(self.ny):
            for i in range(self.nx):
                wx, wy = self.min_x + i * self.step, self.min_y + j * self.step
                h = H[j * self.nx + i]
                verts.append((wx, h, wy))
                uvs.append((i / (self.nx - 1), j / (self.ny - 1)))
                c = self._color(wx, wy, h)
                cols.append((c[0], c[1], c[2], 1.0))
        for j in range(self.ny - 1):
            for i in range(self.nx - 1):
                a = j * self.nx + i
                tris += [a, a + 1, a + self.nx + 1, a, a + self.nx + 1, a + self.nx]
        mesh = Mesh(vertices=verts, triangles=tris, colors=cols, uvs=uvs,
                    mode="triangle")
        self.entity = Entity(model=mesh, double_sided=False,
                             texture="default_white")
        self.entity.color = color.white

    def _color(self, wx, wy, h):
        gx, gy = int(wx / CELL), int(wy / CELL)
        n = smooth_noise(wx, wy, 6, 99)
        r, g, b = 0.62 + n * 0.16, 0.30 + n * 0.08, 0.17 + n * 0.05   # rust
        if h < -1.2:                       # crater floor: darker, basalt
            r, g, b = r * 0.55, g * 0.55, b * 0.6
        elif h > 1.4:                      # hilltops: pale dust
            r, g, b = r * 1.15, g * 1.12, b * 1.1
        if 0 <= gx < self.w and 0 <= gy < self.h and f"{gx},{gy}" in self.ice:
            r, g, b = r * 0.75, g * 0.9, b * 1.4                       # icy sheen
        return Vec3(min(r, 1), min(g, 1), min(b, 1))

    def height(self, wx, wy):
        """Bilinear sample of the cached heightfield."""
        fx = (wx - self.min_x) / self.step
        fy = (wy - self.min_y) / self.step
        fx = min(max(fx, 0), self.nx - 1.001)
        fy = min(max(fy, 0), self.ny - 1.001)
        i, j = int(fx), int(fy)
        tx, ty = fx - i, fy - j
        H = self._heights
        h00 = H[j * self.nx + i]; h10 = H[j * self.nx + i + 1]
        h01 = H[(j + 1) * self.nx + i]; h11 = H[(j + 1) * self.nx + i + 1]
        return (h00 * (1 - tx) + h10 * tx) * (1 - ty) + (h01 * (1 - tx) + h11 * tx) * ty


def scatter_rocks(terrain, n=140, seed=7):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        gx = rng.uniform(terrain.gx0 + 2, terrain.gx1 - 2)
        gy = rng.uniform(terrain.gy0 + 2, terrain.gy1 - 2)
        d = max(abs(gx - terrain.w / 2), abs(gy - terrain.h / 2))
        if d < 16:                      # keep the colony pad clear
            continue
        x, z = gx * CELL, gy * CELL
        s = rng.uniform(0.35, 1.6)
        rock = Entity(model="cube", scale=(s * 1.4, s, s * 1.3),
                      rotation=(rng.uniform(0, 90), rng.uniform(0, 360),
                                rng.uniform(-25, 25)),
                      position=(x, terrain.height(x, z) + s * 0.3, z),
                      color=C(0.42, 0.26, 0.18),
                      double_sided=True)
        rock.collider = "box"
        out.append(rock)
    return out


def build_mountains(terrain):
    rng = random.Random(21)
    out = []
    palette = [C(0.45, 0.25, 0.16), C(0.5, 0.3, 0.2),
               C(0.38, 0.22, 0.15)]
    for k in range(26):
        ang = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(280, 520)
        x, z = math.cos(ang) * dist, math.sin(ang) * dist
        sc = rng.uniform(50, 140)
        m = Entity(model=Cone(resolution=6, radius=0.5, height=1), scale=(sc * rng.uniform(1.2, 2.2), sc, sc),
                   position=(x, rng.uniform(-4, 2), z),
                   rotation_y=rng.uniform(0, 360),
                   color=rng.choice(palette), double_sided=True)
        out.append(m)
    return out
