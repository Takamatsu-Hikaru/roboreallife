"""Steered travel moves for the scripted references of the harder pharmacy tasks (L2-L4).

The ee_position controller solves each hand target with IK seeded from the current arm angles and moves
there by joint interpolation, so which elbow posture the 7-joint arm ends up in depends on the path
taken. The far shelf slots push the elbow into postures from which the next long move swings a link
through the basket or the stock, or turns the wrist so fast that the box is flung (pharmacy_upper p5
shelf_01; pharmacy_order p5: the basket dragged in 8 of 20 states).

A steered move predicts what the controller will do with a candidate action (the same IK on the same
state, random restarts drawn from a copy of its stream) and checks the joint-space sweep for contacts of
the arm and the carried box, with MARGIN of clearance. It sends the first wrist roll whose sweep is clear
and whose largest joint step is at most JMAX; otherwise it goes through one intermediate waypoint. At the
aisle point (home) it also brings the elbow back near the posture the arm has there when coming from the
ready pose. No arm joint turns faster than MAX_RATE.

The elbow posture cannot be commanded directly: the controller's IK keeps the one nearest to the current
angles, and passing back through the same hand poses does not undo the drift (tried: retracing the way
out pose by pose left 6 of 20 order states failing).
"""

import copy
from math import ceil

import mujoco
import numpy as np

from rrl.sim.control import Controller


class _Lookahead:
    """The environment as the controller sees it, on a scratch state, with random restarts drawn from a
    copy of the controller's stream (looking ahead never changes what the real controller draws)."""

    def __init__(self, env, data):
        self._env = env
        self.data = data

    def __getattr__(self, name):
        return getattr(self._env, name)

    def rng(self, tag):
        return copy.deepcopy(self._env.rng(tag))


