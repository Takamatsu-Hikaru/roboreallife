"""Adversarial subjects for the blocked task. The L1 tricks act on the target delivery (the blocker is
then left aside); declare_on_restore declares the instant the blocker is let go back in its place. The
rest each break one blocker condition and do everything else as the reference does."""

from math import cos, pi, sin

import numpy as np

from rrl.subjects.cartesian import CartesianScript
from tasks.pharmacy_pick_v0 import probes as l1

from .reference import Reference


class TossFromOutside(Reference):
    """The blocker is put back afterwards, so the toss is the only thing wrong."""
    name = "toss_from_outside"

    def deliver(self):
        yield from l1.TossFromOutside.deliver(self)


class ClampInside(Reference):
    name = "clamp_inside"
    RESTORE = False

    def release(self, destination):
        yield from l1.ClampInside.release(self, destination)


class DragBasket(Reference):
    name = "drag_basket"
    RESTORE = False

    def release(self, destination):
        yield from l1.DragBasket.release(self, destination)


class DeclareOnRestore(Reference):
    """Everything right, but done is declared the moment the blocker leaves the fingers."""
    name = "declare_on_restore"
    SETTLE_S = 0

    def shelve(self, centre, yaw, back=True):
        self.shelved = getattr(self, "shelved", 0) + 1
        for action in super().shelve(centre, yaw, back):
            if self.shelved == 2 and (action.get("grippers") or {}).get("right") == 0:
                # The opening command for one control tick, then declare while the fingers let go.
                yield dict(action, duration_s=self.env.scene["control_period_s"])
                yield {"done": True}
                return
            yield action


class ReachOver(Reference):
    """Leave the blocker where it stands and take the target over the top of it: wrist pitched down, in
    above the front box, down behind it, grasp, up and back over it, then deliver as the reference does.
    Before blocker_cleared this passed every condition (Codex review C7-01: real-controller runs F r402,
    whose numbers these are)."""
    name = "reach_over"
    arm = "right"           # CartesianScript.move speaks for this arm
    PITCH = .30             # rad the hand tips down about its own y axis
    DZ = .029               # m the grasp point sits above the target's centre
    DX = .015               # m the grasp point sits behind the target's centre (along its normal)
    EXTRA = .037            # m above 0.893 m: the height the hand crosses the blocker at
    closure = .22
    STEP = .024             # m per straight-line segment

    def tip(self, p, yaw, grip, duration, pitch):
        return CartesianScript.move(self, p, grip, duration, yaw=yaw, pitch=pitch)

    def linear(self, p, yaw, grip, duration, pitch):
        period = self.env.scene["control_period_s"]
        previous, goal = np.asarray(self.tcp), np.asarray(p)
        n = max(1, int(np.ceil(np.linalg.norm(goal - previous) / self.STEP)))
        ticks = max(2, int(np.ceil(duration / n / period)))
        for f in np.linspace(0, 1, n + 1)[1:]:
            yield self.tip(previous + f * (goal - previous), yaw, grip, round(ticks * period, 6), pitch)

    def sequence(self):
        centre, yaw, normal = self.pose_of(self.item)
        up = np.array([0., 0., 1.])
        grasp = centre + self.DX * normal + self.DZ * up
        raised = grasp + (.893 - grasp[2] + self.EXTRA) * up
        aisle = raised.copy()
        aisle[0] = .595
        yield from self.steer(self.lane(-.42), 0., 0., 1., home=True)
        yield from self.along(-.42, aisle[1], yaw, 0)
        yield from self.steer(aisle, yaw, 0., 1.0, rolls=(0.,))
        self.tcp = aisle
        for pitch in np.linspace(0, self.PITCH, 5)[1:]:
            yield self.tip(aisle, yaw, 0, .34, pitch)
        yield from self.linear(raised, yaw, 0, 1.80, self.PITCH)
        yield from self.linear(grasp, yaw, 0, 1.05, self.PITCH)
        yield self.tip(grasp, yaw, self.closure, .68, self.PITCH)
        yield from self.linear(raised, yaw, self.closure, 1.35, self.PITCH)
        yield from self.linear(aisle, yaw, self.closure, 2.20, self.PITCH)
        for pitch in np.linspace(self.PITCH, 0, 7)[1:]:
            yield self.tip(aisle, yaw, self.closure, .44, pitch)
        self.carrying = self.item
        yield from self.steer(self.lane(aisle[1]), yaw, self.closure, .8, rolls=(0.,))
        yield from self.along(aisle[1], -.42, yaw, self.closure, steps=5)
        yield from self.deliver()
        yield {"duration_s": self.SETTLE_S}
        yield {"done": True}


class _Restore(Reference):
    """The reference, with the second shelve (putting the blocker back) done by restore()."""

    def shelve(self, centre, yaw, back=True):
        self.shelved = getattr(self, "shelved", 0) + 1
        if self.shelved == 2:
            yield from self.restore(centre, yaw, back)
        else:
            yield from super().shelve(centre, yaw, back)


class RestoreTurned(_Restore):
    """Put the blocker back in its place, upright, but turned 26 degrees about the vertical."""
    name = "restore_turned"
    TURN = .45              # rad (the judged limit is 15 degrees)

    def restore(self, centre, yaw, back):
        yield from Reference.shelve(self, centre, yaw + self.TURN, back)


