"""Draw the two tree-cooling pictures on the landing page.

    site/assets/tree-cooling-sun.svg     a person on a sidewalk in full sun
    site/assets/tree-cooling-shade.svg   the same person in a tree's shade

Both pictures share one sun, one bundle of parallel rays and one person, so they can be
compared directly; the second adds the tree. Nothing is placed by eye: each ray runs from
the sun until it first meets the crown, the person or the ground, and the shadows are the
crown and the person projected along the same direction, so the geometry always holds.

Run from the repository root:  uv run scripts/draw_tree_cooling.py
"""

from __future__ import annotations

import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "site" / "assets"

W, H, G = 600, 580, 500  # picture size and the ground line
SUN = (492, 62)
SUN_R = 36
ELEV = math.radians(55)  # how high the sun stands
D = (-math.cos(ELEV), math.sin(ELEV))  # the way the light travels: down and to the left
N = (D[1], -D[0])  # across the rays
RAY_OFFSETS = (-52, 0, 70)  # three parallel rays, measured across the bundle
SLOPE = -D[0] / D[1]  # how far a shadow shifts left for each unit of height

PS = 1.1  # person's scale
HEAD_Y = G - 96 * PS  # head centre
HEAD_R = 14 * PS
# The middle ray is aimed at the person's head.
PX = SUN[0] - SLOPE * (HEAD_Y - SUN[1])

CROWN_RX, CROWN_RY = 118, 86
CROWN_Y = 282
# The crown sits on the middle of the ray bundle, between the sun and the person.
_mid = (RAY_OFFSETS[0] + RAY_OFFSETS[-1]) / 2
CROWN_X = SUN[0] + N[0] * _mid - SLOPE * (CROWN_Y - (SUN[1] + N[1] * _mid))

C_SUN, C_SUN_EDGE, C_RAY = "#e8b54a", "#7a5209", "#e8b54a"
C_SHADE, C_HEAT, C_VAPOUR = "#0072b2", "#d6542b", "#0072b2"
C_LEAF, C_LEAF_EDGE, C_TRUNK, C_PERSON = "#6bc43a", "#2a6f10", "#5a5247", "#4a463e"


def ground_x(x: float, y: float) -> float:
    """Where the shadow of a point lands on the ground."""
    return x - SLOPE * (G - y)


def crown_edge() -> list[tuple[float, float]]:
    return [
        (CROWN_X + CROWN_RX * math.cos(a), CROWN_Y + CROWN_RY * math.sin(a))
        for a in (i * math.pi / 180 for i in range(360))
    ]


def hit_ellipse(p, cx, cy, rx, ry) -> float | None:
    """Distance along a ray from p to an ellipse, or None if it misses."""
    ox, oy = (p[0] - cx) / rx, (p[1] - cy) / ry
    dx, dy = D[0] / rx, D[1] / ry
    a, b, c = dx * dx + dy * dy, 2 * (ox * dx + oy * dy), ox * ox + oy * oy - 1
    disc = b * b - 4 * a * c
    if disc < 0:
        return None
    t = (-b - math.sqrt(disc)) / (2 * a)
    return t if t > 0 else None


def hit_box(p, x0, y0, x1, y1) -> float | None:
    """Distance along a ray from p to a box, or None if it misses."""
    best = None
    for t in ((x1 - p[0]) / D[0], (y0 - p[1]) / D[1]):  # its sunward side and its top
        x, y = p[0] + D[0] * t, p[1] + D[1] * t
        if t > 0 and x0 - 0.5 <= x <= x1 + 0.5 and y0 - 0.5 <= y <= y1 + 0.5:
            best = t if best is None else min(best, t)
    return best


