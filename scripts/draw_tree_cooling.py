"""Draw site/assets/tree-cooling.svg. The sun is a point; every ray starts at it, and the
crown's shadow is the crown projected from the sun onto the ground, so the geometry holds.

Run from the repository root:  uv run scripts/draw_tree_cooling.py
"""

import math
import pathlib

G = 430  # ground line
SX, SY, SR = 690, 70, 38  # sun
CX, CY, RX, RY = 860, 290, 62, 50
PS = 0.62  # people's scale   # crown (one ellipse)
TW = 14  # trunk width
P1, P2 = 300, 0  # left person x; right person placed in the shadow below


def ground(px, py, gy=G):  # project a point from the sun down to height gy
    t = (gy - SY) / (py - SY)
    return SX + (px - SX) * t


pts = [
    (CX + RX * math.cos(a), CY + RY * math.sin(a))
    for a in [i * math.pi / 360 for i in range(720)]
]
proj = [(ground(x, y), (x, y)) for x, y in pts if y > SY]
lo = min(proj)
hi = max(proj)
sh0, sh1 = lo[0], hi[0]
HEAD = G - 96 * PS - 14 * PS  # top of a person's head
hx = [ground(x, y, HEAD) for x, y in pts if y > SY]
lo_ok, hi_ok = max(sh0, min(hx), CX + 30), min(sh1, max(hx))
assert lo_ok < hi_ok, "no spot where a whole person is in shade"
P2 = round((lo_ok + hi_ok) / 2)


def from_sun(tx, ty, gap=SR + 12, stop=6):
    d = math.hypot(tx - SX, ty - SY)
    ux, uy = (tx - SX) / d, (ty - SY) / d
    return f"M{SX + ux * gap:.0f} {SY + uy * gap:.0f} L{tx - ux * stop:.0f} {ty - uy * stop:.0f}"


def edge(angle_deg):  # a point on the crown's edge
    a = math.radians(angle_deg)
    return CX + RX * math.cos(a), CY + RY * math.sin(a)


def person(x, s=PS):  # feet on the ground, scaled figure
    head_y = G - 96 * s
    body = (
        f"M{x - 14 * s:.1f} {G - 78 * s:.1f}h{28 * s:.1f}l{5 * s:.1f} {44 * s:.1f}h{-9 * s:.1f}v{34 * s:.1f}"
        f"h{-9 * s:.1f}v{-30 * s:.1f}h{-2 * s:.1f}v{30 * s:.1f}h{-9 * s:.1f}v{-34 * s:.1f}h{-9 * s:.1f}z"
    )
    return f'<g class="who"><circle cx="{x}" cy="{head_y:.1f}" r="{14 * s:.1f}"/><path d="{body}"/></g>'


def wave(x, n=3):
    return f'<path class="wave" d="M{x} {G - 8}q8-10 0-20' + "t0-20" * (n - 1) + '"/>'


rays = [from_sun(P1 - 2, HEAD), from_sun(470, G - 4)]
rays += [from_sun(*edge(a)) for a in (200, 230, 262)]
(t0x, t0y), (t1x, t1y) = lo[1], hi[1]
svg = (
    f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 560" role="img" aria-label="Diagram: a person in full sun on hot pavement, and a person in a tree's shade, where the crown blocks the sun, the pavement stays cooler and the leaves cool the air a little.">
<!-- Drawn by scripts/draw_tree_cooling.py -->
<style>
.ray{{fill:none;stroke:#e8b54a;stroke-width:5;stroke-linecap:round}}
.wave{{fill:none;stroke:#d6542b;stroke-width:4;stroke-linecap:round;opacity:.85}}
.vap{{fill:none;stroke:#0072b2;stroke-width:4;stroke-linecap:round;opacity:.75}}
.who{{fill:#4a463e}}
.n circle{{fill:#14120f}}.n text{{fill:#fbfcfb;font:700 24px "Helvetica Neue",Arial,sans-serif;text-anchor:middle}}
</style>
<defs>
<marker id="tip" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L10 5L0 10z" fill="#e8b54a"/></marker>
<marker id="vtip" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="3.4" markerHeight="3.4" orient="auto"><path d="M0 0L10 5L0 10z" fill="#0072b2"/></marker>
</defs>
<rect width="1200" height="560" fill="#fbfcfb"/>
<rect x="0" y="{G}" width="1200" height="{560 - G}" fill="#e6e9e5"/>
<rect x="0" y="{G}" width="1200" height="16" fill="#e8b54a" opacity=".75"/>
<path d="M{t0x:.0f} {t0y:.0f} L{t1x:.0f} {t1y:.0f} L{sh1:.0f} {G} L{sh0:.0f} {G} Z" fill="#0072b2" opacity=".07"/>
<rect x="{sh0:.0f}" y="{G}" width="{sh1 - sh0:.0f}" height="16" fill="#0072b2" opacity=".62"/>
<circle cx="{SX}" cy="{SY}" r="{SR}" fill="#e8b54a" stroke="#7a5209" stroke-width="3"/>
<path d="'''
    + "".join(
        f"M{SX + math.cos(math.radians(a)) * (SR + 8):.0f} {SY + math.sin(math.radians(a)) * (SR + 8):.0f}L{SX + math.cos(math.radians(a)) * (SR + 20):.0f} {SY + math.sin(math.radians(a)) * (SR + 20):.0f}"
        for a in range(0, 360, 45)
        if a not in (90, 135, 45)
    )
    + """" stroke="#7a5209" stroke-width="3" stroke-linecap="round"/>
"""
    + "\n".join(f'<path class="ray" marker-end="url(#tip)" d="{r}"/>' for r in rays)
    + f'''
{wave(90)}{wave(235, 2)}{wave(520)}{wave(610, 2)}{wave(1130, 2)}
<rect x="{CX - TW / 2:.0f}" y="{CY + RY - 8}" width="{TW}" height="{G - (CY + RY - 8)}" fill="#5a5247"/>
<ellipse cx="{CX}" cy="{CY}" rx="{RX}" ry="{RY}" fill="#6bc43a" stroke="#2a6f10" stroke-width="3"/>
'''
    + "".join(
        f'<path class="vap" marker-end="url(#vtip)" d="M{x} {CY - RY - 12}q-8-9 0-18t0-20"/>'
        for x in (CX - 36, CX, CX + 36)
    )
    + f'''
{person(P1)}
{person(P2)}
<g class="n"><circle cx="680" cy="250" r="20"/><text x="680" y="258">1</text></g>
<g class="n"><circle cx="{P2 + 48}" cy="{G - 26}" r="20"/><text x="{P2 + 48}" y="{G - 18}">2</text></g>
<g class="n"><circle cx="{CX + 85}" cy="{CY - RY - 40}" r="20"/><text x="{CX + 85}" y="{CY - RY - 32}">3</text></g>
</svg>
'''
)
(
    pathlib.Path(__file__).resolve().parents[1] / "site/assets/tree-cooling.svg"
).write_text(svg)
print(f"shadow {sh0:.0f}-{sh1:.0f}, person in shade at {P2}")
