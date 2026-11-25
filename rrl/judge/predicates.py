"""Each predicate yields one boolean per recorded frame, in simulation order."""

from collections.abc import Iterator
from decimal import Decimal
from math import cos, dist, hypot, radians, sqrt
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rrl.task import Task
    from rrl.trace import Trace


def world_half_extents(quat: list[float], half: list[float], shape: str = "box") -> tuple[float, ...]:
    """Half width of the object's envelope on each world axis.

    box: an oriented box, abs(R) * half. cylinder: radius half[0], half-height half[2], axis = the
    body's +Z; its extent on world axis i is r*sqrt(1 - a_i^2) + h*|a_i| for axis direction a, so a
    bottle turned about its own axis keeps its true width.
    """
    norm = hypot(*quat)
    w, x, y, z = (v / norm for v in quat)
    rotation = (
        (1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
        (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
        (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)),
    )
    if shape == "cylinder":
        r, h = half[0], half[2]
        return tuple(r*sqrt(max(0., 1 - row[2]*row[2])) + h*abs(row[2]) for row in rotation)
    return tuple(sum(abs(a)*b for a, b in zip(row, half)) for row in rotation)


def inside_region(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    obj, region = p["object"], task.regions[p["region"]]
    for frame in trace.frames:
        body = frame["objects"][obj]
        half = world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))
        # Allow one picometre of numerical error at a closed box boundary.
        yield all(lo + p["margin"] - 1e-12 <= c - h and c + h <= hi - p["margin"] + 1e-12
                  for lo, hi, c, h in zip(region["min"], region["max"], body["pos"], half))


def supported_by(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    obj, surface = p["object"], p["surface"]
    lo, hi = (task.regions[surface][k] for k in ("min", "max"))
    for frame in trace.frames:
        touching = any(set(pair) == {obj, surface} for pair in frame["contacts"])
        body = frame["objects"][obj]
        pos = body["pos"]
        half = world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))
        overlaps = all(pos[j] + half[j] >= lo[j] and pos[j] - half[j] <= hi[j] for j in (0, 1))
        yield touching and pos[2] > hi[2] and overlaps


