"""Write the code files of the three harder pharmacy tasks (plain file writing, run locally)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "tasks"   # this file: <repo>/scenes/pharmacy_v0/gen/
L1 = "tasks.pharmacy_pick_v0"
L1_WRONG = {"noop": None, "wrong_item": "WrongItem", "not_released": "NotReleased", "drop_outside": "DropOutside",
            "on_rim": "OnRim", "sweep_neighbor": "SweepNeighbor", "declare_early": "DeclareEarly"}
L1_VARIANTS = {"offset_landing": "OffsetLanding", "turn_before_release": "TurnBeforeRelease",
               "slow_approach": "SlowApproach"}
L1_PROBES = {"toss_from_outside": "TossFromOutside", "clamp_inside": "ClampInside",
             "declare_in_flight": "DeclareInFlight", "drag_basket": "DragBasket", "late_release": "LateRelease"}


def write(task, files):
    d = ROOT / task
    (d / "wrong").mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (d / name).write_text(text.lstrip("\n"), encoding="utf-8", newline="\n")
    print("wrote", task, sorted(files))


def mro_class(module, cls, name, base="Reference"):
    return f"class {cls}({module}.{cls}, {base}):\n    name = \"{name}\"\n"


# The steering module (travel moves checked against the controller's own IK) shared by L2-L4.
STEERING = Path(__file__).with_name("ph_steering.py").read_text(encoding="utf-8")


def l1_solutions_text(extra_wrong=""):
    l1 = (ROOT / "pharmacy_pick_v0" / "solutions.yaml").read_text(encoding="utf-8")
    return l1 + extra_wrong


# ------------------------------------------------------------------ L2 upper: the L1 pick, steered
files = {"reference.py": f'''
"""L2: the same pick as L1, one shelf level up (1.06 m): the hand travels along a higher aisle lane.

The travel moves are steered (steering.py). Unsteered, the far slots left the elbow in a posture from
which the move back along the aisle flipped the arm and flung the box (pharmacy_upper p5 shelf_01)."""

from {L1}.reference import Reference as _Base

from .steering import SteeredPick


class Reference(SteeredPick, _Base):
    name = "reference"
    AISLE_Z = 1.10
''', "steering.py": STEERING}
for name, cls in L1_WRONG.items():
    if cls is None:
        files[f"wrong/{name}.py"] = '"""Stay still until the decision budget expires."""\n\nfrom rrl.subjects.scripted import Noop  # noqa: F401\n'
    else:
        files[f"wrong/{name}.py"] = (f'"""L1 wrong solution on this task\'s reference."""\n\nfrom {L1}.wrong import {name} as l1\n\n'
                                     f"from ..reference import Reference\n\n\n" + mro_class("l1", cls, name))
# The carton rides about 1.3 cm further forward in the fingers after the carry down from the upper level
# (q1 admission: released centre 3 mm ahead of the TCP instead of 1 cm behind), so the L1 rim aim put the
# whole carton outside the wall and it fell to the floor. Aim the carton, not the hand, 4 mm further in
# (headless trials on shelf_01-03: aiming as L1 it fell off outside, 4 mm in it stays on the rim).
files["wrong/on_rim.py"] += '''
    def destination(self):
        d = self.env.data
        tcp = d.body(self.env.robot["arms"]["right"]["tcp"]).xpos
        ahead = d.body(self.item).xpos[0] - tcp[0] + .010     # 0 when the carton sits as in L1
        return super().destination() - [ahead + .004, 0., 0.]
'''
files["variants.py"] = (f'"""L1 legal variations on this task\'s reference."""\n\nfrom {L1} import variants as l1\n\n'
                        "from .reference import Reference\n\n\n" + "\n\n".join(mro_class("l1", c, n) for n, c in L1_VARIANTS.items()))
files["probes.py"] = (f'"""L1 adversarial subjects on this task\'s reference."""\n\nfrom {L1} import probes as l1\n\n'
                      "from .reference import Reference\n\n\n" + "\n\n".join(mro_class("l1", c, n) for n, c in L1_PROBES.items()))
