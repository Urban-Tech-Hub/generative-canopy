"""Conceptual renderings for the landing page (site/assets/*.svg).

Everything drawn here is illustrative: a made-up piece of city, seeded so the output
is reproducible. No project data is read, except the three pilot district outlines
(and public borough boundaries) for the locator map.

    uv run python scripts/build_renderings.py
"""

from __future__ import annotations

import itertools
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

import requests
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "assets"
CACHE = ROOT / "work" / "site"

# --- projection -------------------------------------------------------------------
THETA = math.radians(24)  # plan rotation
C, S_ = math.cos(THETA), math.sin(THETA)
CAM = math.radians(55)  # camera elevation above the horizon
A, B = math.sin(CAM), math.cos(CAM)
SCALE = 8  # svg units per metre

# --- sun: 4 pm on July 21 in New York is about 47 degrees up ------------------------
SUN_ELEV = math.radians(47.2)
K = 1 / math.tan(SUN_ELEV)  # shadow length per metre of height
_SR = (0.8, 0.6)  # shadow direction on screen: right and back
SHX = _SR[0] * C + _SR[1] * S_
SHY = -_SR[0] * S_ + _SR[1] * C
LIGHT = (-SHX * math.cos(SUN_ELEV), -SHY * math.cos(SUN_ELEV), math.sin(SUN_ELEV))

# --- the illustrative street grid----------------------------------------------------
BW, ST, DEPTH = 140, 20, 78
ROW_Y = {-2: -176, -1: -78, 0: 30, 1: 128, 2: 226, 3: 324}  # avenue is y 0..30
SIZES = {"s": (5.5, 7.0), "m": (8.5, 11.0), "l": (12.0, 15.5)}  # crown width, height

# Who would plant: the six groups of the tool's map and legend (config/app.json, whoGroups).
# The block's church and its shops and market share one group, institutions and businesses.
OWNERS = {
    "street": "#0072B2",  # streets and sidewalks
    "park": "#882255",  # parks
    "nycha": "#E69F00",  # public housing
    "school": "#CC79A7",  # schools and other public sites
    "home": "#009E73",  # homes and apartment buildings
    "inst": "#D55E00",  # institutions and businesses
}


