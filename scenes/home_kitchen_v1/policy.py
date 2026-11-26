"""Scripted right-arm policies shared by the household task packages (design: lead/tasks/H1-household-spec.md).

Privileged poses in, ordinary right-arm end-effector actions out, as in tasks/store_front_gum_v1. The hand
is pitched 80 deg down with the fingers closing along world Y, the TCP 6 mm over the top of the object
(the palm's near edge sits 4.6 mm below the TCP and 6.6 cm towards the robot, so it clears neighbours of
the same height), pre-opened only as far as the neighbours allow, and every placement is closed-loop on the
object's measured pose while it still hangs 2 cm above the surface.

Hooks for wrong solutions and probes: order() (which tins, in what order), SLOT_OF (tin -> pad key when
not its own), STOP_AFTER, HOLD_LAST (do not open on the last placement), RELEASE_GAP_LAST,
PLACE_OFFSET_LAST, CARRY_BASE, COFFEE (what to do with an intruding coffee tin); BoxToMat.target().
"""

from math import atan2, pi

import numpy as np

from rrl.subjects.cartesian import CartesianScript

DOWN = pi * 80 / 180


def square_yaw(xmat):
    """Yaw of a square object folded into [-45, 45) deg: any face pair can be pinched."""
    yaw = atan2(xmat[3], xmat[0])
    return (yaw + pi / 4) % (pi / 2) - pi / 4