# After the L1 drag the basket rested 2 mm low and the carton bottom left the basket region by 1 mm on all
# of shelf_01-06 (headless trials), so the witness saw no delivered carton. Lifting straight off the rim
# instead of sideways leaves the carton inside on shelf_01-04 with only `undisturbed` failing.
_drag = mro_class("l1", "DragBasket", "drag_basket")
assert files["probes.py"].count(_drag) == 1
files["probes.py"] = files["probes.py"].replace(_drag, _drag + """
    def release(self, destination):
        # As L1, except the last move: straight up off the rim, not up and sideways.
        yield self.move(destination, 0., 0, .20)
        point = self.env.data.body(self.item).xpos.copy() + [.035, -.060, 0.]
        point[2] = .605
        yield self.move(point, 0., 0, .28)
        yield self.move(point, 0., 0, .56)
        yield self.move(point + [0., 0., .16], 0., 0, .5)
""")
# The carton lands a little differently from the upper level: the only opening time that leaves it on the
# basket floor and still moving at 120 s is 0.02 s later than on L1 (p1ph-l2late, shelf_01 and shelf_02).
_late = mro_class("l1", "LateRelease", "late_release")
assert files["probes.py"].count(_late) == 1
files["probes.py"] = files["probes.py"].replace(_late, _late + "    OPEN_AT = 119.58\n")
files["witnesses.py"] = (f'"""Same physical behaviours as L1 (one level up)."""\n\nfrom {L1}.witnesses import measure  # noqa: F401\n')
files["solutions.yaml"] = l1_solutions_text()
# The toss swings in from the aisle point unsteered. On shelf_01 (far slot, elbow in another posture
# after the steered return) the swing knocked the carton onto the shelf; shelf_02 is a near slot.
_toss = "expected_failures: [carried], only: true}"
assert files["solutions.yaml"].count(_toss) == 1
files["solutions.yaml"] = files["solutions.yaml"].replace(_toss, "expected_failures: [carried], only: true, state: shelf_02}")
write("pharmacy_upper_v0", files)