def not_held(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    return (p["object"] not in frame["holding"] for frame in trace.frames)


def at_rest(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    return (hypot(*f["objects"][p["object"]]["lin_vel"]) < p["max_speed"] for f in trace.frames)


def placed_in_order(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """Record the first settled placement of each assigned object on its support."""
    objects = set(p["objects"])
    order = p["surfaces"]
    expected = dict(zip(order, p["objects"], strict=True))
    grasped = set()
    seen = set()
    invalid = False
    for frame in trace.frames:
        grasped.update(frame["holding"])
        new = set()
        for first, second in frame["contacts"]:
            obj, surface = (first, second) if first in objects else (second, first)
            if expected.get(surface) != obj or obj not in grasped or obj in frame["holding"] or surface in seen:
                continue
            bounds = task.regions[surface]
            body = frame["objects"][obj]
            x, y, z = body["pos"]
            _, qx, qy, _ = body["quat"]
            if hypot(*body["lin_vel"]) > .02 or 1-2*(qx*qx+qy*qy) < cos(radians(8)):
                continue
            if not (bounds["min"][0] <= x <= bounds["max"][0]
                    and bounds["min"][1] <= y <= bounds["max"][1] and z > bounds["max"][2]):
                continue
            new.add(surface)
        if new:
            invalid |= new != {order[len(seen)]}
            seen.update(new)
        yield not invalid and len(seen) == len(order)


def was_grasped(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    grasped = False
    for frame in trace.frames:
        grasped |= p["object"] in frame["holding"]
        yield grasped


# Contact between the jaws and a carried object chatters for a physics step or two when it brushes
# something. A grasp only ends once the object has been free for this long; shorter gaps are the
# same grasp. Causal (no look-ahead), so live and offline scoring agree frame by frame.
GRIP_GAP_S = 0.1


def _grasps(trace: "Trace", obj: str) -> Iterator[tuple[bool, dict | None]]:
    """Debounced grasp state per frame, and on the frame a grasp ends, the frame where the object
    was physically let go (its position decides where it was delivered)."""
    held = False
    gap_start = None
    for frame in trace.frames:
        if obj in frame["holding"]:
            held, gap_start = True, None
            yield True, None
        elif held:
            gap_start = gap_start or frame
            if frame["sim_time"] - gap_start["sim_time"] >= GRIP_GAP_S - 1e-9:
                held = False
                yield False, gap_start
            else:
                yield True, None
        else:
            yield False, None


def _grip(trace: "Trace", p: dict) -> Iterator[tuple[bool, bool, dict | None]]:
    """Track lift within each grasp, resetting its height reference on regrasp."""
    obj = p["object"]
    min_lift = Decimal(str(p["min_lift"]))
    held = lifted = False
    previous_z = Decimal(0)
    for i, (frame, (holding, let_go)) in enumerate(zip(trace.frames, _grasps(trace, obj))):
        z = Decimal(str(frame["objects"][obj]["pos"][2]))
        if holding:
            if not held:
                threshold = (previous_z if i else z) + min_lift
                lifted = False
            lifted |= z >= threshold
        yield holding, lifted, let_go
        held, previous_z = holding, z


def was_lifted(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    ever = False
    for _, lifted, _ in _grip(trace, p):
        ever |= lifted
        yield ever


def was_carried_into(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    obj, region = p["object"], task.regions[p["region"]]
    lo, hi = region["min"], region["max"]
    delivered = carried = False
    for holding, lifted, let_go in _grip(trace, p):
        carried = lifted if holding else carried
        if let_go is not None and carried:
            # Where the object was when the jaws let go, not where it flew to afterwards.
            x, y, z = let_go["objects"][obj]["pos"]
            delivered |= lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] and z >= lo[2]
        yield delivered


SET_DOWN_LIFT_M = 0.01        # the grasp ending in the release must itself have lifted the object
SET_DOWN_TILT_DEG = 10.       # tilt allowed at the moment of release


def was_set_down(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """The object's most recent release was a set-down over the region: at the moment the jaws let
    go, its whole footprint was inside the region, its lowest point at most max_gap above the region
    floor, it was nearly level, and the grasp that ended there had carried it (lifted it at least
    1 cm). A drop from height, a tilted release that rights itself later, a release with the object
    overhanging the region, or a lifted release elsewhere followed by a low regrasp-and-release do
    not count (judge 2.4.0, from Codex review C1-02)."""
    obj, region = p["object"], task.regions[p["region"]]
    lo, hi = region["min"], region["max"]
    level = cos(radians(SET_DOWN_TILT_DEG))
    set_down = False
    for _, carried, let_go in _grip(trace, {"object": obj, "min_lift": SET_DOWN_LIFT_M}):
        if let_go is not None:
            body = let_go["objects"][obj]
            pos = body["pos"]
            half = world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))
            inside = all(lo[j] - 1e-12 <= pos[j] - half[j] and pos[j] + half[j] <= hi[j] + 1e-12 for j in (0, 1))
            w, x, y, z = (v / hypot(*body["quat"]) for v in body["quat"])
            upright_enough = 1 - 2*(x*x + y*y) >= level - 1e-12
            low = pos[2] - half[2] <= lo[2] + p["max_gap"] + 1e-12
            set_down = carried and inside and upright_enough and low
        yield set_down


def lifted_by_hands(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """Becomes true once the object, held by at least `hands` arms at the same time, is min_lift above
    where it was when that multi-hand hold began (e.g. a tote lifted with both hands)."""
    obj, need, lift = p["object"], int(p["hands"]), p["min_lift"]
    start, last_full = None, None
    done = False
    for frame in trace.frames:
        arms = frame.get("holding_by", {}).get(obj, [])
        z = frame["objects"][obj]["pos"][2]
        t = frame["sim_time"]
        if len(arms) >= need:
            start = z if start is None else start
            last_full = t
            done |= z >= start + lift - 1e-12
        elif start is not None and t - last_full >= GRIP_GAP_S:
            # Same 0.1 s debounce as a single grasp: one frame with a hand chattering off the rim must
            # not restart the lift (judge 2.6.1, independent review).
            start = None
        yield done


def upright(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """The object's own +Z axis stays within max_tilt_deg of world +Z (bottles, cans, cups)."""
    limit = cos(radians(p["max_tilt_deg"]))
    for frame in trace.frames:
        quat = frame["objects"][p["object"]]["quat"]
        norm = hypot(*quat)
        w, x, y, z = (v / norm for v in quat)
        # World-z component of the body's local z axis: row 3, column 3 of the rotation matrix.
        yield 1 - 2*(x*x + y*y) >= limit - 1e-12


def kept_near(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """Each listed object stays within max_displacement of where it started (a looser bound for
    objects that legitimately shift a little, e.g. a gravity-lane queue that compacts)."""
    objects = [task.target if name == "$target" else name for name in p["objects"]]
    origin = {k: trace.frames[0]["objects"][k]["pos"] for k in objects} if trace.frames else {}
    kept = True
    for frame in trace.frames:
        kept &= all(dist(pos, frame["objects"][obj]["pos"]) < p["max_displacement"] for obj, pos in origin.items())
        yield kept


def near_start(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """Each listed object is (now) within max_displacement of where it started. Not latched: an object
    moved out of the way and put back counts once it is back (e.g. "put the front box back")."""
    objects = [task.target if name == "$target" else name for name in p["objects"]]
    origin = {k: trace.frames[0]["objects"][k]["pos"] for k in objects} if trace.frames else {}
    for frame in trace.frames:
        yield all(dist(pos, frame["objects"][obj]["pos"]) < p["max_displacement"] for obj, pos in origin.items())


def never_held(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """None of the listed objects has been held (both jaws of one hand) at any time so far. Latched
    false: lifting a protected item and putting it back within the displacement tolerance must not
    count as leaving it alone (judge 2.5.0, Codex review C5-2)."""
    objects = [task.target if name == "$target" else name for name in p["objects"]]
    ok = True
    for frame in trace.frames:
        ok &= not any(obj in frame["holding"] for obj in objects)
        yield ok


def never_touched(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """The object has touched none of `by` so far (latched). `by` lists other task objects and/or
    "robot" (any robot body; needs the recorder's touched_by_robot, traces since judge 2.6.0).
    "Don't touch the waiting tote" was only a 2 cm displacement limit before (Codex review C6-01)."""
    obj = task.target if p["object"] == "$target" else p["object"]
    others = {task.target if name == "$target" else name for name in p["by"]}
    robot = "robot" in others
    others.discard("robot")
    ok = True
    for frame in trace.frames:
        if robot and "touched_by_robot" not in frame:
            # Fail loudly rather than read a trace without the field as "never touched" (independent
            # review): such traces predate judge 2.6.0's recorder.
            raise ValueError("never_touched(by robot) needs touched_by_robot in every frame (recorder >= judge 2.6.0)")
        hit = any(obj in pair and (set(pair) - {obj}) & others for pair in frame["contacts"])
        hit |= robot and obj in frame["touched_by_robot"]
        ok &= not hit
        yield ok


def max_rise(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """The object has never been more than `limit` metres above its start height (latched): it was
    pushed or slid, not lifted and carried (Codex review C6-02)."""
    obj = task.target if p["object"] == "$target" else p["object"]
    z0 = trace.frames[0]["objects"][obj]["pos"][2] if trace.frames else 0.
    ok = True
    for frame in trace.frames:
        ok &= frame["objects"][obj]["pos"][2] <= z0 + p["limit"] + 1e-12
        yield ok


def _yaw(quat: list[float]) -> float:
    from math import atan2
    norm = hypot(*quat)          # traces allow 1e-6 norm error; unnormalised it could flip a boundary
    w, x, y, z = (v / norm for v in quat)
    return atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def yaw_near_start(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """The object's heading is (now) within max_deg of its starting heading. Not latched."""
    from math import degrees, pi
    obj = task.target if p["object"] == "$target" else p["object"]
    start = _yaw(trace.frames[0]["objects"][obj]["quat"]) if trace.frames else 0.
    for frame in trace.frames:
        turn = (_yaw(frame["objects"][obj]["quat"]) - start + pi) % (2 * pi) - pi
        yield abs(degrees(turn)) <= p["max_deg"] + 1e-9


def in_region_at_grasp(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """`object` was already wholly inside `region` at the first moment `grasped` was held, i.e. the
    way was cleared before the work item was picked up (latched at that moment; false before it and
    if it never happens). Codex review C6-02: the blocker could be cleared after the fact."""
    obj = task.target if p["object"] == "$target" else p["object"]
    grasped = task.target if p["grasped"] == "$target" else p["grasped"]
    inside = inside_region(trace, task, {"object": obj, "region": p["region"], "margin": 0})
    decided = None
    for frame, now in zip(trace.frames, inside):
        if decided is None and grasped in frame["holding"]:
            decided = now
        yield bool(decided)


def moved_at_grasp(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """`object` was already at least min_displacement from its start at the first moment `grasped`
    was held: it was moved out of the way first (latched at that moment; false before it and if it
    never happens). Codex review C7-01: a hand reaching over the blocker left it in place and passed."""
    obj = task.target if p["object"] == "$target" else p["object"]
    grasped = task.target if p["grasped"] == "$target" else p["grasped"]
    start = trace.frames[0]["objects"][obj]["pos"] if trace.frames else None
    decided = None
    for frame in trace.frames:
        if decided is None and grasped in frame["holding"]:
            decided = dist(start, frame["objects"][obj]["pos"]) >= p["min_displacement"]
        yield bool(decided)


def stays_once_placed(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """Once `object` has been let go wholly inside `region`, it is never taken out again: latched false
    at any later frame where it is held while not wholly inside the region (true while it has not been
    placed yet). Taking a cleared item back out and putting it in again counted as done (parcel L4
    review). Leaving the region while NOT held (a few mm of settling wobble past a wall) does not count:
    the first, stricter version failed the reference (p1b3 table_02)."""
    obj = task.target if p["object"] == "$target" else p["object"]
    inside = inside_region(trace, task, {"object": obj, "region": p["region"], "margin": 0})
    placed, ok = False, True
    for frame, now in zip(trace.frames, inside):
        if placed and not now and obj in frame["holding"]:
            ok = False
        placed |= now and obj not in frame["holding"]
        yield ok


def undisturbed_except(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    """Every object except the listed ones (the work items of a multi-item task) stays put."""
    movable = {task.target if name == "$target" else name for name in p["movable"]}
    origin = {k: v["pos"] for k, v in trace.frames[0]["objects"].items() if k not in movable}
    undisturbed = True
    for frame in trace.frames:
        undisturbed &= all(dist(pos, frame["objects"][obj]["pos"]) < p["max_displacement"]
                           for obj, pos in origin.items())
        yield undisturbed


def others_undisturbed(trace: "Trace", task: "Task", p: dict) -> Iterator[bool]:
    origin = {k: v["pos"] for k, v in trace.frames[0]["objects"].items() if k != task.target}
    undisturbed = True
    for frame in trace.frames:
        undisturbed &= all(dist(pos, frame["objects"][obj]["pos"]) < p["max_displacement"]
                           for obj, pos in origin.items())
        yield undisturbed


# Parameter names are also used to validate YAML and offline overrides.
PREDICATES = {
    "placed_in_order": (placed_in_order, ("objects", "surfaces")),
    "inside_region": (inside_region, ("object", "region", "margin")),
    "supported_by": (supported_by, ("object", "surface")),
    "not_held": (not_held, ("object",)),
    "at_rest": (at_rest, ("object", "max_speed")),
    "was_grasped": (was_grasped, ("object",)),
    "was_lifted": (was_lifted, ("object", "min_lift")),
    "was_carried_into": (was_carried_into, ("object", "region", "min_lift")),
    "others_undisturbed": (others_undisturbed, ("max_displacement",)),
    "undisturbed_except": (undisturbed_except, ("max_displacement", "movable")),
    "kept_near": (kept_near, ("max_displacement", "objects")),
    "upright": (upright, ("object", "max_tilt_deg")),
    "was_set_down": (was_set_down, ("object", "region", "max_gap")),
    "lifted_by_hands": (lifted_by_hands, ("object", "hands", "min_lift")),
    "near_start": (near_start, ("objects", "max_displacement")),
    "never_held": (never_held, ("objects",)),
    "never_touched": (never_touched, ("object", "by")),
    "max_rise": (max_rise, ("object", "limit")),
    "yaw_near_start": (yaw_near_start, ("object", "max_deg")),
    "in_region_at_grasp": (in_region_at_grasp, ("object", "region", "grasped")),
    "moved_at_grasp": (moved_at_grasp, ("object", "min_displacement", "grasped")),
    "stays_once_placed": (stays_once_placed, ("object", "region")),
}