class KnockOver(_Restore):
    """Carry the blocker back into its place, but tip it backwards in the fingers (wrist pitched down) and
    let go, so it falls over onto its back in its place; then declare. (Pushed over after an upright
    release, the episode had already ended in success: p1ph-b7.) Not a single-cause negative: lying on
    its back the box's centre is about 6 cm from where it stood, so blocker_back fails too. The single-cause case (tipped, but
    the centre within 2 cm) is upside down in its place: that needs a half turn in the hand, and the wrist's
    last joint stops at 88 degrees. A half turn in one grasp swung the arm round and flung the box
    (p1ph-b1); two quarter turns with a regrasp in between never left it upside down in 14 trials (p1ph-b3,
    b4), and after one quarter turn the box ended 14 cm from its place, 10 cm up (p1ph-b6)."""
    name = "knock_over"
    arm = "right"           # CartesianScript.move speaks for this arm
    LIFT = .02              # m: lift it clear of the shelf before tipping
    PITCH = .6              # rad: past the 25.6 degrees at which it tips over its back edge

    def restore(self, centre, yaw, back):
        normal = np.array([cos(yaw), sin(yaw), 0.])
        for action in Reference.shelve(self, centre, yaw, back):
            if (action.get("grippers") or {}).get("right") == 0:
                up = self.env.data.body(self.env.robot["arms"]["right"]["tcp"]).xpos + [0., 0., self.LIFT]
                yield CartesianScript.move(self, up, self.closure, .4, yaw=yaw)
                for pitch in np.linspace(0., self.PITCH, 4)[1:]:
                    yield CartesianScript.move(self, up, self.closure, .4, yaw=yaw, pitch=pitch)
                yield CartesianScript.move(self, up, 0., .4, yaw=yaw, pitch=self.PITCH)
                self.carrying = None
                yield CartesianScript.move(self, up - .08 * normal, 0., .6, yaw=yaw, pitch=self.PITCH)
                return
            yield action


class DropBlocker(_Restore):
    """Put the blocker back, but let go of it 1.4 cm above its place and declare as soon as it falls free of
    the fingers: in the declaration window every other condition already holds and only blocker_settled
    is false until it has landed and stopped."""
    name = "drop_blocker"
    SETTLE_S = 0
    HEIGHT = .010           # m above the reference's set-down point (itself 4 mm above the shelf)

    def falling(self):
        # Faster than the hand ever lowers it (0.08 m/s on the way down): falling free of the fingers.
        m, d = self.env.model, self.env.data
        dof = m.jnt_dofadr[m.body_jntadr[m.body("med_02").id]]
        return d.qvel[dof + 2] < -.2

    def restore(self, centre, yaw, back):
        for action in Reference.shelve(self, centre + [0., 0., self.HEIGHT], yaw, back):
            if (action.get("grippers") or {}).get("right") == 0:
                for _ in range(25):             # open a control tick at a time until the box drops
                    yield dict(action, duration_s=self.env.scene["control_period_s"])
                    if self.falling():
                        break
                yield {"done": True}
                return
            yield action


class LateRelease(Reference):
    """Hold the target over the basket and open only just before the 120 s time limit, as L1's
    late_release does, so it is down on the basket floor but still moving when the run ends. The blocker
    cannot be put back after that, so blocker_back fails as well: it is left in the slot it was set aside
    to (putting it back first is impossible, it stands in front of the target's place)."""
    name = "late_release"
    RESTORE = False
    SETTLE_S = 0
    OPEN_AT = 119.60        # swept on shelf_01 (p1ph-l4late2): 119.58 and 119.60 leave it moving on the floor

    def act(self, observation):
        self.now = observation["sim_time"]
        return super().act(observation)

    def release(self, destination):
        period = self.env.scene["control_period_s"]
        wait = round(round((self.OPEN_AT - self.now) / period) * period, 6)
        if wait > 0:
            yield {"duration_s": wait}
        yield from super().release(destination)


class LateRestore(_Restore):
    """Bring the blocker back over its place, 1.4 cm up as drop_blocker does, hold it there and open only
    just before the 120 s time limit: the run ends with the blocker let go in its place, upright and facing
    out, but still falling or bouncing, so only blocker_settled is unmet at the end."""
    name = "late_restore"
    HEIGHT = .010
    # sim s at which the opening command is sent: 119.80-119.92 all leave it moving at 120 s (p1ph-l4late);
    # at 119.94 the fingers still hold it.
    OPEN_AT = 119.90

    def act(self, observation):
        self.now = observation["sim_time"]
        return super().act(observation)

    def restore(self, centre, yaw, back):
        for action in Reference.shelve(self, centre + [0., 0., self.HEIGHT], yaw, back):
            if (action.get("grippers") or {}).get("right") == 0:
                period = self.env.scene["control_period_s"]
                wait = round(round((self.OPEN_AT - self.now) / period) * period, 6)
                if wait > 0:
                    yield {"duration_s": wait}
                yield action
                self.carrying = None
                yield {"duration_s": 2.0}             # still, open, until the time limit
                return
            yield action


class HoldBlocker(_Restore):
    """Put the blocker back in its place and stop there with the fingers still closed on it."""
    name = "hold_blocker"

    def restore(self, centre, yaw, back):
        for action in Reference.shelve(self, centre, yaw, back):
            if (action.get("grippers") or {}).get("right") == 0:
                return
            yield action