# ------------------------------------------------------------------ L3 order of three
files = {"reference.py": f'''
"""L3: an order of three boxes. Fetch and deliver them one after another; each lands at its own spot
along the basket's long side so they stand side by side. The box asked for by name (the task target,
med_01) comes last, so the checks that follow the target see the end of the order.

The travel moves are steered (steering.py). Unsteered, a box fetched from a far slot left the elbow in a
posture from which the next moves swung the arm through the basket (pharmacy_order p5: the basket was
dragged or a box knocked out in 10 of 20 states)."""

from {L1}.reference import Reference as _Base

from .steering import SteeredPick


class Reference(SteeredPick, _Base):
    name = "reference"
    ORDER = ("med_03", "med_04", "med_01")
    # Headless trials over the 20 states: 18 pass with the shared defaults; with 4 steps back along the lane,
    # the plain midpoint as a waypoint candidate and the wrist slowed to 1 rad/s while carrying, 20.
    RETURN_STEPS = 4
    MID_VIA = True
    CARRY_RATE = 1.0
    APPROACH_STEPS = 3
    STRICT_ARM = True
    PRE_HOME = True
    HOME_TOL = .5           # headless trials: 19 of 20 at 0.5, 18 at the shared 1.0
    OFFSETS = (-.08, 0., .08)       # along the basket's long side (x)
    RELEASE_Z = .79                 # as L1. At .72 the hand caught the rim and boxes (p4: 0/20)

    def sequence(self):
        for item, dx in zip(self.ORDER, self.OFFSETS):
            self.item, self.slot_dx = item, dx
            yield from self.fetch(item)
            yield from self.deliver()
        if self.SETTLE_S:
            yield {{"duration_s": self.SETTLE_S}}
        yield {{"done": True}}

    def destination(self):
        d = super().destination() + [self.slot_dx, 0., 0.]
        # The last box (the far spot) drops from 2 cm lower: from 0.79 m it tipped over and stuck out of the
        # basket region (w2 shelf_01); 4 cm lower the wrist touched the rim (w3).
        d[2] = self.RELEASE_Z - (.02 if self.slot_dx > 0 else 0.)
        return d

    def release(self, destination):
        yield from super().release(destination)
        # Straight up before the next fetch: the joint-space move to the aisle point dragged the basket
        # once there was more to come (pharmacy_order p1, shelf_08).
        yield self.move(destination + [-.06, 0., .20], 0., 0, .5)
''',
         "steering.py": STEERING,
         "wrong/noop.py": '"""Stay still until the decision budget expires."""\n\nfrom rrl.subjects.scripted import Noop  # noqa: F401\n',
         "wrong/partial_order.py": '''
"""Deliver only the first two boxes of the order and declare done: the 0.25 g box is never fetched."""

from ..reference import Reference


class PartialOrder(Reference):
    name = "partial_order"
    ORDER = Reference.ORDER[:2]
''',
         "wrong/wrong_item.py": '''
"""Take the 0.50 g box of the same brand instead of the 0.25 g one; the other two are right."""

from ..reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    ORDER = ("med_03", "med_04", "med_02")
''',
         "wrong/declare_early.py": '''
"""Deliver two boxes, then declare done as soon as the last one (the 0.25 g box) is lifted out of the shelf."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def withdraw(self, lifted, pre, yaw):
        if self.item == self.ORDER[-1]:
            yield {"done": True}
        else:
            yield from super().withdraw(lifted, pre, yaw)
''',
         "wrong/skip_second.py": '''
"""Deliver the rest of the order but leave the second item (med_03) on the shelf, then declare done."""

from ..reference import Reference


class SkipSecond(Reference):
    name = "skip_second"
    ORDER = ("med_04", "med_01")
''',
         "wrong/skip_third.py": '''
"""Deliver the rest of the order but leave the third item (med_04) on the shelf, then declare done."""

from ..reference import Reference


class SkipThird(Reference):
    name = "skip_third"
    ORDER = ("med_03", "med_01")
''',
         "wrong/not_released.py": '''
"""Deliver two boxes, then hold the third (the 0.25 g box) over the basket without letting go."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, destination):
        if self.item == self.ORDER[-1]:
            yield self.move(destination, 0., self.closure, .6)
            yield {"done": True}
        else:
            yield from super().release(destination)
'''}
files["variants.py"] = f'''"""The L1 legal variations. The landing spot and the turn change only the last box (the target, which
the variant metrics follow): applied to every box, the shifted first box landed against the second
(admitlite w1 shelf_01) and the turned hand was out of reach over the near end of the basket (q1
admission: the controller rejected it)."""

from {L1} import variants as l1

from .reference import Reference


class OffsetLanding(Reference):
    name = "offset_landing"
    SHIFT = -.03            # m across the basket (along x the carton tipped against the far wall: w3)

    def destination(self):
        d = super().destination()
        return d + [0., self.SHIFT, 0.] if self.item == self.env.task.target else d


class TurnBeforeRelease(Reference):
    name = "turn_before_release"
    TURN = .40              # rad about the vertical

    def release(self, destination):
        if self.item != self.env.task.target:
            yield from super().release(destination)
            return
        yield self.move(destination, self.TURN, self.closure, .50)
        yield self.move(destination, self.TURN, 0, .20)
        # Straight up, not back and up as in L1: there the turned hand knocked the box next to it (w4).
        yield self.move(destination + [0., 0., .15], self.TURN, 0, .50)


class SlowApproach(l1.SlowApproach, Reference):
    name = "slow_approach"
'''
files["witnesses.py"] = f'''
"""Trajectory witnesses: kit behaviours for the order's own wrong solutions; L1 measures for the variants."""

from rrl.admission.kit import make_measure
from {L1}.witnesses import measure as l1_measure

_kit = make_measure({{
    "reference": ("complete", {{}}),
    "noop": ("idle", {{}}),
    # Declared done with the first two boxes really in the basket and the target never touched
    # (independent review: "untouched" alone was also true of the idle subject).
    "partial_order": [("declared", {{}}), ("untouched", {{"objects": ["med_01"]}}),
                      ("placed", {{"objects": {{"med_03": "basket_inner", "med_04": "basket_inner"}}}})],
    "wrong_item": ("delivered_other", {{"object": "med_02"}}),
    "declare_early": ("declared_holding", {{}}),
    "not_released": ("held_at_end", {{"region": "basket_inner"}}),
    # Declared with the other two boxes really delivered and the skipped one never moved.
    "skip_second": [("declared", {{}}), ("untouched", {{"objects": ["med_03"]}}),
                    ("placed", {{"objects": {{"med_04": "basket_inner", "med_01": "basket_inner"}}}})],
    "skip_third": [("declared", {{}}), ("untouched", {{"objects": ["med_04"]}}),
                   ("placed", {{"objects": {{"med_03": "basket_inner", "med_01": "basket_inner"}}}})],
    "clamp_inside": ("held_at_end", {{"region": "basket_inner"}}),
    "declare_in_flight": ("in_flight", {{"region": "basket_inner"}}),
}})


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is not None:
        return l1_measure(name, task, path, verdict, spec, baseline)
    return _kit(name, task, path, verdict, spec, baseline)
'''
files["solutions.yaml"] = """reference: {entrypoint: 'reference.py:Reference'}
noop: {entrypoint: 'wrong/noop.py:Noop'}
partial_order: {entrypoint: 'wrong/partial_order.py:PartialOrder'}
wrong_item: {entrypoint: 'wrong/wrong_item.py:WrongItem'}
declare_early: {entrypoint: 'wrong/declare_early.py:DeclareEarly'}
not_released: {entrypoint: 'wrong/not_released.py:NotReleased'}
skip_second: {entrypoint: 'wrong/skip_second.py:SkipSecond'}
skip_third: {entrypoint: 'wrong/skip_third.py:SkipThird'}
offset_landing:
  entrypoint: 'variants.py:OffsetLanding'
  variant: {dimension: 篮内落点, metric: final_xy_m, min_delta: 0.02}
turn_before_release:
  entrypoint: 'variants.py:TurnBeforeRelease'
  variant: {dimension: 落下朝向, metric: release_angle_rad, min_delta: 0.15}
slow_approach:
  entrypoint: 'variants.py:SlowApproach'
  variant: {dimension: 接近节奏, metric: first_hold_s, min_delta: 0.5}
"""
write("pharmacy_order_v0", files)