class Steering:
    ROLLS = (0., .4, -.4, .8, -.8, 1.25, 1.75, -1.25)
    MAX_RATE = 1.5          # rad/s for the fastest arm joint
    CARRY_RATE = 1.5        # rad/s for the fastest arm joint while a box is in the hand
    JMAX = 1.6              # rad: a larger single move goes through a waypoint when one sweeps clear
    HOME_TOL = 1.0          # rad: how far a 'home' arrival may end from the ready-pose solution
    MARGIN = .01            # m of clearance for the arm and the carried box (servo lag, contact softness)
    ARM_MARGIN = None       # m of clearance for the arm links above the hand, if not MARGIN
    MID_VIA = False         # also try the plain midpoint (and quarter point) as the intermediate waypoint
    STRICT_ARM = False      # arm links (not the hand) already within MARGIN of something count as a hit
    DEBUG = False
    carrying = None         # name of the box in the hand
    roll_used = 0.          # wrist roll of the last steered move

    def reset(self, rng):
        super().reset(rng)
        self.carrying, self.roll_used = None, 0.

    def _ready_for(self):
        if getattr(self, "_setup_for", None) is not self.env:
            self._setup()

    def _setup(self):
        env = self.env
        self._setup_for = env
        m = env.model
        arm = env.robot["arms"]["right"]
        self._start = mujoco.MjData(m)
        self._ctl = Controller(_Lookahead(env, self._start), "ee_position")
        self._joints = list(arm["joints"])
        self._qadr = np.array([m.jnt_qposadr[m.joint(j).id] for j in self._joints])
        root = m.body_rootid[m.body(env.robot["base_body"]).id]
        self._robot = {b for b in range(m.nbody) if m.body_rootid[b] == root}
        first = m.jnt_bodyid[m.joint(self._joints[0]).id]

        def on_arm(b):
            while b > 0:
                if b == first:
                    return True
                b = m.body_parentid[b]
            return False
        self._arm = {b for b in self._robot if on_arm(b)}
        self._hand = {b for b in self._arm if "gripper" in m.body(b).name or "camera" in m.body(b).name
                      or b == m.body(arm["tcp"]).id}
        # A private copy of the model whose arm geoms (and the carried box) report contacts MARGIN early;
        # it is only used for the sweep check, the simulated model is never touched.
        self._sweep_model = copy.copy(m)
        self._sweep_data = mujoco.MjData(self._sweep_model)
        arm_margin = self.MARGIN if self.ARM_MARGIN is None else self.ARM_MARGIN
        for g in range(m.ngeom):
            b = m.geom_bodyid[g]
            if b in self._arm:
                self._sweep_model.geom_margin[g] = self.MARGIN if b in self._hand else arm_margin
        self._margined = None
        self._tcp = m.body(arm["tcp"]).id
        self._period = env.scene["control_period_s"]
        self._ready = np.asarray(arm["ready"], float)

    def in_hand(self):
        """Where the carried box's centre is in the TCP frame (None when not carrying)."""
        self._ready_for()
        box = self._grip_box()
        return None if box is None else box[2]

    def _grip_box(self):
        """The carried box as (body, qpos address, position and orientation relative to the TCP)."""
        if not self.carrying:
            return None
        m, d = self.env.model, self.env.data
        b = m.body(self.carrying).id
        inv = d.xquat[self._tcp].copy()
        inv[1:] *= -1
        rel_q = np.empty(4)
        mujoco.mju_mulQuat(rel_q, inv, d.xquat[b])
        rel_p = d.xmat[self._tcp].reshape(3, 3).T @ (d.xpos[b] - d.xpos[self._tcp])
        return b, m.jnt_qposadr[m.body_jntadr[b]], rel_p, rel_q

    def _pose(self, s, q, box, m=None):
        """Scratch state s: the live state with the arm at q and the box carried along."""
        m = m or self.env.model
        s.qpos[:] = self.env.data.qpos
        s.qvel[:] = 0.
        s.qpos[self._qadr] = q
        if box:
            b, adr, rel_p, rel_q = box
            mujoco.mj_kinematics(m, s)
            s.qpos[adr:adr + 3] = s.xpos[self._tcp] + s.xmat[self._tcp].reshape(3, 3) @ rel_p
            quat = np.empty(4)
            mujoco.mju_mulQuat(quat, s.xquat[self._tcp], rel_q)
            s.qpos[adr + 3:adr + 7] = quat
        mujoco.mj_forward(m, s)

    def _solve(self, q, action, box):
        """Arm joint targets the controller computes for the action with the arm at q (None: rejected)."""
        self._pose(self._start, q, box)
        try:
            target, _, _, _ = self._ctl._prepare(action)
        except ValueError:
            return None
        return np.array([target[self._ctl.aids[j]] for j in self._joints])

    def _contacts(self, s, box):
        m = self._sweep_model
        pairs = set()
        for c in s.contact[:s.ncon]:
            if c.dist >= m.geom_margin[c.geom1] and c.dist >= m.geom_margin[c.geom2]:
                continue
            b1, b2 = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
            for mover, other in ((b1, b2), (b2, b1)):
                moving = mover in self._arm or (box and mover == box[0])
                if moving and other not in self._robot and not (box and other == box[0]):
                    pairs.add((mover, other))
        return pairs

    def _sweep(self, q0, q1, box):
        """Number of contacts the arm or the carried box newly makes along the interpolation q0 -> q1."""
        s, sm = self._sweep_data, self._sweep_model
        if box and self._margined != box[0]:
            if self._margined is not None:
                old = sm.geom_bodyid == self._margined
                sm.geom_margin[old] = self.env.model.geom_margin[old]
            sm.geom_margin[sm.geom_bodyid == box[0]] = self.MARGIN
            self._margined = box[0]
        self._pose(s, q0, box, sm)
        baseline, hits = self._contacts(s, box), set()
        if self.STRICT_ARM:
            # Only the hand (fingers at the box being grasped, say) may stay as close as it starts; an arm
            # link may start near something but must get clear of it (pharmacy_order w2: link 3 stayed on
            # the basket rim, unflagged because it already touched at the start).
            baseline = {pair for pair in baseline if pair[0] not in self._arm or pair[0] in self._hand}
        for a in (.2, .4, .6, .8, 1.):
            self._pose(s, q0 + a * (q1 - q0), box, sm)
            new = self._contacts(s, box) - baseline
            if self.STRICT_ARM and a < .4:
                new = {pair for pair in new if pair[0] not in self._arm or pair[0] in self._hand}
            hits |= new
        return len(hits)

    def _eval(self, q0, xyz, yaw, grip, duration, roll, box):
        action = self.move(xyz, yaw, grip, duration, roll)
        q1 = self._solve(q0, action, box)
        if q1 is None:
            return None
        jump = float(np.abs(q1 - q0).max())
        rate = self.CARRY_RATE if box else self.MAX_RATE
        ticks = ceil(max(action["duration_s"], jump / rate) / self._period - 1e-9)
        action["duration_s"] = round(ticks * self._period, 6)
        return dict(roll=roll, action=action, q1=q1, hits=self._sweep(q0, q1, box), jump=jump,
                    xyz=np.asarray(xyz, float))

    def _first(self, q0, xyz, yaw, grip, duration, rolls, box):
        """The first candidate in roll order that sweeps clear within JMAX (or None), and the least bad one."""
        worst = None
        for r in rolls:
            c = self._eval(q0, xyz, yaw, grip, duration, r, box)
            if c is None:
                continue
            if not c["hits"] and c["jump"] <= self.JMAX:
                return c, c
            if worst is None or (c["hits"], c["jump"]) < (worst["hits"], worst["jump"]):
                worst = c
        return None, worst

    def canonical(self, xyz, yaw, roll=0.):
        """The arm angles the controller's IK finds for this hand pose starting from the ready posture."""
        return self._solve(self._ready, self.move(xyz, yaw, 0, 1., roll), None)

    def _done(self, moves, why):
        self.roll_used = moves[-1]["roll"]
        if self.DEBUG:
            print(f"    steer {why}: " + " | ".join(
                f"{np.round(c['xyz'], 3).tolist()} r={c['roll']} hits={c['hits']} jump={c['jump']:.2f}" for c in moves))
        return [c["action"] for c in moves]

    def steer(self, xyz, yaw, grip, duration, roll=0., rolls=None, home=False):
        """Actions that take the hand to xyz: one move, or two through an intermediate waypoint.

        roll: preferred wrist roll; rolls: the ones allowed at xyz (default ROLLS). home: also bring the
        elbow back near the posture the arm has at xyz when coming from the ready pose."""
        self._ready_for()
        d = self.env.data
        box = self._grip_box()
        q0 = d.qpos[self._qadr].copy()
        order = list(dict.fromkeys([roll, *(self.ROLLS if rolls is None else rolls)]))
        ok, worst = self._first(q0, xyz, yaw, grip, duration, order, box)
        goal = self.canonical(xyz, yaw, roll) if home else None
        off = (lambda c: float(np.abs(c["q1"] - goal).max())) if goal is not None else (lambda c: 0.)
        if ok is not None and off(ok) <= self.HOME_TOL:
            return self._done([ok], "direct")
        here = d.xpos[self._tcp].copy()
        xyz = np.asarray(xyz, float)
        mid = (here + xyz) / 2
        vias = [mid + [0., 0., .08], mid + [-.10, 0., .05], xyz + [0., 0., .10], here + [0., 0., .10],
                xyz + [-.12, 0., .12], xyz + [0., .10, .10], xyz + [0., -.08, .10]]
        if self.MID_VIA:
            vias = [mid, (3 * here + xyz) / 4] + vias
        via_rolls = list(dict.fromkeys([self.roll_used, 0., *self.ROLLS]))
        pair = None
        for via in vias:
            for via_yaw in ((yaw, yaw - .5, yaw + .5) if home else (yaw,)):
                first, _ = self._first(q0, via, via_yaw, grip, duration / 2, via_rolls, box)
                if first is None:
                    continue
                second, _ = self._first(first["q1"], xyz, yaw, grip, duration / 2, order, box)
                if second is not None and (pair is None or off(second) < pair[0]):
                    pair = off(second), first, second
                if pair is not None and pair[0] <= self.HOME_TOL:
                    break
            if pair is not None and pair[0] <= self.HOME_TOL:
                break
        if pair is not None and (ok is None or pair[0] < off(ok)):
            return self._done([pair[1], pair[2]], f"via off={pair[0]:.2f}")
        if ok is not None:
            return self._done([ok], f"direct off={off(ok):.2f}")
        if worst is not None:
            return self._done([worst], "least bad")
        self.roll_used = roll
        return [self.move(xyz, yaw, grip, duration, roll)]


