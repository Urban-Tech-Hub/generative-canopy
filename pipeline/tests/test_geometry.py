import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from canopy_pipeline.grid import Grid, block_mean, gaussian_blur
from canopy_pipeline.shade.geometry import (
    Sun,
    building_shadow,
    crown_offsets,
    tree_log_transmittance,
)
from canopy_pipeline.sun import solar_position

SUN_VECTORS = Path(__file__).parent / "data" / "sun_vectors.json"


def test_sun_matches_landing_page():
    # landing-page mock-up: 4:00 PM, July 21, sun 47.2 degrees
    elev, az = solar_position(40.81, -73.89, datetime(2026, 7, 21, 16, tzinfo=timezone(timedelta(hours=-4))))
    assert abs(elev - 47.2) < 0.2
    assert 250 < az < 260  # west-southwest


def test_sun_vectors_shared_with_browser():
    for v in json.loads(SUN_VECTORS.read_text()):
        dt = datetime.fromisoformat(v["time"])
        elev, az = solar_position(v["lat"], v["lon"], dt)
        assert abs(elev - v["elevation"]) < 1e-6 and abs(az - v["azimuth"]) < 1e-6


def test_building_shadow_falls_away_from_sun():
    h = np.zeros((60, 60), np.float32)
    h[28:32, 28:32] = 20.0
    west_sun = Sun(elevation=45, azimuth=270)
    sh = building_shadow(h, 2.0, west_sun)
    east, west = sh[30, 33:45].sum(), sh[30, 15:27].sum()
    # 20 m tall at 45 degrees: 20 m (10 cells) of shadow, all east; the ray march measures from
    # cell centres, so the last cell can drop out
    assert east >= 8 and west == 0


def test_tree_shadow_ellipse_points_away_from_sun():
    south_sun = Sun(elevation=60, azimuth=180)
    dr, dc = crown_offsets(4.0, 12.0, south_sun, 2.0, 0.35)
    assert dr.mean() > 1.5  # shadow is north of the trunk (rows grow northwards)
    assert abs(dc.mean()) < 0.5


def test_overlapping_crowns_combine_multiplicatively():
    g = Grid(0, 0, 2.0, 40, 40)
    sun = Sun(80, 180)
    one = tree_log_transmittance(g, [40.0], [40.0], [4.0], [10.0], sun, 0.8, 0.35)
    two = tree_log_transmittance(g, [40.0, 40.0], [40.0, 40.0], [4.0, 4.0], [10.0, 10.0], sun, 0.8, 0.35)
    s1 = 1 - np.exp(one[1].max())
    s2 = 1 - np.exp(two[1].min())
    assert abs(s1 - 0.8) < 1e-6 and abs(s2 - 0.96) < 1e-6


def test_block_mean_and_blur():
    a = np.arange(100, dtype=np.float32).reshape(10, 10)
    assert block_mean(a, 5).shape == (2, 2)
    b = gaussian_blur(np.ones((20, 20), np.float32), 2)
    assert np.allclose(b, 1, atol=1e-5)