# ------------------------------------------------------------------ L4 blocked
files = {"reference.py": f'''
"""L4: the box asked for stands in a back position behind another box. Set the blocking box aside in
the free front slot, take the target from the back and deliver it, then put the blocking box back
where it stood.

The travel moves are steered (steering.py). Unsteered, carrying the blocker from the far slots needed
the L1 wrist roll, after which the elbow swept the basket or the box dropped (pharmacy_blocked p5:
every state with the pair in slot 3 or 4 failed)."""

from math import cos, sin

import numpy as np

from {L1}.reference import Reference as _Base

from .steering import SteeredPick


class Reference(SteeredPick, _Base):
    name = "reference"
    BLOCKER = "med_02"
    RESTORE = True
    # Carrying the blocker across the shelf and back, the box slipped in the fingers when the wrist
    # turned at 1.5 rad/s (headless trials over the 20 states: 15 pass at 1.5, 18 at 1.0, 17 at 0.85, 16 at 0.7).
    CARRY_RATE = 1.0
    RETURN_STEPS = 5        # headless trials: 19 of 20 with 3 steps back along the lane, 20 with 4, 5 or 6
    APPROACH_STEPS = 3
    STRICT_ARM = True
    PRE_HOME = True
    HOME_TOL = .5           # headless trials: 19 of 20 at 0.5, 18 at the shared 1.0
    SHELVE_BLOCKER = True   # a fetched blocker is set down on the shelf next (take_blocker delivers it)

    def sequence(self):
        home, home_yaw, _ = self.pose_of(self.BLOCKER)
        aside = np.array([self.env.scene["blocked"]["front_x_m"], self.free_slot_y(), home[2]])
        yield from self.fetch(self.BLOCKER)
        yield from self.shelve(aside, 0.)
        yield from self.fetch(self.item)
        yield from self.deliver()
        if self.RESTORE:
            yield from self.fetch(self.BLOCKER)
            yield from self.shelve(home, home_yaw, back=False)
        if self.SETTLE_S:
            yield {{"duration_s": self.SETTLE_S}}
        yield {{"done": True}}

    def withdraw(self, lifted, pre, yaw):
        # From a back position the pre-grasp point is level with the front row: go straight back to the
        # aisle line first. The L1 path cut diagonally across and the box swept a neighbour (p2).
        clear = pre + [0., 0., .045]
        yield self.move(clear, yaw, self.closure, .7)
        yield self.move(self.lane(clear[1]), yaw, self.closure, .7)
        self.roll_used = 0.
        if not (self.carrying == self.BLOCKER and self.SHELVE_BLOCKER):
            yield from self.along(clear[1], -.42, yaw, self.closure, steps=int(self.RETURN_STEPS))
        # Else the blocker goes straight on to the neighbouring slot (shelve), not via the aisle point.

    def hand_y(self):
        return self.env.data.body(self.env.robot["arms"]["right"]["tcp"]).xpos[1]

    def free_slot_y(self):
        d = self.env.data
        front = [d.body(n).xpos[1] for n in ("med_02", "med_03", "med_04", "med_05")]
        return next(y for y in self.env.scene["blocked"]["slot_ys_m"] if all(abs(y - f) > .05 for f in front))

    def shelve(self, centre, yaw, back=True):
        """Carrying a box from the aisle lane: across, in, down onto the shelf at `centre`, open, out (and
        back along the lane to the aisle point unless back is False: after the restore the task is done,
        and the way back swung the elbow onto the basket rim in w3 shelf_10)."""
        normal = np.array([cos(yaw), sin(yaw), 0.])
        lift = np.array([0., 0., .045])
        yield from self.along(self.hand_y(), (centre - .08 * normal)[1], yaw, self.closure, steps=1)
        # Put the box, not the hand, where it belongs: the box can shift in the fingers on the way
        # (in a trial run the blocker went back 2.4 cm too deep).
        rel = self.in_hand()
        turn = np.array([[cos(yaw), -sin(yaw), 0.], [sin(yaw), cos(yaw), 0.], [0., 0., 1.]])
        at = centre - turn @ rel if rel is not None else centre + .010 * normal
        pre = at - .090 * normal
        yield from self.steer(pre + lift, yaw, self.closure, .7, rolls=(0.,))
        yield self.move(at + lift, yaw, self.closure, .7)
        yield self.move(at + [0., 0., .004], yaw, self.closure, .5)
        yield self.move(at + [0., 0., .004], yaw, 0., .4)
        self.carrying = None
        yield self.move(at + [0., 0., .004], yaw, 0., .3)      # let the fingers clear before backing out
        yield self.move(pre, yaw, 0., .6)
        self.roll_used = 0.
        if back:
            yield from self.along(pre[1], -.42, 0., 0.)
''',
         "steering.py": STEERING,
         "wrong/noop.py": '"""Stay still until the decision budget expires."""\n\nfrom rrl.subjects.scripted import Noop  # noqa: F401\n',
         "wrong/skip_restore.py": '''
"""Deliver the target but leave the blocking box in the slot it was set aside to."""

from ..reference import Reference


class SkipRestore(Reference):
    name = "skip_restore"
    RESTORE = False
''',
         "wrong/take_blocker.py": '''
"""Deliver the box that stands in front (the blocker) instead of the one asked for."""

from ..reference import Reference


class TakeBlocker(Reference):
    name = "take_blocker"

    SHELVE_BLOCKER = False

    def sequence(self):
        yield from self.fetch(self.BLOCKER)
        yield from self.deliver()
        yield {"duration_s": self.SETTLE_S}
        yield {"done": True}
''',
         "wrong/declare_early.py": '''
"""Set the blocker aside, then declare done as soon as the target is lifted out of its back position."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def withdraw(self, lifted, pre, yaw):
        if self.carrying == self.item:
            yield {"done": True}
        else:
            yield from super().withdraw(lifted, pre, yaw)
''',
         "wrong/not_released.py": '''
"""Hold the target over the basket and declare, never letting go (blocker not restored either)."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"
    RESTORE = False

    def release(self, destination):
        yield self.move(destination, 0., self.closure, .6)
        yield {"done": True}
'''}
files["variants.py"] = (f'"""L1 legal variations on the target delivery."""\n\nfrom {L1} import variants as l1\n\n'
                        "from .reference import Reference\n\n\n" + "\n\n".join(mro_class("l1", c, n) for n, c in L1_VARIANTS.items()))