def rays(with_tree: bool) -> list[str]:
    out = []
    for o in RAY_OFFSETS:
        start = (
            SUN[0] + N[0] * o + D[0] * (SUN_R + 14),
            SUN[1] + N[1] * o + D[1] * (SUN_R + 14),
        )
        hits = [
            (G - start[1]) / D[1],
            hit_ellipse(start, PX, HEAD_Y, HEAD_R, HEAD_R),
            hit_box(start, PX - 12 * PS, G - 78 * PS, PX + 12 * PS, G),
        ]
        if with_tree:
            hits.append(hit_ellipse(start, CROWN_X, CROWN_Y, CROWN_RX, CROWN_RY))
        t = (
            min(h for h in hits if h is not None) - 7
        )  # stop just short, for the arrowhead
        end = (start[0] + D[0] * t, start[1] + D[1] * t)
        out.append(
            f'<path class="ray" marker-end="url(#tip)" '
            f'd="M{start[0]:.0f} {start[1]:.0f}L{end[0]:.0f} {end[1]:.0f}"/>'
        )
    return out


def sun() -> str:
    x, y = SUN
    spokes = "".join(
        f"M{x + math.cos(a) * (SUN_R + 9):.0f} {y + math.sin(a) * (SUN_R + 9):.0f}"
        f"L{x + math.cos(a) * (SUN_R + 21):.0f} {y + math.sin(a) * (SUN_R + 21):.0f}"
        for a in (math.radians(d) for d in (170, 215, 260, 305, 350, 35))
    )  # no spokes on the side the rays leave from
    return (
        f'<circle cx="{x}" cy="{y}" r="{SUN_R + 34}" fill="{C_SUN}" opacity=".13"/>'
        f'<circle cx="{x}" cy="{y}" r="{SUN_R}" fill="{C_SUN}" stroke="{C_SUN_EDGE}" stroke-width="3"/>'
        f'<path d="{spokes}" stroke="{C_SUN_EDGE}" stroke-width="3" stroke-linecap="round"/>'
    )


def person() -> str:
    s, x = PS, PX
    body = (
        f"M{x - 14 * s:.1f} {G - 78 * s:.1f}h{28 * s:.1f}l{5 * s:.1f} {44 * s:.1f}h{-9 * s:.1f}"
        f"v{34 * s:.1f}h{-9 * s:.1f}v{-30 * s:.1f}h{-2 * s:.1f}v{30 * s:.1f}h{-9 * s:.1f}"
        f"v{-34 * s:.1f}h{-9 * s:.1f}z"
    )
    return (
        f'<g fill="{C_PERSON}"><circle cx="{x:.1f}" cy="{HEAD_Y:.1f}" r="{HEAD_R:.1f}"/>'
        f'<path d="{body}"/></g>'
    )


def waves(xs: list[tuple[float, int]]) -> str:
    return "".join(
        f'<path class="wave" d="M{x:.0f} {G - 8}q8-10 0-20' + "t0-20" * (n - 1) + '"/>'
        for x, n in xs
    )


def marker(n: int, x: float, y: float) -> str:
    return (
        f'<g><circle cx="{x:.0f}" cy="{y:.0f}" r="19" fill="#14120f" stroke="#fbfcfb" stroke-width="3"/>'
        f'<text x="{x:.0f}" y="{y + 8:.0f}" class="num">{n}</text></g>'
    )