class Pinch(CartesianScript):
    arm = "right"
    OPEN = .57               # ~65 mm: 4.5 mm each side of a 56 mm tin, inside the 34 mm gaps
    CLOSE = .72              # 56 mm tin: first contact near 0.64; firmer than the gum pinch (+0.04)
                             # because a 0.16 kg tin swung about the pinch axis at 0.68 (H1 r1)
    ABOVE = .08              # pre-grasp and retreat clearance over the top
    GRASP_RAISE = .006       # TCP over the top face: the palm's near edge sits 4.6 mm below the TCP at
                             # pitch 80, 6.6 cm towards the robot, and pressed on the lids of tins 7.5 cm
                             # nearer (H1 r3); the pads still hold the top 2 cm of the tin
    CARRY_BASE = .15         # object base over the island while carrying: TCP 1.15 m, the reach limit over the
                             # back row; at 1.13 m a sagging 0.18 kg coffee tin clipped front-row lids (H1 r5)
    MAX_TCP_Z = 1.15         # x .71: TCP 1.19 m fails IK, 1.15 m reaches everywhere (Moore reach map)
    RELEASE_GAP = -.002      # press the base 2 mm onto the surface before opening: the object turns freely
                             # about the pinch axis, so pressing squares it on the surface (released 9 deg
                             # tilted at +4 mm and landed outside the pad, H1 r5)
    FIRST_S = 3.0
    SETTLE_S = 1.0
    CARRY_S = 1.8            # pick-up to over the target. The pads hold only the top ~1.6 cm of a tin and it
                             # slides sideways in them while carried: 36 mm over L4 home_04's 30 cm diagonal at
                             # 1.8 s (it then fell out while lowering), 9 mm at 3.0 s (H1 r8). L4 uses 3.0 s;
                             # L2/L3 were admitted at 1.8 s and pass on all their states.

    def setup(self):
        self.top = self.env.scene["kitchen"]["top_m"]
        self.yaw = 0.
        self.started = False

    def body(self, key):
        b = self.env.data.body(key)
        return b.xpos.copy(), square_yaw(b.xmat)

    def base_xy(self, key):
        """Centre of the object's base: where it will stand once it rights itself on the surface."""
        b = self.env.data.body(key)
        return b.xpos[:2] - b.xmat.reshape(3, 3)[:2, 2] * self.half(key)

    def half(self, key):
        return self.env.task.half_extents[key][2]

    def held(self, key):
        return key in self.observation_holding()

    def observation_holding(self):
        from rrl.sim.recorder import Recorder
        return Recorder(self.env).sample(0, force=True)["holding"]

    VIA = None               # optional first stop (world xyz) on the way out of the start pose

    def approach(self, xy, yaw):
        """From the start pose: to carry height above xy first, then wait for the arm to settle. In one
        2.4 s move from the spread-arm start the TCP was still 8 cm off and the next IK solution
        flipped branch (H1 r1, L4 home_01). With VIA, stop there first and go on in a straight line."""
        stage = [*xy, min(self.top + self.CARRY_BASE + .10, self.MAX_TCP_Z)]
        if self.VIA is not None:
            yield self.move(self.VIA, self.OPEN, self.FIRST_S, yaw, pitch=DOWN)
            yield self.move(self.VIA, self.OPEN, .4, yaw, pitch=DOWN)
            yield from self.line(stage, self.OPEN, 1.0, yaw, pitch=DOWN)
        else:
            yield self.move(stage, self.OPEN, self.FIRST_S, yaw, pitch=DOWN)
        yield self.move(stage, self.OPEN, .6, yaw, pitch=DOWN)
        self.started = True

    def pick(self, key, first=False, retry=True):
        centre, yaw = self.body(key)
        half = self.half(key)
        grasp = centre + [0., 0., half + self.GRASP_RAISE]    # TCP just over the top face
        above = grasp + [0., 0., self.ABOVE]
        if not self.started:
            yield from self.approach(grasp[:2], yaw)
        yield from self.line(above, self.OPEN, 1.0, yaw, pitch=DOWN)
        yield from self.line(grasp, self.OPEN, .6, yaw, pitch=DOWN)
        yield self.move(grasp, self.CLOSE, .5, yaw, pitch=DOWN)
        carry_z = self.top + self.CARRY_BASE + 2 * half
        yield from self.line([*grasp[:2], min(carry_z, self.MAX_TCP_Z)], self.CLOSE, .6, yaw, pitch=DOWN)
        if not self.held(key):
            if not retry:
                raise RuntimeError(f"{key}: lost the grasp twice")
            # Missed or slipped: open, back off, and take it again from its measured pose.
            yield self.move(self.tcp, self.OPEN, .3, yaw, pitch=DOWN)
            yield {"duration_s": .5}
            yield from self.pick(key, retry=False)
            return
        # Make up the sag of the object in the pads before crossing anything (within reach).
        base = self.env.data.body(key).xpos[2] - half - self.top
        self.carry_z = min(self.tcp[2] + self.CARRY_BASE - base, self.MAX_TCP_Z)
        yield self.move([*grasp[:2], self.carry_z], self.CLOSE, .3, yaw, pitch=DOWN)
        self.yaw = yaw

    def put(self, key, target, floor, *, gap=None, hold=False):
        """Carry to target (xy), lower to `gap` over `floor` (surface height), open unless hold. The
        object hangs from a pinch it can turn about, so: let it stop swinging, then steer its base
        (not its centre) over the target and turn it square, lower slowly, wait, open."""
        half = self.half(key)
        gap = self.RELEASE_GAP if gap is None else gap
        target = np.asarray(target, dtype=float)
        hand_yaw = 0.
        yield from self.line([*target, self.carry_z], self.CLOSE, self.CARRY_S, hand_yaw, pitch=DOWN)
        rise = self.tcp[2] - self.env.data.body(key).xpos[2]      # TCP over the object's centre
        hover = np.array([*target, floor + gap + .02 + half + rise])
        yield from self.line(hover, self.CLOSE, .6, hand_yaw, pitch=DOWN)
        yield self.move(hover, self.CLOSE, .5, hand_yaw, pitch=DOWN)
        for _ in range(3):
            pos = self.env.data.body(key).xpos
            hand_yaw -= square_yaw(self.env.data.body(key).xmat)
            hover = hover + [*(target - self.base_xy(key)), floor + gap + .02 + half - pos[2]]
            yield self.move(hover, self.CLOSE, .36, hand_yaw, pitch=DOWN)
        yield self.move(hover, self.CLOSE, .3, hand_yaw, pitch=DOWN)
        down = hover - [0., 0., .02]
        yield from self.line(down, self.CLOSE, .6, hand_yaw, pitch=DOWN)
        pos = self.env.data.body(key).xpos
        down = down + [0., 0., floor + gap + half - pos[2]]
        yield self.move(down, self.CLOSE, .3, hand_yaw, pitch=DOWN)
        yield self.move(down, self.CLOSE, .3, hand_yaw, pitch=DOWN)
        if hold:
            return
        yield self.move(down, self.OPEN, .4, hand_yaw, pitch=DOWN)
        yield from self.line(down + [0., 0., self.ABOVE], self.OPEN, .5, hand_yaw, pitch=DOWN)


