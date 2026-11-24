from types import SimpleNamespace

from rrl.judge.predicates import GRIP_GAP_S, was_carried_into, was_lifted

REGION = {"min": [0.6, -0.2, 0.7], "max": [0.9, 0.2, 1.0]}
TASK = SimpleNamespace(regions={"zone": REGION})
P = {"object": "box", "region": "zone", "min_lift": 0.01}


def trace(points):
    """points: (time, x, z, held) with y = 0."""
    return SimpleNamespace(frames=[{"sim_time": t, "objects": {"box": {"pos": [x, 0.0, z]}},
                                    "holding": ["box"] if held else []} for t, x, z, held in points])


def test_short_contact_gap_does_not_restart_the_grasp():
    # Lifted 5 cm, then a 4 ms chatter high in the air, then carried and released inside the zone.
    pts = [(0.00, 0.3, 0.80, True), (0.10, 0.3, 0.85, True), (0.104, 0.3, 0.85, False),
           (0.108, 0.3, 0.85, True), (0.50, 0.75, 0.85, True), (0.60, 0.75, 0.80, False),
           (0.70, 0.75, 0.78, False), (0.80, 0.75, 0.78, False)]
    carried = list(was_carried_into(trace(pts), TASK, P))
    assert carried[-1] is True
    # Confirmed only after the jaws stay open for GRIP_GAP_S.
    assert carried[5] is False and carried[6] is (0.70 - 0.60 >= GRIP_GAP_S - 1e-9)
    assert list(was_lifted(trace(pts), TASK, P))[-1] is True


def test_long_gap_is_a_real_regrasp():
    # Dropped for 0.3 s onto a surface at 0.80, then regrasped there and never lifted again.
    pts = [(0.0, 0.3, 0.80, True), (0.1, 0.3, 0.85, True), (0.2, 0.3, 0.80, False), (0.5, 0.3, 0.80, False),
           (0.6, 0.75, 0.80, True), (0.7, 0.75, 0.80, True), (0.8, 0.75, 0.80, False), (1.0, 0.75, 0.80, False)]
    assert list(was_carried_into(trace(pts), TASK, P))[-1] is False


def test_release_position_is_where_the_jaws_let_go():
    # Let go outside the zone (x = 0.4); the box then flies into the zone. Not a delivery.
    pts = [(0.0, 0.3, 0.80, True), (0.1, 0.4, 0.86, True), (0.15, 0.4, 0.86, False),
           (0.2, 0.7, 0.82, False), (0.4, 0.75, 0.78, False), (0.6, 0.75, 0.78, False)]
    assert list(was_carried_into(trace(pts), TASK, P))[-1] is False