def picture(with_tree: bool) -> str:
    edge = crown_edge()
    shadow = [ground_x(x, y) for x, y in edge]
    sh0, sh1 = min(shadow), max(shadow)
    own0 = ground_x(PX, HEAD_Y - HEAD_R) - 4  # the person's own shadow
    parts = [
        f'<rect width="{W}" height="{H}" fill="#fbfcfb"/>',
        f'<rect y="{G}" width="{W}" height="{H - G}" fill="#e6e9e5"/>',
        f'<rect y="{G}" width="{W}" height="16" fill="{C_SUN}" opacity=".75"/>',
    ]
    if with_tree:
        # the person must stand wholly in the crown's shadow, head to foot
        head_shadow = ground_x(PX, HEAD_Y - HEAD_R)
        assert sh0 + 8 < head_shadow and PX + 12 * PS < sh1 - 8, (
            "person is not in the shade"
        )
        lo = min(edge, key=lambda p: ground_x(*p))
        hi = max(edge, key=lambda p: ground_x(*p))
        parts += [
            (
                f'<path d="M{lo[0]:.0f} {lo[1]:.0f}L{hi[0]:.0f} {hi[1]:.0f}L{sh1:.0f} {G}L{sh0:.0f} {G}Z" '
                f'fill="{C_SHADE}" opacity=".07"/>'
            ),
            f'<rect x="{sh0:.0f}" y="{G}" width="{sh1 - sh0:.0f}" height="16" fill="{C_SHADE}" opacity=".62"/>',
            waves([(sh0 - 62, 2), (sh1 + 40, 3), (sh1 + 96, 2)]),
        ]
    else:
        parts += [
            f'<rect x="{own0:.0f}" y="{G}" width="{PX - own0:.0f}" height="16" fill="{C_SHADE}" opacity=".45"/>',
            waves(
                [
                    (own0 - 96, 3),
                    (own0 - 34, 2),
                    (PX + 46, 3),
                    (PX + 104, 2),
                    (PX + 168, 3),
                ]
            ),
        ]
    parts.append(sun())
    if with_tree:
        tw = 16
        parts += [
            (
                f'<rect x="{CROWN_X - tw / 2:.0f}" y="{CROWN_Y + CROWN_RY - 10:.0f}" width="{tw}" '
                f'height="{G - (CROWN_Y + CROWN_RY - 10):.0f}" fill="{C_TRUNK}"/>'
            ),
            (
                f'<ellipse cx="{CROWN_X:.0f}" cy="{CROWN_Y}" rx="{CROWN_RX}" ry="{CROWN_RY}" '
                f'fill="{C_LEAF}" stroke="{C_LEAF_EDGE}" stroke-width="3"/>'
            ),
        ]
        # water vapour leaves the crown on the side away from the rays
        for a in (205, 232, 258):
            x = CROWN_X + (CROWN_RX + 12) * math.cos(math.radians(a))
            y = CROWN_Y + (CROWN_RY + 12) * math.sin(math.radians(a))
            parts.append(
                f'<path class="vap" marker-end="url(#vtip)" d="M{x:.0f} {y:.0f}q-8-9 0-18t0-20"/>'
            )
    parts += rays(with_tree)
    parts.append(person())
    if with_tree:
        top = (CROWN_X + CROWN_RX * 0.62, CROWN_Y - CROWN_RY * 0.9)
        vap = (
            CROWN_X + (CROWN_RX + 12) * math.cos(math.radians(205)) - 34,
            CROWN_Y + (CROWN_RY + 12) * math.sin(math.radians(205)) - 44,
        )
        parts += [
            marker(1, top[0] + 58, top[1] + 62),
            marker(2, sh0 + 34, G - 26),
            marker(3, vap[0], vap[1]),
        ]
    label = (
        "A person in the shade of a tree: the crown stops the sun's rays, the pavement in its "
        "shadow stays cooler, and the leaves cool the air a little."
        if with_tree
        else "A person on a sidewalk in full sun, with heat rising from the pavement."
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">
<!-- Drawn by scripts/draw_tree_cooling.py -->
<style>
.ray{{fill:none;stroke:{C_RAY};stroke-width:6;stroke-linecap:round}}
.wave{{fill:none;stroke:{C_HEAT};stroke-width:4;stroke-linecap:round;opacity:.85}}
.vap{{fill:none;stroke:{C_VAPOUR};stroke-width:4;stroke-linecap:round;opacity:.75}}
.num{{fill:#fbfcfb;font:700 23px "Helvetica Neue",Arial,sans-serif;text-anchor:middle}}
</style>
<defs>
<marker id="tip" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="3.6" markerHeight="3.6" orient="auto"><path d="M0 0L10 5L0 10z" fill="{C_RAY}"/></marker>
<marker id="vtip" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="3.4" markerHeight="3.4" orient="auto"><path d="M0 0L10 5L0 10z" fill="{C_VAPOUR}"/></marker>
</defs>
{chr(10).join(parts)}
</svg>
"""


def main() -> None:
    for name, with_tree in (
        ("tree-cooling-sun.svg", False),
        ("tree-cooling-shade.svg", True),
    ):
        (OUT / name).write_text(picture(with_tree))
        print("wrote", name)


if __name__ == "__main__":
    main()