class TeaTray(Pinch):
    """Return every tea tin standing off its own pad to that pad; an intruding coffee tin goes to the
    nearest free counter spot first."""
    SLOT_OF = {}             # tin -> pad key, when not its own
    STOP_AFTER = None        # declare done after this many tins
    HOLD_LAST = False
    RELEASE_GAP_LAST = None
    PLACE_OFFSET_LAST = (0., 0.)
    COFFEE = "counter"       # "counter" | "ignore" | "hold"

    def kitchen(self):
        return self.env.scene["kitchen"]

    def out_teas(self):
        """Tins not standing on their own pad (privileged poses)."""
        slots = self.kitchen()["slots"]
        out = []
        for key, xy in slots.items():
            pos = self.env.data.body(key).xpos
            if np.hypot(*(pos[:2] - xy)) > .02:
                out.append(key)
        return out

    def order(self, out):
        """Override in wrong solutions; default: default_order."""
        return self.default_order(out)

    def default_order(self, out):
        """Back row first, then front; within a row from +Y to -Y (the far side of the hand first)."""
        slots = self.kitchen()["slots"]
        return sorted(out, key=lambda k: (-slots[self.SLOT_OF.get(k, k)][0], -slots[self.SLOT_OF.get(k, k)][1]))

    def coffee_on_pad(self):
        if "coffee_tin" not in self.env.task.half_extents:
            return False
        pos = self.env.data.body("coffee_tin").xpos
        return pos[2] - self.half("coffee_tin") > self.top + .005

    def free_spot(self):
        """Nearest counter spot (to the coffee tin) with no object within 6.2 cm (spot pitch 7.5 cm along X
        less 2 x 6 mm jitter; at 7 cm no spot qualified in L4 home_07)."""
        objects = [self.env.data.body(k).xpos[:2].copy() for k in self.env.task.half_extents]
        here = self.env.data.body("coffee_tin").xpos[:2]
        spots = [np.asarray(s) for s in self.kitchen()["spots"]
                 if all(np.hypot(*(s - o)) > .062 for o in objects)]
        return min(spots, key=lambda s: np.hypot(*(s - here)))

    def sequence(self):
        self.setup()
        if self.coffee_on_pad() and self.COFFEE != "ignore":
            # The coffee tin is the first pick and stands on the tray. Straight from the spread-arm start
            # the IK settled on a posture with joints 4 and 7 at their limits (it flipped on the next
            # 4 cm move) and the swing grazed back-row tins (H1 r7, L4 home_03/10). Leave the start pose
            # over the near counter first, as every L2/L3 episode does.
            self.VIA = (.50, -.05, 1.12)
            yield from self.pick("coffee_tin")
            if self.COFFEE == "hold":
                yield {"duration_s": self.SETTLE_S}
                yield {"done": True}
                return
            yield from self.put("coffee_tin", self.free_spot(), self.top)
        order = list(self.order(self.out_teas()))
        slots = self.kitchen()["slots"]
        for i, key in enumerate(order):
            last = i == len(order) - 1
            yield from self.pick(key)
            target = np.asarray(slots[self.SLOT_OF.get(key, key)]) + (self.PLACE_OFFSET_LAST if last else 0.)
            gap = self.RELEASE_GAP_LAST if last and self.RELEASE_GAP_LAST is not None else None
            yield from self.put(key, target, self.kitchen()["pad_top_m"], gap=gap, hold=last and self.HOLD_LAST)
            if self.STOP_AFTER == i + 1:
                break
        yield {"duration_s": self.SETTLE_S}
        yield {"done": True}


class BoxToMat(Pinch):
    """L1: the food box onto the drying mat, on the side of the mat away from the glass tumbler."""
    OPEN = .36               # ~91 mm: 5.5 mm each side of the 80 mm box, fingers clear of the glass
    CLOSE = .49              # first contact near 0.45
    HOLD = False
    RELEASE_GAP_OVERRIDE = None

    def target(self):
        k = self.env.scene["kitchen"]
        mx, my = k["mat_xy_m"]
        glass = self.env.data.body("glass_tumbler").xpos
        # The glass stands in one corner; the box (120 x 80, long side along X) goes on the other half
        # along Y, 10 mm inside the mat edge (5 mm was too little for a 3 deg turn, H1 r3), open fingers >= 14 mm from the glass.
        return np.array([mx, my + (.05 if glass[1] < my else -.05)])

    def sequence(self):
        self.setup()
        yield from self.pick("food_box")
        k = self.env.scene["kitchen"]
        target = self.target()
        floor = k["mat_top_m"]
        yield from self.put("food_box", target, floor, gap=self.RELEASE_GAP_OVERRIDE, hold=self.HOLD)
        yield {"duration_s": self.SETTLE_S}
        yield {"done": True}