def mix(hex_a: str, hex_b: str, t: float) -> str:
    a = [int(hex_a[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(hex_b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def depth(x: float, y: float) -> float:
    return x * S_ + y * C


@dataclass
class Scene:
    blocks: list = field(default_factory=list)  # (block box, sidewalk box)
    ground: list = field(default_factory=list)  # (geom, css class)
    lines: dict = field(default_factory=dict)  # css class -> [((x,y),(x,y)), ...]
    bldg: list = field(default_factory=list)  # (x0, y0, x1, y1, h, west_wall)
    trees: list = field(default_factory=list)
    lots: list = field(default_factory=list)  # (geom, owner)
    places: list = field(default_factory=list)  # (n, x, y, z)

    def line(self, cls, a, b):
        self.lines.setdefault(cls, []).append((a, b))

    def tree(self, rng, x, y, size, status, owner):
        d, h = SIZES[size]
        j = rng.uniform(0.86, 1.14)
        d, h = d * j, h * rng.uniform(0.9, 1.1) * (0.5 + j / 2)
        self.trees.append(
            {
                "x": x,
                "y": y,
                "d": d,
                "h": h,
                "status": status,
                "owner": owner,
                "pts": crown_points(rng, d, h),
            }
        )


def crown_points(rng, d, h):
    """A lidar-ish scatter of points over an ellipsoid crown, with a light tone each."""
    rxy, rz = d / 2, 0.36 * h
    zc = h - rz
    p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    pts = []
    for _ in range(int(1.45 * d * d)):
        u = rng.uniform(-0.7, 1)
        ph = rng.uniform(0, 2 * math.pi)
        s = math.sqrt(1 - u * u)
        nx, ny, nz = s * math.cos(ph), s * math.sin(ph), u
        r = 0.5 + 0.5 * rng.random() ** 0.45
        r *= 1 + 0.17 * math.sin(3 * ph + p1) * math.cos(2.5 * u + p2)
        lum = nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2] + rng.gauss(0, 0.22)
        tone = 0 if lum < -0.15 else (2 if lum > 0.45 else 1)
        pts.append((nx * rxy * r, ny * rxy * r, zc + nz * rz * r, tone))
    for k in range(3):  # trunk
        pts.append((0, 0, (zc - rz * 0.7) * (0.25 + 0.3 * k), 0))
    return pts


# --- block builders -----------------------------------------------------------------
def street_trees(sc, rng, x0, y0, x1, y1, s_s, s_n, pe, pn, pe_ave=0.07, skip=()):
    edges = [
        ("x", y0 - (s_s - 1.4), x0, x1, pe_ave if s_s > 4 else pe),
        ("x", y1 + (s_n - 1.4), x0, x1, pe_ave if s_n > 4 else pe),
        ("y", x0 - 2.6, y0, y1, pe),
        ("y", x1 + 2.6, y0, y1, pe),
    ]
    for axis, fixed, lo, hi, p in edges:
        t = lo + 8 + rng.uniform(0, 3)
        while t < hi - 8:
            x, y = (t, fixed) if axis == "x" else (fixed, t)
            r = rng.random()
            status = "e" if r < p else ("n" if r < p + (1 - p) * pn else None)
            clear = all(math.hypot(x - sx, y - sy) > 7 for sx, sy in skip)
            if status and clear:
                w = [0.2, 0.55, 0.25] if status == "e" else [0.15, 0.5, 0.35]
                sc.tree(rng, x, y, rng.choices("sml", w)[0], status, "street")
            t += rng.uniform(7.5, 10)


def rowhouses(sc, rng, x0, x1, yf, facing, pe=0.07, pn=0.4):
    n = round((x1 - x0) / 6.67)
    w = (x1 - x0) / n
    i, prev = 0, (0, 0)
    while i < n:
        run = min(rng.choice([1, 1, 2, 2, 3]), n - i)
        h = rng.choice([9, 9.5, 10.5, 11, 12.5])
        for j in range(i, i + run):
            lx0, lx1 = x0 + j * w, x0 + (j + 1) * w
            dep = 14 + rng.choice([0, 0, 0, 3])
            ww = not (prev[0] >= h and prev[1] >= dep)
            if facing == "S":
                sc.bldg.append((lx0, yf + 3, lx1, yf + 3 + dep, h, ww))
                lot = box(lx0, yf, lx1, yf + 39)
                yard = (yf + dep + 8, yf + 35)
                sc.line("lotl", (lx1, yf + 3 + dep), (lx1, yf + 39))
            else:
                sc.bldg.append((lx0, yf - 3 - dep, lx1, yf - 3, h, ww))
                lot = box(lx0, yf - 39, lx1, yf)
                yard = (yf - 35, yf - dep - 8)
                sc.line("lotl", (lx1, yf - 39), (lx1, yf - 3 - dep))
            sc.lots.append((lot, "home"))
            r = rng.random()
            status = "e" if r < pe else ("n" if r < pe + pn else None)
            if status:
                size = rng.choices("sml", [0.4, 0.5, 0.1])[0]
                tx = (lx0 + lx1) / 2 + rng.uniform(-1, 1)
                sc.tree(rng, tx, rng.uniform(*yard), size, status, "home")
            prev = (h, dep)
        i += run
    mid = yf + 39 if facing == "S" else yf - 39
    sc.line("lotl", (x0, mid), (x1, mid))


def commercial(sc, rng, x0, x1, yf, facing):
    n = round((x1 - x0) / 10)
    w = (x1 - x0) / n
    i, prev = 0, (0, 0)
    while i < n:
        run = min(rng.choice([1, 1, 2]), n - i)
        h = rng.choice([11, 12.5, 14, 16.5])
        dep = rng.choice([22, 24, 28])
        for j in range(i, i + run):
            lx0, lx1 = x0 + j * w, x0 + (j + 1) * w
            ww = not (prev[0] >= h and prev[1] >= dep)
            if facing == "S":
                sc.bldg.append((lx0, yf, lx1, yf + dep, h, ww))
                lot, ty = box(lx0, yf, lx1, yf + 39), yf + dep + 6
                sc.line("lotl", (lx1, yf + dep), (lx1, yf + 39))
            else:
                sc.bldg.append((lx0, yf - dep, lx1, yf, h, ww))
                lot, ty = box(lx0, yf - 39, lx1, yf), yf - dep - 6
                sc.line("lotl", (lx1, yf - 39), (lx1, yf - dep))
            sc.lots.append((lot, "inst"))
            if rng.random() < 0.14:
                sc.tree(rng, (lx0 + lx1) / 2, ty, "s", "n", "comm")
            prev = (h, dep)
        i += run


def scatter(sc, rng, region, avoid, n_e, n_n, owner, w_e, w_n, mind=8.5):
    placed = []
    keep_out = unary_union(avoid) if avoid else None
    minx, miny, maxx, maxy = region.bounds
    for status, n, w in (("e", n_e, w_e), ("n", n_n, w_n)):
        tries = 0
        while n and tries < 4000:
            tries += 1
            p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
            if not region.contains(p) or (
                keep_out is not None and keep_out.contains(p)
            ):
                continue
            if any(p.distance(q) < mind for q in placed):
                continue
            placed.append(p)
            sc.tree(rng, p.x, p.y, rng.choices("sml", w)[0], status, owner)
            n -= 1


def block_school(sc, rng, x0, y0, x1, y1):
    sx = x0 + 94
    sc.lots.append((box(x0, y0, sx, y1), "school"))
    sc.lots.append((box(sx, y0, x1, y1), "inst"))
    sc.bldg += [
        (x0 + 8, y0 + 4, x0 + 86, y0 + 22, 17, True),
        (x0 + 8, y0 + 22, x0 + 28, y0 + 68, 17, True),
    ]
    yard = box(x0 + 32, y0 + 26, x0 + 90, y1 - 4)
    sc.ground.append((yard, "asph"))
    court = box(x0 + 40, y0 + 34, x0 + 68, y0 + 52).exterior.coords
    for a, b in itertools.pairwise(court):
        sc.line("mark", a, b)
    sc.line("lotl", (sx, y0), (sx, y1))
    for tx in range(int(x0) + 36, int(x0) + 90, 9):  # along the yard's far edge
        sc.tree(rng, tx, y1 - 6.5, rng.choice("mml"), "n", "school")
    for ty in range(int(y0) + 30, int(y1) - 14, 10):  # and its street side
        sc.tree(rng, x0 + 87, ty, rng.choice("mml"), "n", "school")
    sc.tree(rng, x0 + 36, y0 + 30, "l", "e", "school")
    # a house of worship next door
    sc.bldg += [
        (sx + 8, y0 + 6, sx + 26, y0 + 44, 13, True),
        (sx + 26, y0 + 6, sx + 34, y0 + 14, 24, False),
        (sx + 30, y0 + 54, sx + 42, y0 + 70, 9, True),
    ]
    sc.tree(rng, sx + 37, y0 + 30, "l", "e", "inst")
    for tx, ty in [
        (sx + 12, y0 + 56),
        (sx + 20, y0 + 68),
        (sx + 38, y0 + 44),
        (sx + 8, y1 - 5),
    ]:
        sc.tree(rng, tx, ty, rng.choice("ml"), "n", "inst")
    sc.tree(rng, sx + 26, y1 - 5, "m", "n", "inst")


def tower(sc, cx, cy, h):
    sc.bldg += [
        (cx - 6, cy - 13, cx + 6, cy + 13, h, True),
        (cx - 13, cy - 6, cx - 6, cy + 6, h, True),
        (cx + 6, cy - 6, cx + 13, cy + 6, h, False),
    ]
    return box(cx - 13, cy - 13, cx + 13, cy + 13)


def block_nycha(sc, rng, x0, y0, x1, y1):
    blk = box(x0, y0, x1, y1)
    sc.lots.append((blk, "nycha"))
    sc.ground.append((blk, "lawn"))
    t1 = tower(sc, x0 + 34, y0 + 50, 42)
    t2 = tower(sc, x0 + 98, y0 + 54, 48)
    sc.bldg.append((x0 + 50, y0 + 8, x0 + 84, y0 + 20, 21, True))
    slab = box(x0 + 50, y0 + 8, x0 + 84, y0 + 20)
    lot = box(x0 + 106, y0 + 4, x0 + 136, y0 + 22)
    sc.ground.append((lot, "asph"))
    for k in range(1, 10):
        sc.line("mark", (x0 + 106 + 3 * k, y0 + 4), (x0 + 106 + 3 * k, y0 + 10))
        sc.line("mark", (x0 + 106 + 3 * k, y0 + 16), (x0 + 106 + 3 * k, y0 + 22))
    paths = [
        ((x0, y0 + 30), (x1, y0 + 30)),
        ((x0 + 66, y0), (x0 + 66, y1)),
        ((x0 + 6, y1), (x0 + 60, y0 + 30)),
    ]
    for a, b in paths:
        sc.line("path", a, b)
    avoid = [g.buffer(5) for g in (t1, t2, slab, lot)]
    avoid += [LineString(p).buffer(3) for p in paths]
    scatter(
        sc, rng, blk.buffer(-6), avoid, 7, 26, "nycha", [0, 0.4, 0.6], [0.1, 0.5, 0.4]
    )


def block_market(sc, rng, x0, y0, x1, y1):
    blk = box(x0, y0, x1, y1)
    sc.lots.append((blk, "inst"))
    sc.ground.append((blk, "asph"))
    sc.bldg.append((x0 + 6, y0 + 6, x0 + 74, y0 + 46, 7, True))
    for k in range(44):
        x = x0 + 6 + 3 * k
        sc.line("mark", (x, y1 - 10), (x, y1 - 4))
        sc.line("mark", (x, y1 - 26), (x, y1 - 16))
    for tx in range(int(x0) + 12, int(x1) - 4, 13):  # a planted row between the aisles
        sc.tree(rng, tx, y1 - 13, rng.choice("smm"), "n", "comm")
    for ty in range(int(y0) + 10, int(y1) - 34, 11):
        sc.tree(rng, x1 - 8, ty, rng.choice("mml"), "n", "comm")


def block_park(sc, rng, x0, y0, x1, y1):
    blk = box(x0, y0, x1, y1)
    sc.lots.append((blk, "park"))
    sc.ground.append((blk, "lawn"))
    pad = box(x0 + 78, y0 + 36, x0 + 132, y1 - 8)
    sc.ground.append((pad, "pad"))
    paths = [((x0, y0 + 30), (x1, y0 + 30)), ((x0 + 70, y0), (x0 + 70, y1))]
    paths.append(((x0 + 4, y1), (x0 + 70, y0 + 30)))
    for a, b in paths:
        sc.line("path", a, b)
    avoid = [pad.buffer(2)] + [LineString(p).buffer(3) for p in paths]
    scatter(
        sc,
        rng,
        blk.buffer(-6),
        avoid,
        11,
        9,
        "park",
        [0, 0.4, 0.6],
        [0.1, 0.5, 0.4],
        10,
    )


def build_scene() -> Scene:
    rng = random.Random(2027)
    sc = Scene()
    stops = [(58, 26.4), (236, 3.6)]
    for col in range(-2, 4):
        for row in range(-2, 4):
            x0, y0 = col * (BW + ST), ROW_Y[row]
            x1, y1 = x0 + BW, y0 + DEPTH
            s_s = 5 if row == 0 else 4
            s_n = 5 if row == -1 else 4
            sc.blocks.append(
                (box(x0, y0, x1, y1), box(x0 - 4, y0 - s_s, x1 + 4, y1 + s_n))
            )
            pe = rng.uniform(0.1, 0.3)
            street_trees(sc, rng, x0, y0, x1, y1, s_s, s_n, pe, 0.72, skip=stops)
            if (col, row) == (1, 0):
                block_school(sc, rng, x0, y0, x1, y1)
            elif (col, row) == (1, 1):
                block_nycha(sc, rng, x0, y0, x1, y1)
            elif (col, row) == (0, -1):
                block_market(sc, rng, x0, y0, x1, y1)
            elif (col, row) == (1, -1):
                block_park(sc, rng, x0, y0, x1, y1)
            elif row == 0:
                commercial(sc, rng, x0, x1, y0, "S")
                rowhouses(sc, rng, x0, x1, y1, "N")
            elif row == -1:
                commercial(sc, rng, x0, x1, y1, "N")
                rowhouses(sc, rng, x0, x1, y0, "S")
            else:
                rowhouses(sc, rng, x0, x1, y0, "S")
                rowhouses(sc, rng, x0, x1, y1, "N")
    # priority places: (kind of place, x, y, height of the pin's foot). Each pin carries the
    # symbol the tool uses for that kind of place (GLYPHS); the three priorities gather them:
    # homes (home, public housing), schools and care (school, older adult center), bus stops and
    # busy sidewalks (bus stop, subway entrance)
    sc.places = [
        ("home", 100, 97, 10),  # a row of homes
        ("home", 44, 138, 11),  # more homes
        ("public_housing", 214, 146, 0),  # public housing campus
        ("school", 215, 43, 17),  # school
        ("older_adult_center", 30, 27.5, 0),  # older adult center, in a storefront
        ("bus_stop", 58, 27, 0),  # bus stop
        ("bus_stop", 236, 3, 0),  # bus stop
        ("subway_entrance", 137, 27.5, 0),  # subway entrance
    ]
    return sc


# --- rendering ----------------------------------------------------------------------
class View:
    def __init__(self, cx, cy, w, h):
        self.w, self.h = w, h
        px, py = self._proj(cx, cy, 0)
        self.ox, self.oy = w / 2 - px, h / 2 - py

    @staticmethod
    def _proj(x, y, z):
        return SCALE * (x * C - y * S_), -SCALE * ((x * S_ + y * C) * A + z * B)

    def p(self, x, y, z=0.0):
        px, py = self._proj(x, y, z)
        return round(px + self.ox), round(py + self.oy)

    def inv(self, sx, sy):
        xr = (sx - self.ox) / SCALE
        yr = -(sy - self.oy) / (SCALE * A)
        return xr * C + yr * S_, -xr * S_ + yr * C

    def ground(self, margin):
        m = margin
        pts = [(-m, -m), (self.w + m, -m), (self.w + m, self.h + m), (-m, self.h + m)]
        return Polygon([self.inv(*c) for c in pts])

    def sees(self, x, y, z, margin):
        sx, sy = self.p(x, y, z)
        return -margin < sx < self.w + margin and -margin < sy < self.h + margin


def ring_d(view, coords, z=0.0):
    pts = [view.p(x, y, z) for x, y in coords]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return "M" + " ".join(f"{a},{b}" for a, b in pts) + "z"


def geom_d(view, geom):
    geom = geom.simplify(0.15)
    out = []
    for g in getattr(geom, "geoms", [geom]):
        if g.geom_type != "Polygon" or g.is_empty:
            continue
        out.append(ring_d(view, g.exterior.coords))
        out += [ring_d(view, r.coords) for r in g.interiors]
    return "".join(out)


def dots_d(pts):
    (px, py), out = pts[0], [f"M{pts[0][0]},{pts[0][1]}h0"]
    for x, y in pts[1:]:
        out.append(f"m{x - px},{y - py}h0")
        px, py = x, y
    return "".join(out)


def chunks(b):
    """Split a box into small pieces so a simple back-to-front sort draws it right."""
    x0, y0, x1, y1, h, ww = b
    nx = max(1, math.ceil((x1 - x0) / 8))
    ny = max(1, math.ceil((y1 - y0) / 8))
    for i in range(nx):
        for j in range(ny):
            a0, a1 = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
            b0, b1 = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
            yield a0, b0, a1, b1, h, j == 0, i == 0 and ww


# afternoon sun on July 21 in New York, 1 pm to 5 pm: (azimuth relative to 4 pm, elevation)
AFTERNOON = [(-73, 71), (-33, 66), (-13, 57), (0, 47.2), (10, 36)]


def sun(rel_az_deg, elev_deg):
    """Shadow vector (x, y per metre of height) for a sun rotated from the 4 pm one."""
    a = math.radians(-rel_az_deg)
    k = 1 / math.tan(math.radians(elev_deg))
    return (
        SHX * math.cos(a) - SHY * math.sin(a),
        SHX * math.sin(a) + SHY * math.cos(a),
        k,
    )


def tree_shadow(t, sv=(SHX, SHY, K)):
    sx, sy, k = sv
    rz = 0.36 * t["h"]
    zc = t["h"] - rz
    z1, z2 = zc - 0.4 * rz, zc + 0.4 * rz
    a = (t["x"] + sx * k * z1, t["y"] + sy * k * z1)
    b = (t["x"] + sx * k * z2, t["y"] + sy * k * z2)
    return LineString([a, b]).buffer(t["d"] / 2 * 0.92, quad_segs=5)


def bldg_shadow(b, sv=(SHX, SHY, K)):
    sx, sy, k = sv
    x0, y0, x1, y1, h, _ = b
    dx, dy = sx * k * h, sy * k * h
    return unary_union(
        [box(x0, y0, x1, y1), box(x0 + dx, y0 + dy, x1 + dx, y1 + dy)]
    ).convex_hull


# Felt heat is drawn as the change from today, on a scale from no change to cooler.
# Colors only: no values are implied.
CHANGE_RAMP = ["#eceeea", "#8ab6d6", "#3a6fa8"]  # no change -> cooler


def change_ramp(v):
    v = min(1.0, max(0.0, v)) * (len(CHANGE_RAMP) - 1)
    i = min(int(v), len(CHANGE_RAMP) - 2)
    return mix(CHANGE_RAMP[i], CHANGE_RAMP[i + 1], v - i)


def heat_grid(sc, area, trees, bldgs, cell=10.0):
    """A mock grid of felt heat, as a thermal-comfort model would report it.

    Illustrative weights, not physics: the share of each cell in shade averaged over
    the afternoon dominates; shade in the neighbouring cells (cooler surfaces giving
    off less heat) adds a little; so do a small air-cooling term that grows with the
    amount of canopy nearby, and grass versus pavement.
    """
    shadows = [
        unary_union([bldg_shadow(b, sun(*s)) for b in bldgs] + [tree_shadow(t, sun(*s)) for t in trees])
        for s in AFTERNOON
    ]  # fmt: skip
    roofs = unary_union([box(*b[:4]) for b in bldgs])
    lawn = unary_union([g for g, c in sc.ground if c == "lawn"])
    crowns = unary_union([Point(t["x"], t["y"]).buffer(t["d"] / 2) for t in trees])
    x0, y0, x1, y1 = area.bounds
    x0, y0 = math.floor(x0 / cell) * cell, math.floor(y0 / cell) * cell
    cells = {}
    for i in range(int((x1 - x0) / cell) + 1):
        for j in range(int((y1 - y0) / cell) + 1):
            c = box(
                x0 + i * cell, y0 + j * cell, x0 + (i + 1) * cell, y0 + (j + 1) * cell
            )
            if not c.intersects(area):
                continue
            open_ = c.difference(roofs)
            if open_.area < 0.2 * cell * cell:
                continue
            shade = sum(open_.intersection(sh).area for sh in shadows) / len(shadows)
            cells[i, j] = (
                c,
                shade / open_.area,
                open_.intersection(lawn).area / open_.area,
            )
    out = []
    for (i, j), (c, s, g) in cells.items():
        near = [cells[i + a, j + b][1] for a in (-1, 0, 1) for b in (-1, 0, 1)
                if (a or b) and (i + a, j + b) in cells]  # fmt: skip
        s_near = sum(near) / len(near) if near else s
        zone = c.centroid.buffer(25)
        cover = crowns.intersection(zone).area / zone.area
        cluster = min(1.0, max(0.0, (cover - 0.15) / 0.35))
        heat = 1 - 0.66 * s - 0.14 * s_near - 0.08 * cluster - 0.07 * g
        out.append((c, heat))
    return out


STYLE = """
.sw{fill:#eef0ed;stroke:#dde0dc;stroke-width:1.5}.land{fill:#e6e9e5}
.lawn{fill:#dbe5d5}.asph{fill:#dcdeda}.pad{fill:#e6ddcd}
.l{fill:none;stroke-linecap:round}.lotl{stroke:#d2d6d1;stroke-width:1.6}
.mark{stroke:#eef0ed;stroke-width:1.6}.path{stroke:#eff1ee;stroke-width:22}
.shb{fill:#141816;opacity:.11}.sht{fill:#141816;opacity:.15}
.hg{opacity:.8;stroke:#fbfcfb;stroke-width:1.4;stroke-opacity:.7}
.sun{fill:#e8b54a;opacity:.78}.shade{fill:#0072b2;opacity:.62}.prio{fill:#cc79a7;opacity:.85}
.rf{fill:#f4f5f3;stroke:#f4f5f3}.ws{fill:#c4c8c3;stroke:#c4c8c3}.ww{fill:#d9dcd8;stroke:#d9dcd8}
.rf,.ws,.ww{stroke-width:1.2;stroke-linejoin:round}
.d{fill:none;stroke-linecap:round;stroke-width:5.8}
.e0{stroke:#1c520b}.e1{stroke:#2a6f10}.e2{stroke:#4d9630}
.n0{stroke:#3f9418}.n1{stroke:#62bd31}.n2{stroke:#93d968}
.g0{stroke:#858d85}.g1{stroke:#9ea69e}.g2{stroke:#bcc3bc}
.pin{fill:#14120f;stroke:#f6f8f6;stroke-width:4}.stem{stroke:#14120f;stroke-width:4}
.gf{fill:#f6f8f6;fill-rule:evenodd}.gs{fill:none;stroke:#f6f8f6;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
"""
for _k, _c in OWNERS.items():
    STYLE += f".o-{_k}{{fill:{_c};opacity:.34}}"
    STYLE += f".{_k}0{{stroke:{mix(_c, '#000000', 0.28)}}}.{_k}1{{stroke:{_c}}}"
    STYLE += f".{_k}2{{stroke:{mix(_c, '#ffffff', 0.38)}}}"


# Pictograms on a 24 x 24 box, as in app/src/map/icons.ts (keep the two in step), plus a house
# for homes, which the tool marks by lot rather than with a pin.
GLYPHS = {
    "home": {"fill": "M12 5.2 5.2 11.2h1.9v7.4h9.8v-7.4h1.9Z M10.6 14.2h2.8v4.4h-2.8Z"},
    "bus_stop": {
        "fill": "M8.6 5.8h6.8a1.6 1.6 0 0 1 1.6 1.6v8.1H7V7.4a1.6 1.6 0 0 1 1.6-1.6Z M8.5 7.6h7v3.6h-7Z "
        "M8.3 12.7h1.8v1.3H8.3Z M13.9 12.7h1.8v1.3h-1.8Z M7.9 15.5h2.2v2.2H7.9Z M13.9 15.5h2.2v2.2h-2.2Z",
    },
    "subway_entrance": {
        "fill": "M10 5.2h4a3 3 0 0 1 3 3v6a1.8 1.8 0 0 1-1.8 1.8H8.8A1.8 1.8 0 0 1 7 14.2v-6a3 3 0 0 1 3-3Z "
        "M8.7 8h6.6v3.3H8.7Z M8.7 13.5a.9.9 0 1 0 1.8 0a.9.9 0 1 0-1.8 0Z "
        "M13.5 13.5a.9.9 0 1 0 1.8 0a.9.9 0 1 0-1.8 0Z M9.1 16.6h1.6l-1.5 2.2H7.6Z M13.3 16.6h1.6l1.5 2.2h-1.6Z",
    },
    "school": {
        "fill": "M12 5.6 4.6 9.6 12 13.6l7.4-4Z M7.6 12.7v2.9c0 1 2 2.1 4.4 2.1s4.4-1.1 4.4-2.1v-2.9L12 15.1Z "
        "M18.3 10.4h1v4.3h-1Z",
    },
    "older_adult_center": {
        "fill": "M9.3 6.7a1.8 1.8 0 1 0 3.6 0a1.8 1.8 0 1 0-3.6 0Z",
        "stroke": "M11.1 9.6v4.7 M11.1 14.3l-1.9 4.2 M11.1 14.3l1.7 4.2 M11.1 10.6l3.5 1.9 M15.2 12.2v6.3",
    },
    "public_housing": {
        "fill": "M7.8 5.4h8.4v13.2H7.8Z M9.5 7.1h1.9v1.8H9.5Z M12.6 7.1h1.9v1.8h-1.9Z M9.5 10.3h1.9v1.8H9.5Z "
        "M12.6 10.3h1.9v1.8h-1.9Z M9.5 13.5h1.9v1.8H9.5Z M12.6 13.5h1.9v1.8h-1.9Z M11 16.5h2v2.1h-2Z",
    },
}


def glyph(kind: str, cx: float, cy: float, size: float) -> str:
    """The pictogram for a kind of place, centred on (cx, cy), size pixels across."""
    g, k = GLYPHS[kind], size / 24
    out = f'<g transform="translate({cx - 12 * k:.1f},{cy - 12 * k:.1f}) scale({k:.3f})">'
    if "fill" in g:
        out += f'<path class="gf" d="{g["fill"]}"/>'
    if "stroke" in g:
        out += f'<path class="gs" d="{g["stroke"]}"/>'
    return out + "</g>"


def render(sc, name, center, size, mode="canopy", new=True, label=""):
    view = View(*center, *size)
    w, h = size
    area = view.ground(40)
    near = view.ground(700)
    el = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{label}"><style>{STYLE}</style>'
        ),
        f'<rect width="{w}" height="{h}" fill="#fbfcfb"/>',
    ]

    def add(cls, geom):
        g = geom.intersection(area)
        if not g.is_empty:
            el.append(f'<path class="{cls}" d="{geom_d(view, g)}"/>')

    add("sw", unary_union([s for _, s in sc.blocks if s.intersects(area)]))
    blocks = unary_union([b for b, _ in sc.blocks if b.intersects(area)])
    add("land", blocks)
    walks = unary_union([s for _, s in sc.blocks if s.intersects(area)]).difference(
        blocks
    )
    for geom, cls in sc.ground:
        add(cls, geom)
    # owners mode colors the new trees only, as the tool does; the land keeps its plain colors
    for cls, segs in sc.lines.items():
        d = "".join(
            "M{},{} {},{}".format(*view.p(*a), *view.p(*b))
            for a, b in segs
            if area.intersects(LineString([a, b]))
        )
        if d:
            el.append(f'<path class="l {cls}" d="{d}"/>')

    trees = [t for t in sc.trees if (new or t["status"] == "e")]
    trees = [t for t in trees if near.contains(Point(t["x"], t["y"]))]
    bldgs = [b for b in sc.bldg if near.intersects(box(*b[:4]))]
    sh_b = unary_union([bldg_shadow(b) for b in bldgs])
    sh_t = unary_union([tree_shadow(t) for t in trees])
    if mode == "heat-change":
        # the same grid with and without the new trees; only the difference is drawn
        today = [t for t in trees if t["status"] == "e"]
        before = heat_grid(sc, area, today, bldgs)
        after = heat_grid(sc, area, trees, bldgs)
        for (cell, h0), (_, h1) in zip(before, after):
            el.append(
                f'<path class="hg" fill="{change_ramp((h0 - h1) / 0.5)}" '
                f'd="{ring_d(view, cell.exterior.coords)}"/>'
            )
    elif mode == "shade":
        add("shb", sh_b.union(sh_t))
        shaded = walks.intersection(sh_b.union(sh_t))
        add("sun", walks.difference(shaded))
        add("shade", shaded)
    else:
        add("shb", sh_b)
        add("sht", sh_t.difference(sh_b))
    if mode == "priority":
        reach = [Point(x, y).buffer(42) for _, x, y, _ in sc.places]
        reach.append(box(-40, -6, 340, 36))  # busy sidewalks along the avenue (time exposed)
        add("prio", walks.intersection(unary_union(reach)))

    objs = []
    for b in bldgs:
        for a0, b0, a1, b1, bh, south, west in chunks(b):
            if not view.sees((a0 + a1) / 2, (b0 + b1) / 2, bh / 2, 60 + bh * B * SCALE):
                continue
            s = ""
            if south:
                q = [
                    view.p(a0, b0),
                    view.p(a1, b0),
                    view.p(a1, b0, bh),
                    view.p(a0, b0, bh),
                ]
                s += '<path class="ws" d="M{}z"/>'.format(
                    " ".join(f"{x},{y}" for x, y in q)
                )
            if west:
                q = [
                    view.p(a0, b0),
                    view.p(a0, b1),
                    view.p(a0, b1, bh),
                    view.p(a0, b0, bh),
                ]
                s += '<path class="ww" d="M{}z"/>'.format(
                    " ".join(f"{x},{y}" for x, y in q)
                )
            roof = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
            s += f'<path class="rf" d="{ring_d(view, roof, bh)}"/>'
            objs.append((depth((a0 + a1) / 2, (b0 + b1) / 2), s))
    for t in trees:
        if not view.sees(t["x"], t["y"], t["h"] / 2, 140):
            continue
        if mode == "owners":
            pre = t["owner"] if t["status"] == "n" else "g"
        else:
            pre = "n" if t["status"] == "n" else "e"
        s = ""
        for tone in (0, 1, 2):
            pts = [
                view.p(t["x"] + x, t["y"] + y, z)
                for x, y, z, k in t["pts"]
                if k == tone
            ]
            if pts:
                s += f'<path class="d {pre}{tone}" d="{dots_d(pts)}"/>'
        objs.append((depth(t["x"], t["y"]), s))
    el += [s for _, s in sorted(objs, key=lambda o: -o[0])]

    if mode == "priority":
        for n, x, y, z in sorted(sc.places, key=lambda q: -depth(q[1], q[2])):
            fx, fy = view.p(x, y, z)
            el.append(f'<path class="stem" d="M{fx},{fy}v-66"/>')
            el.append(f'<circle class="pin" cx="{fx}" cy="{fy - 108}" r="44"/>')
            el.append(glyph(n, fx, fy - 108, 70))
    el.append("</svg>")
    path = OUT / f"{name}.svg"
    path.write_text("".join(el))
    print(
        f"{path.relative_to(ROOT)}  {path.stat().st_size / 1024:.0f} KB  {len(objs)} objects"
    )


# --- locator map --------------------------------------------------------------------
BORO_URL = "https://data.cityofnewyork.us/resource/gthc-hcne.geojson"


def locator():
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / "boroughs.geojson"
    if not cached.exists():
        r = requests.get(BORO_URL, timeout=60)
        r.raise_for_status()
        cached.write_bytes(r.content)
    boros = [shape(f["geometry"]) for f in json.loads(cached.read_text())["features"]]
    cds = json.loads(
        (ROOT / "data/generative-canopy-community-districts.geojson").read_text()
    )
    lat0 = math.radians(40.7)
    size, pad = 640, 14

    def flat(g):  # equirectangular is fine at city scale
        def ring(r):
            return [(x * math.cos(lat0), y) for x, y, *_ in r.coords]

        return [Polygon(ring(p.exterior)) for p in getattr(g, "geoms", [g])]

    city = [p for g in boros for p in flat(g)]
    minx = min(p.bounds[0] for p in city)
    maxy = max(p.bounds[3] for p in city)
    span = max(
        max(p.bounds[2] for p in city) - minx,
        maxy - min(p.bounds[1] for p in city),
    )
    k = (size - 2 * pad) / span

    def d(polys, tol):
        out = []
        for p in polys:
            p = p.simplify(tol)
            if p.is_empty or p.area < 2e-7:
                continue
            pts = [
                (pad + (x - minx) * k, pad + (maxy - y) * k)
                for x, y in p.exterior.coords
            ]
            out.append("M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts[:-1]) + "z")
        return "".join(out)

    el = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" role="img" '
            'aria-label="Map of New York City with the three pilot community districts">'
            "<style>.b{fill:#e0e5e0;stroke:#f6f8f6;stroke-width:1.5}"
            ".c{fill:#6bc43a;stroke:#2a6f10;stroke-width:1.5}"
            ".pin{fill:#14120f;stroke:#f6f8f6;stroke-width:2.5}.lead{stroke:#14120f;stroke-width:2}"
            '.num{fill:#f6f8f6;font:700 17px "Helvetica Neue",Arial,sans-serif;text-anchor:middle}'
            "</style>"
        ),
        f'<path class="b" d="{d(city, 0.0006)}"/>',
    ]
    order = {"202": 1, "305": 2, "404": 3}
    pins = []
    for f in cds["features"]:
        polys = flat(shape(f["geometry"]))
        el.append(f'<path class="c" d="{d(polys, 0.0003)}"/>')
        c = unary_union(polys).centroid
        x, y = pad + (c.x - minx) * k, pad + (maxy - c.y) * k
        n = order[f["properties"]["boro_cd"]]
        px = x + 46  # pin sits beside the district, on a short leader
        pins.append(f'<path class="lead" d="M{x:.0f},{y:.0f}H{px:.0f}"/>')
        pins.append(f'<circle class="pin" cx="{px:.0f}" cy="{y:.0f}" r="15"/>')
        pins.append(f'<text class="num" x="{px:.0f}" y="{y + 6:.0f}">{n}</text>')
    el += pins + ["</svg>"]
    path = OUT / "districts.svg"
    path.write_text("".join(el))
    print(f"{path.relative_to(ROOT)}  {path.stat().st_size / 1024:.0f} KB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sc = build_scene()
    block = "An illustrative city block drawn as grey building massing with point-cloud trees"
    render(sc, "hero", (150, 78), (2800, 1400), label=f"{block}.")
    render(sc, "shade-today", (150, 70), (1500, 1150), "shade", False,
           f"{block}; most sidewalks are in full sun.")  # fmt: skip
    render(sc, "shade-strategy", (150, 70), (1500, 1150), "shade", True,
           f"{block}; with new trees at their 2040 size, most sidewalks are in shade.")  # fmt: skip
    render(sc, "heat-change", (150, 84), (2200, 1400), "heat-change", True,
           f"{block}, under a grid colored by how much cooler each cell feels with new trees at their 2040 size: most of the change is close to the trees.")  # fmt: skip
    render(sc, "priority-places", (150, 84), (2200, 1400), "priority", False,
           f"{block}; pins with a symbol for each kind of place (homes, public housing, a school, an older adult center, bus stops, a subway entrance), and the sidewalks near them highlighted.")  # fmt: skip
    render(sc, "who-plants", (150, 84), (2200, 1400), "owners", True,
           f"{block}; new trees are colored by who controls the land.")  # fmt: skip
    locator()


if __name__ == "__main__":
    main()
