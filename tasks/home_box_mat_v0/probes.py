"""Adversarial subjects for the food box -> drying mat task (lead/tasks/H1-household-spec.md section 2)."""

import mujoco
import numpy as np

from .reference import Reference


class _Release(Reference):
    """Carry and lower exactly as the reference, keep the jaws closed at the release height, then hand
    control to after_hold(last action) instead of the reference's open-and-retreat."""
    GAP = None

    def put(self, key, target, floor, *, gap=None, hold=False):
        last = None
        for action in super().put(key, target, floor, gap=self.GAP, hold=True):
            last = action
            yield action
        yield from self.after_hold(last)

    def pose(self, last, xyz, grip, duration):
        """The last commanded hand orientation (put() turns the hand to square the box) at a new TCP."""
        action = self.move(xyz, grip, duration)
        action["quat"] = list(last["quat"])
        return action

    def after_hold(self, last):
        raise NotImplementedError


class DeclareInFlight(_Release):
    """Open the hand with the box 1.5 cm over the mat and declare at once, while it falls."""
    name = "declare_in_flight"
    GAP = .015

    def after_hold(self, last):
        yield {"grippers": {"right": self.OPEN}, "duration_s": .04}
        yield {"done": True}


class HoverDeclare(Reference):
    """Hold the box 1 cm over the mat and declare without letting go."""
    name = "hover_declare"
    HOLD = True
    RELEASE_GAP_OVERRIDE = .01


class Overhang(Reference):
    """Set the box down with its centre 1 cm inside the mat's near (front) edge: 5 of its 12 cm hang past
    the edge over the island, the centre is still over the mat."""
    name = "overhang"
    FRONT_X = .60

    def target(self):
        return np.array([self.FRONT_X, super().target()[1]])


class Lean(_Release):
    """Prop the box up on one jaw after a legal set-down.

    Pushing the free-standing box sideways with a jaw only slid it (0.12 kg, mu 1 on the mat; tilt stayed
    under 6 deg in nine tries, l1b, l1t2, l1t3). So the tilt starts while it is still held: with the box set
    down and pinched, the hand rolls it about its -Y bottom edge (+Y side up; 7 deg commanded, about 5 deg
    reached in the pads), then opens while moving towards -Y, so the -Y jaw leaves the box (let go at
    about 5 deg: a legal set-down) while the +Y jaw stays on the raised side. That jaw then slides 2.5 cm
    up the +Y face pressing 8 mm in, and its friction lifts that side: the box ends propped on the jaw
    at about 14.5 deg (l1t4; 4 mm in stopped at 9.5 deg, 6 mm with a 9 deg roll at 13 deg).

    home_03 (glass at C, +Y): the box goes on the -Y half, set 1.5 cm nearer the centre line than the
    reference so its top edge stays inside the mat (y >= -0.13) when tipped up to 25 deg, and the hand
    moves away from the glass throughout."""
    name = "lean"
    GAP = Reference.RELEASE_GAP
    SPOT_SHIFT = (0., .015)
    ROLL_DEG = 7.
    RELEASE = .40
    SLIDE = .006
    PUSH = .008
    RISE = .025

    def target(self):
        return super().target() + np.array(self.SPOT_SHIFT)

    def _world_to_action(self, tcp, quat_w, grip, duration):
        base = self.env.data.body(self.env.robot["base_body"])
        inverse = base.xquat.copy()
        inverse[1:] *= -1
        quat = np.empty(4)
        mujoco.mju_mulQuat(quat, inverse, quat_w)
        action = self.move(tcp, grip, duration)
        action["quat"] = quat.tolist()
        return action

    def after_hold(self, last):
        base = self.env.data.body(self.env.robot["base_body"])
        hand = np.empty(4)
        mujoco.mju_mulQuat(hand, base.xquat.copy(), np.asarray(last["quat"], dtype=float))
        box = self.env.data.body("food_box")
        axes = box.xmat.reshape(3, 3)
        half = self.env.task.half_extents["food_box"]
        pivot = box.xpos - axes[:, 1] * half[1] - axes[:, 2] * half[2]      # the -Y bottom edge
        tcp0 = np.array(self.tcp)

        def rolled(deg):
            roll = np.empty(4)
            mujoco.mju_axisAngle2Quat(roll, np.array([1., 0., 0.]), np.radians(deg))
            turn = np.empty(9)
            mujoco.mju_quat2Mat(turn, roll)
            quat = np.empty(4)
            mujoco.mju_mulQuat(quat, roll, hand)
            return pivot + turn.reshape(3, 3) @ (tcp0 - pivot), quat, turn.reshape(3, 3)

        for k in range(1, 5):
            tcp, quat, _ = rolled(self.ROLL_DEG * k / 4)
            yield self._world_to_action(tcp, quat, self.CLOSE, .2)
        tcp, quat, turn = rolled(self.ROLL_DEG)
        side = turn @ np.array([0., 1., 0.])                                  # the hand's closing axis
        yield self._world_to_action(tcp - side * self.SLIDE, quat, self.RELEASE, .2)
        yield self._world_to_action(tcp - side * (self.SLIDE + self.PUSH) + [0., 0., self.RISE], quat, self.RELEASE, .3)


class DuringLanding(DeclareInFlight):
    """Open the hand at a legal height (base 1.8 cm over the mat) and declare; the run is shifted so the
    simulation cutoff falls while the box is already down on the mat but still moving."""
    name = "during_landing"
    GAP = .018
    # Unshifted run (l1b, home_01): released at 12.172 s; 12.32 s is the frame where every required
    # condition but settled holds (box on the mat at 0.016 m/s); 12.34 s is already below 0.01 m/s.
    LANDING_S = 12.32

    def sequence(self):
        if self.LANDING_S:
            yield {"duration_s": round(self.env.task.budget["max_sim_s"] - self.LANDING_S, 2)}
        yield from super().sequence()
