"""Solar position (NOAA spreadsheet algorithm), mirrored in app/src/lib/sun.ts.

Accurate to a fraction of a degree, which is far below the uncertainty of the tree crowns.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta, timezone


def _julian_day(dt: datetime) -> float:
    dt = dt.astimezone(UTC)
    return dt.timestamp() / 86400.0 + 2440587.5


def solar_position(lat: float, lon: float, dt: datetime) -> tuple[float, float]:
    """Return (elevation_deg, azimuth_deg clockwise from north) for an aware datetime."""
    jd = _julian_day(dt)
    jc = (jd - 2451545.0) / 36525.0
    l0 = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360
    m = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
    e = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
    mr = math.radians(m)
    c = (
        math.sin(mr) * (1.914602 - jc * (0.004817 + 0.000014 * jc))
        + math.sin(2 * mr) * (0.019993 - 0.000101 * jc)
        + math.sin(3 * mr) * 0.000289
    )
    true_long = l0 + c
    omega = math.radians(125.04 - 1934.136 * jc)
    app_long = true_long - 0.00569 - 0.00478 * math.sin(omega)
    mean_obliq = 23 + (26 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60) / 60
    obliq = math.radians(mean_obliq + 0.00256 * math.cos(omega))
    decl = math.asin(math.sin(obliq) * math.sin(math.radians(app_long)))
    y = math.tan(obliq / 2) ** 2
    l0r = math.radians(l0)
    eq_time = 4 * math.degrees(
        y * math.sin(2 * l0r)
        - 2 * e * math.sin(mr)
        + 4 * e * y * math.sin(mr) * math.cos(2 * l0r)
        - 0.5 * y * y * math.sin(4 * l0r)
        - 1.25 * e * e * math.sin(2 * mr)
    )
    utc = dt.astimezone(UTC)
    minutes = utc.hour * 60 + utc.minute + utc.second / 60
    tst = (minutes + eq_time + 4 * lon) % 1440
    ha = tst / 4 - 180
    latr, har = math.radians(lat), math.radians(ha)
    cos_zen = math.sin(latr) * math.sin(decl) + math.cos(latr) * math.cos(decl) * math.cos(har)
    zen = math.acos(max(-1.0, min(1.0, cos_zen)))
    elev = 90 - math.degrees(zen)
    denom = math.cos(latr) * math.sin(zen)
    if abs(denom) < 1e-9:
        az = 180.0
    else:
        cos_az = (math.sin(latr) * math.cos(zen) - math.sin(decl)) / denom
        acos_az = math.degrees(math.acos(max(-1.0, min(1.0, cos_az))))
        az = (acos_az + 180) % 360 if ha > 0 else (540 - acos_az) % 360
    return elev, az


def design_day_positions(cfg: dict, lat: float, lon: float) -> list[dict]:
    """Sun at each configured hour of the design day (local clock time)."""
    day = datetime.fromisoformat(cfg["designDay"]["date"])
    tz = timezone(timedelta(hours=cfg["designDay"]["utcOffsetHours"]))
    out = []
    for h in cfg["hours"]:
        dt = day.replace(hour=h, tzinfo=tz)
        elev, az = solar_position(lat, lon, dt)
        out.append({"hour": h, "elevation": elev, "azimuth": az})
    return out