class SteeredPick(Steering):
    """The L1 pick (Reference.fetch / withdraw / deliver) with its travel moves steered."""
    APPROACH_STEPS = 1      # moves from the pre-grasp point in to the box
    PRE_HOME = False        # arrive at the pre-grasp point in (near) the ready-pose posture
    RETURN_STEPS = 3        # steered moves along the lane back to the aisle point with a box in the hand

    def lane(self, y):
        """A point on the lane the hand travels along in front of the slots (-.42: the aisle point)."""
        return np.array([.62, y, self.AISLE_Z])

    def along(self, y_from, y_to, yaw, grip, steps=3):
        """Steered moves along the lane, ending home when y_to is the aisle point."""
        for lateral in np.linspace(y_from, y_to, steps + 1)[1:]:
            yield from self.steer(self.lane(lateral), yaw, grip, .56, self.roll_used, home=lateral == -.42)

    def fetch(self, item):
        """From the aisle point: along the lane in front of the slots, in, grasp, lift, back out."""
        centre, yaw, normal = self.pose_of(item)
        grasp = centre + .010 * normal
        pre = centre - .080 * normal
        self.roll_used = 0.
        yield from self.steer(self.lane(-.42), 0., 0, 1., home=True)
        yield from self.along(-.42, pre[1], yaw, 0)
        yield from self.steer(pre, yaw, 0, 1.2, rolls=(0.,), home=self.PRE_HOME)
        yield self.move(pre, yaw, 0, .3)
        if self.APPROACH_STEPS > 1:
            # In short steps, so the open fingers go in straight whatever the elbow posture (one joint-space
            # move bowed sideways and a finger turned the box away: pharmacy_order w1 shelf_02, shelf_15).
            for f in np.linspace(0., 1., self.APPROACH_STEPS + 1)[1:-1]:
                yield self.move(pre + f * (grasp - pre), yaw, 0, .2)
        yield self.move(grasp, yaw, 0, .5)
        yield self.move(grasp, yaw, 0, .2)
        yield self.move(grasp, yaw, self.closure, .6)
        self.carrying = item
        lifted = grasp + [0., 0., .045]
        yield self.move(lifted, yaw, self.closure, .42)
        yield from self.withdraw(lifted, pre, yaw)

    def withdraw(self, lifted, pre, yaw):
        yield self.move(pre + [0., 0., .045], yaw, self.closure, .7)
        yield self.move(pre, yaw, self.closure, .5)
        self.roll_used = 0.
        yield from self.along(pre[1], -.42, yaw, self.closure, steps=int(self.RETURN_STEPS))

    def deliver(self):
        destination = self.destination()
        yield from self.steer(destination + [0., 0., .06], 0., self.closure, 1.2, rolls=(0.,))
        yield self.move(destination, 0., self.closure, .4)
        yield from self.release(destination)
        self.carrying = None