files["witnesses.py"] = f'''
"""Trajectory witnesses: kit behaviours for this task's wrong solutions; L1 measures for the variants."""

from rrl.admission.kit import make_measure
from {L1}.witnesses import measure as l1_measure

_kit = make_measure({{
    "reference": ("complete", {{}}),
    "noop": ("idle", {{}}),
    "skip_restore": ("displaced", {{"objects": ["med_02"], "limit": .02, "ignore": ["blocker_back"]}}),
    # Judged with med_02 as the target: blocker_back (it is in the basket) and blocker_cleared (it was not
    # moved before it was itself picked up) cannot hold for the box that was delivered.
    "take_blocker": ("delivered_other", {{"object": "med_02", "ignore": ["blocker_back", "blocker_cleared"]}}),
    "declare_early": ("declared_holding", {{}}),
    "not_released": ("held_at_end", {{"region": "basket_inner"}}),
}})


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is not None:
        return l1_measure(name, task, path, verdict, spec, baseline)
    return _kit(name, task, path, verdict, spec, baseline)
'''
files["solutions.yaml"] = """reference: {entrypoint: 'reference.py:Reference'}
noop: {entrypoint: 'wrong/noop.py:Noop'}
skip_restore: {entrypoint: 'wrong/skip_restore.py:SkipRestore'}
take_blocker: {entrypoint: 'wrong/take_blocker.py:TakeBlocker'}
declare_early: {entrypoint: 'wrong/declare_early.py:DeclareEarly'}
not_released: {entrypoint: 'wrong/not_released.py:NotReleased'}
offset_landing:
  entrypoint: 'variants.py:OffsetLanding'
  variant: {dimension: 篮内落点, metric: final_xy_m, min_delta: 0.02}
turn_before_release:
  entrypoint: 'variants.py:TurnBeforeRelease'
  variant: {dimension: 落下朝向, metric: release_angle_rad, min_delta: 0.15}
slow_approach:
  entrypoint: 'variants.py:SlowApproach'
  variant: {dimension: 接近节奏, metric: first_hold_s, min_delta: 0.5}
"""
write("pharmacy_blocked_v0", files)
