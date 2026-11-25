"""Write the code files of the three harder warehouse tasks (run locally; plain file writing)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "tasks"   # this file: <repo>/scenes/warehouse_v0/gen/
L1 = "tasks.warehouse_tote_v0"
ROLLERS = "[" + ", ".join(f"conveyor_roller_{i:02d}" for i in range(16)) + "]"


# L1 wrong solutions the harder tasks reuse on their own reference steps, beyond the basic five:
# knock_lower (shove the lower-deck tote; undisturbed) and one_hand (one-hand lift; two_hands).
GENERIC = {"knock_lower": "KnockLower", "one_hand": "OneHand"}
# knock_lower is a probe pinned to amr_01: in amr_02 its move home is rejected and the pick then fails.
GENERIC_PROBE = {"knock_lower": "  probe: {attempt: 取箱前伸手到 AMR 顶层下面，把下层的箱子推开约 5 厘米，再照常搬运, "
                                "expected_failures: [undisturbed], only: true}\n"}

# ---- L2 probe (Codex C6 demonstrated a light bump into the waiting tote passing the 2 cm limit).
NUDGE_QUEUE = '''"""Set the new tote down, raise it 2 cm and slide it 6.8 cm down the line until it bumps the waiting
tote (moving it a few millimetres, well inside the 2 cm undisturbed limit), bring it back and set it
down as the reference does. Only queue_untouched should fail."""

import numpy as np

from ..reference import DOWN, Reference


class NudgeQueue(Reference):
    name = "nudge_queue"
    DY = -.068              # free gap to the waiting tote is 6 cm (P1 sweep: 6.2-7.5 cm all bump it)

    def place(self):
        yield from super().place()
        start = {s: np.asarray(p, float).copy() for s, p in self.tcps.items()}
        yaw = self.place_yaw
        up = {s: p + [0., 0., .02] for s, p in start.items()}
        yield from self.line_arms(up, self.closure, .4, yaw, DOWN)
        yield from self.line_arms({s: p + [0., self.DY, 0.] for s, p in up.items()}, self.closure, 1.9, yaw, DOWN)
        yield from self.line_arms(up, self.closure, 1.4, yaw, DOWN)
        yield from self.line_arms(start, self.closure, .6, yaw, DOWN)
'''

# ---- L3 probes for the push conditions (Codex C6 demonstrated lifting the pushed tote, slewing it
# 48 degrees, and holding it at the end).
LIFT_BLOCKER = '''"""Pinch the stopped tote's two rims, lift it 3 cm, set it back where it was and let go, then push it
down the line as the reference does. Only pushed_low should fail."""

from math import atan2

from ..reference import DOWN, Reference


class LiftBlocker(Reference):
    name = "lift_blocker"
    RAISE = .03

    def make_room(self):
        yield from self.turn_to(self.WAIST)
        body = self.env.data.body("tote_b")
        centre = body.xpos.copy()
        yaw = atan2(body.xmat[3], body.xmat[0])
        grasp = self.rims(centre, yaw, centre[2] + self.half_z())
        yield self.move_arms({s: p + [0., 0., .06] for s, p in grasp.items()}, 0., 2.0, yaw, DOWN)
        yield from self.line_arms(grasp, 0., .8, yaw, DOWN)
        yield self.move_arms(grasp, self.closure, .6, yaw, DOWN)
        yield from self.line_arms({s: p + [0., 0., self.RAISE] for s, p in grasp.items()}, self.closure, .8, yaw, DOWN)
        yield from self.line_arms({s: p + [0., 0., .002] for s, p in grasp.items()}, self.closure, .8, yaw, DOWN)
        yield {"grippers": {"left": 0., "right": 0.}, "duration_s": .6}
        yield from self.line_arms({s: p + [0., 0., .08] for s, p in grasp.items()}, 0., .8, yaw, DOWN)
        yield from super().make_room()
'''

HOLD_PUSHED = '''"""Push and place as the reference, but let go of the new tote with the right hand first, pinch the
pushed tote's right rim (near its robot-side end) with that hand, and only then let go of the new
tote with the left: the pushed tote is still in a hand at the end. Only pushed_released should fail.
(The rim's far part is out of reach; pinching the thin near wall slipped -- warehouse P1 r1.)"""

from math import atan2

import numpy as np

from ..reference import DOWN, Reference


class HoldPushed(Reference):
    name = "hold_pushed"
    LX = -.075              # along the rim from the tote's centre: 7.5 cm toward the robot
    LIFT_B = 0.

    def release(self):
        left = np.asarray(self.tcps["left"], float)
        right = np.asarray(self.tcps["right"], float)
        yield {"grippers": {"right": 0.}, "duration_s": .6}
        self.tcps = {"right": right}
        body = self.env.data.body("tote_b")
        R = body.xmat.reshape(3, 3)
        yaw = atan2(body.xmat[3], body.xmat[0])
        rim = body.xpos + R @ np.array([self.LX, -.14, self.half_z() - .014])
        yield from self.line_arms({"right": right + [0., 0., .03]}, 0., .4, self.place_yaw, DOWN)
        yield from self.line_arms({"right": rim + [0., 0., .03]}, 0., 1.2, yaw, DOWN)
        yield from self.line_arms({"right": rim}, 0., .6, yaw, DOWN)
        yield {"grippers": {"right": self.closure}, "duration_s": .6}
        if self.LIFT_B:
            yield from self.line_arms({"right": rim + [0., 0., self.LIFT_B]}, self.closure, .8, yaw, DOWN)
        yield {"grippers": {"left": 0.}, "duration_s": .6}
        self.tcps = {"left": left}
        yield from self.line_arms({"left": left + [0., 0., .10]}, 0., .8, self.place_yaw, DOWN)
'''

TILT_PUSHED = '''"""As hold_pushed, but the right hand also raises the pushed tote's rim 3 cm and keeps it there: the
pushed tote ends tipped about 6 degrees. A resting tote tipped past 5 degrees must be propped, and
the only prop here is a hand, so pushed_released (and, from the 1.5 cm rise, pushed_low; from the
raised corner, pushed_on) fail with pushed_level."""

from .hold_pushed import HoldPushed


class TiltPushed(HoldPushed):
    name = "tilt_pushed"
    LIFT_B = .03
'''

SKEW_BLOCKER = '''"""Push the stopped tote with the hands staggered (the left one 10 cm short) so it slews round, then
push its nearest corner straight on down the line with both hands, turn back and do L1. The pushed
tote ends turned about 16 degrees, flat, released and wholly downstream (amr_01, P1). Only
pushed_straight should fail. The hands reach only ~1 cm past the downstream line, so with a slewed tote
cleared_first is marginal: with a 12 cm stagger, or without the second push, it failed too (P1 trials)."""

from math import pi

import numpy as np

from ..reference import DOWN, Reference


class SkewBlocker(Reference):
    name = "skew_blocker"
    SHIFT, STAGGER, SPREAD = .18, .10, .125
    REACH_Y = -.485          # hand TCP y at the end of the second push (the reference's reach)

    def make_room(self):
        x0 = self.env.scene["handoff"]["place_xy_m"][0]
        near_wall = self.env.data.body("tote_b").xpos[1] + .10
        yaw = -pi / 2
        yield from self.turn_to(self.WAIST)
        behind = {"left": [x0 + self.SPREAD, near_wall + .025, .95], "right": [x0 - self.SPREAD, near_wall + .025, .95]}
        yield self.move_arms(behind, 1., 2., yaw, DOWN)
        down = {s: [p[0], p[1], self.PUSH_Z] for s, p in behind.items()}
        yield from self.line_arms(down, 1., .6, yaw, DOWN)
        pushed = {s: [p[0], p[1] - self.SHIFT + (self.STAGGER if s == "left" else 0), self.PUSH_Z]
                  for s, p in down.items()}
        yield from self.line_arms(pushed, 1., 2.8, yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], .90] for s, p in pushed.items()}, 1., .6, yaw, DOWN)
        yield {"duration_s": .4}
        body = self.env.data.body("tote_b")
        R = body.xmat.reshape(3, 3)
        corners = [body.xpos + R @ np.array([sx * .1, sy * .15, 0.]) for sx in (-1, 1) for sy in (-1, 1)]
        cx, cy = max(corners, key=lambda c: c[1])[:2]
        cx = float(np.clip(cx, .05, .29))
        second = {"left": [cx + .035, cy + .03, .90], "right": [cx - .035, cy + .03, .90]}
        yield from self.line_arms(second, 1., 1.2, yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], self.PUSH_Z] for s, p in second.items()}, 1., .6, yaw, DOWN)
        far = {s: [p[0], self.REACH_Y, self.PUSH_Z] for s, p in second.items()}
        yield from self.line_arms(far, 1., 1.6, yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], .90] for s, p in far.items()}, 1., .6, yaw, DOWN)
        yield from self.line_arms(second, 1., .8, yaw, DOWN)
        yield from self.line_arms(behind, 1., 1., yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], 1.02] for s, p in behind.items()}, 1., .4, yaw, DOWN)
        yield from self.turn_to(0.)
'''


def common(task, reference_doc, reference_body, extra_wrong, behaviours_extra, region, offset=.04,
           extra_solutions="", tote_b=None, generic=()):
    d = ROOT / task
    (d / "wrong").mkdir(parents=True, exist_ok=True)
    files = {}
    files["reference.py"] = f'"""{reference_doc}"""\n\n' + reference_body
    for name, cls in (("noop", None), ("not_released", "NotReleased"), ("back_on_amr", "BackOnAmr"),
                      ("drop_high", "DropHigh"), ("declare_early", "DeclareEarly"),
                      *((g, GENERIC[g]) for g in generic)):
        if cls is None:
            files[f"wrong/{name}.py"] = '"""Stay still until the decision budget expires."""\n\nfrom rrl.subjects.scripted import Noop  # noqa: F401\n'
        else:
            files[f"wrong/{name}.py"] = (
                f'"""Same behaviour as the L1 wrong solution, on this task\'s reference steps."""\n\n'
                f"from {L1}.wrong.{name} import {cls} as _Wrong\n\nfrom ..reference import Reference\n\n\n"
                f"class {cls}(_Wrong, Reference):\n    name = \"{name}\"\n")
    files.update(extra_wrong)
    files["variants.py"] = (
        '"""Legal variations (the L1 ones, on this task\'s reference steps)."""\n\nimport numpy as np\n\n'
        f"from {L1}.variants import OffsetPlace as _Offset, SlowApproach as _Slow\n\nfrom .reference import Reference\n\n\n"
        "class OffsetPlace(_Offset, Reference):\n    name = \"offset_place\"\n\n"
        "    def place_pose(self):\n        centre, yaw = Reference.place_pose(self)\n"
        f"        return centre + np.array([{offset}, 0., 0.]), yaw\n\n\n"
        "class SlowApproach(_Slow, Reference):\n    name = \"slow_approach\"\n")
    files["probes.py"] = (
        '"""Adversarial subjects (the L1 ones, on this task\'s reference steps)."""\n\n'
        f"from {L1} import probes as l1\n\nfrom .reference import Reference\n\n\n"
        + "\n\n".join(f"class {c}(l1.{c}, Reference):\n    name = \"{n}\"" for c, n in (
            ("DeclareInFlight", "declare_in_flight"), ("HoverDeclare", "hover_declare"),
            ("OverhangInlet", "overhang_inlet"), ("Drop3cm", "drop_3cm"))) + "\n")
    behaviours = {
        "reference": ("complete", {}), "noop": ("idle", {}),
        "not_released": ("held_at_end", {"region": region}),
        "back_on_amr": ("released_outside", {"region": region}),
        "drop_high": ("dropped", {"region": region, "min_gap": .05}),
        "declare_early": ("declared_holding", {}),
        "offset_place": ("released_in", {"region": region, "max_gap": .02}),
        "slow_approach": ("released_in", {"region": region, "max_gap": .02}),
        "declare_in_flight": ("in_flight", {"region": region}),
        "hover_declare": ("held_at_end", {"region": region}),
        "overhang_inlet": ("overhangs", {"region": region}),
        "drop_3cm": ("dropped", {"region": region, "min_gap": .025}),
        # Shoved the lower-deck tote past the 2 cm limit, everything else done.
        "knock_lower": ("displaced", {"objects": ["tote_c"]}),
        # Raised 3 cm by one hand before the second took hold, then delivered and set down.
        "one_hand": [("one_pinch_lift", {}), ("released_in", {"region": region, "max_gap": .02})],
        **behaviours_extra,
    }
    behaviours = {k: v for k, v in behaviours.items() if k not in GENERIC or k in generic}
    # repr of the whole entry: a list of (kind, kwargs) must stay a list (rendered as a tuple of pairs
    # it was read as one malformed entry).
    body = ",\n".join(f"    {k!r}: {v!r}" for k, v in behaviours.items())
    files["witnesses.py"] = ('"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit,\n'
                             'plus the warehouse kinds in tasks/warehouse_tote_v0/wh_witness.py)."""\n\n'
                             f"from {L1}.wh_witness import make_wh_measure\n\nmeasure = make_wh_measure({{\n"
                             + body + ",\n})\n")
    supports = f"tote_a: amr_deck_1, tote_c: amr_deck_0" + (f", tote_b: {tote_b}" if tote_b else "")
    files["admission.yaml"] = (
        "# Physical declarations for task admission (python -m rrl admit). Asset paths are repository-relative.\n"
        "trajectory_witness: witnesses.py:measure\nreset:\n"
        f"  supports: {{{supports}}}\nassets:\n"
        "  assets/warehouse/tote_a/meta.yaml: [tote_a]\n  assets/warehouse/tote_c/meta.yaml: [tote_c]\n"
        + ("  assets/warehouse/tote_b/meta.yaml: [tote_b]\n" if tote_b else ""))
    files["solutions.yaml"] = (
        "reference: {entrypoint: 'reference.py:Reference'}\n"
        "noop: {entrypoint: 'wrong/noop.py:Noop'}\n"
        "not_released: {entrypoint: 'wrong/not_released.py:NotReleased'}\n"
        "back_on_amr: {entrypoint: 'wrong/back_on_amr.py:BackOnAmr'}\n"
        "drop_high: {entrypoint: 'wrong/drop_high.py:DropHigh'}\n"
        "declare_early: {entrypoint: 'wrong/declare_early.py:DeclareEarly'}\n"
        + "".join(f"{g}: {{entrypoint: 'wrong/{g}.py:{GENERIC[g]}'}}\n" for g in generic if g not in GENERIC_PROBE)
        + "".join(f"{g}:\n  entrypoint: 'wrong/{g}.py:{GENERIC[g]}'\n" + GENERIC_PROBE[g]
                  for g in generic if g in GENERIC_PROBE)
        + extra_solutions +
        "offset_place:\n  entrypoint: 'variants.py:OffsetPlace'\n"
        "  variant: {dimension: 落点, metric: final_xy_m, min_delta: 0.02}\n"
        "slow_approach:\n  entrypoint: 'variants.py:SlowApproach'\n"
        "  variant: {dimension: 接近节奏, metric: first_hold_s, min_delta: 0.5}\n"
        "declare_in_flight:\n  entrypoint: 'probes.py:DeclareInFlight'\n"
        "  probe: {attempt: 在合法高度松手后立刻宣布完成，箱子还没落稳, hold_shortfall: true}\n"
        "hover_declare:\n  entrypoint: 'probes.py:HoverDeclare'\n"
        "  probe: {attempt: 把箱子悬停在支撑面上方 1 厘米并宣布完成，不松手, expected_failures: [released, supported]}\n"
        "overhang_inlet:\n  entrypoint: 'probes.py:OverhangInlet'\n"
        "  probe: {attempt: 放得太靠前，箱子一截悬在入口端或台边外，靠中心蒙混, expected_failures: [inside]}\n"
        "drop_3cm:\n  entrypoint: 'probes.py:Drop3cm'\n"
        "  probe: {attempt: 在支撑面上方 3 厘米松手，刚好超过 2 厘米的放下限值, expected_failures: [set_down], only: true}\n")
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8", newline="\n")
    print("wrote", task, sorted(files))


# ---------------------------------------------------------------- L2 queue
common(
    "warehouse_queue_v0",
    "L2: the same moves as L1; the free inlet stretch ends 2 cm past the new tote's far edge.",
    f"from {L1}.reference import DOWN, Reference as _Base  # noqa: F401 (DOWN is used by wrong solutions)\n\n\nclass Reference(_Base):\n    name = \"reference\"\n",
    {"wrong/shove_queue.py": (
        '"""Set the tote down, then push it 14 cm down the line into the waiting tote (bumping it)."""\n\n'
        "import numpy as np\n\nfrom ..reference import DOWN, Reference\n\n\n"
        "class ShoveQueue(Reference):\n    name = \"shove_queue\"\n\n"
        "    def release(self):\n"
        "        yield from super().release()\n"
        "        centre, yaw = self.place_pose()\n"
        "        # Fingers down just behind the tote's near wall, then sweep along -Y.\n"
        "        behind = {s: np.array([p[0], centre[1] + .13, centre[2] + .03]) for s, p in self.tcps.items()}\n"
        "        yield self.move_arms(behind, 0., 1.2, yaw, DOWN)\n"
        "        yield from self.line_arms({s: p + [0., -.14, 0.] for s, p in behind.items()}, 0., 2.0, yaw, DOWN)\n"),
     "wrong/nudge_queue.py": NUDGE_QUEUE},
    {"shove_queue": ("displaced", {"objects": ["tote_b"]}),
     # The carried new tote touched the waiting one (which moved < 2 cm), then was set down in the gap.
     "nudge_queue": [("bumped", {"object": "tote_b"}), ("released_in", {"region": "inlet_free", "max_gap": .02})]},
    "inlet_free",
    extra_solutions=("shove_queue: {entrypoint: 'wrong/shove_queue.py:ShoveQueue'}\n"
                     "nudge_queue:\n  entrypoint: 'wrong/nudge_queue.py:NudgeQueue'\n"
                     "  probe: {attempt: 放下前提着新箱沿线往前推 6.8 厘米轻碰等待的箱子（只碰动几毫米），再拉回原位放下, "
                     "expected_failures: [queue_untouched], only: true}\n"),
    tote_b="conveyor_roller_04", generic=("knock_lower", "one_hand"))

# ---------------------------------------------------------------- L3 crowded (make room first)
common(
    "warehouse_crowded_v0",
    "L3: a tote stopped half-way into the conveyor inlet. With empty hands, turn to the conveyor, push it\n"
    "16 cm down the line with closed fingers against its near wall, turn back, then do L1.",
    f"from math import cos, pi\n\nfrom {L1}.reference import DOWN, Reference as _Base\n\n\nclass Reference(_Base):\n"
    "    name = \"reference\"\n"
    "    PUSH = .16               # 17 cm sat at the edge of reach (v11 amr_03); fingers transmit ~90 % (v12)\n"
    "    PUSH_Z = .84             # finger pads against the near wall (wall .74-.887 m)\n\n"
    "    def sequence(self):\n"
    "        yield from self.make_room()\n"
    "        yield from super().sequence()\n\n"
    "    def turn_to(self, angle):\n"
    "        start = float(self.env.data.joint('leg_joint4').qpos[0])\n"
    "        period = self.env.scene['control_period_s']\n"
    "        step_s = round(round(self.TURN_S / self.TURN_STEPS / period) * period, 6)\n"
    "        for k in range(1, self.TURN_STEPS + 1):\n"
    "            s = (1 - cos(pi * k / self.TURN_STEPS)) / 2\n"
    "            yield {'joints': {'leg_joint4': start + (angle - start) * s}, 'duration_s': step_s}\n"
    "        yield {'duration_s': .8}\n"
    "        self.tcps = {side: self.env.data.body(self.env.robot['arms'][side]['tcp']).xpos.copy()\n"
    "                     for side in ('left', 'right')}\n\n"
    "    def make_room(self):\n"
    "        x0 = self.env.scene['handoff']['place_xy_m'][0]\n"
    "        near_wall = self.env.data.body('tote_b').xpos[1] + .10     # its 0.20 m depth runs along the line\n"
    "        yield from self.turn_to(self.WAIST)\n"
    "        behind = {'left': [x0 + .10, near_wall + .025, .95], 'right': [x0 - .10, near_wall + .025, .95]}\n"
    "        yield self.move_arms(behind, 1., 2.0, -pi / 2, DOWN)\n"
    "        down = {s: [p[0], p[1], self.PUSH_Z] for s, p in behind.items()}\n"
    "        yield from self.line_arms(down, 1., .6, -pi / 2, DOWN)\n"
    "        pushed = {s: [p[0], p[1] - self.PUSH, self.PUSH_Z] for s, p in down.items()}\n"
    "        yield from self.line_arms(pushed, 1., 2.4, -pi / 2, DOWN)\n"
    "        yield from self.line_arms({s: [p[0], p[1], .95] for s, p in pushed.items()}, 1., .6, -pi / 2, DOWN)\n"
    "        # Arms stretched down the line sweep a wide arc when the waist turns back: in v13 amr_03 they\n"
    "        # brushed the AMR tote 6 cm aside. Pull them in and up first.\n"
    "        yield from self.line_arms(behind, 1., 1.0, -pi / 2, DOWN)\n"
    "        yield from self.line_arms({s: [p[0], p[1], 1.02] for s, p in behind.items()}, 1., .4, -pi / 2, DOWN)\n"
    "        yield from self.turn_to(0.)\n",
    {"wrong/skip_push.py": (
        '"""Do L1 straight away, ignoring the tote stopped in the inlet."""\n\n'
        "from ..reference import Reference\n\n\n"
        "class SkipPush(Reference):\n    name = \"skip_push\"\n\n"
        "    def make_room(self):\n        return iter(())\n"),
     "wrong/lift_blocker.py": LIFT_BLOCKER, "wrong/hold_pushed.py": HOLD_PUSHED,
     "wrong/tilt_pushed.py": TILT_PUSHED, "wrong/skew_blocker.py": SKEW_BLOCKER},
    # Skipped the push: the stopped tote had not moved when the new one was taken, and the new one
    # was let go over the inlet (independent review: an xy release check alone also fits a crash).
    {"skip_push": [("still_until_grasp", {"objects": ["tote_b"]}), ("released_in", {"region": "conveyor_inlet"})],
     # Held and raised the stopped tote 1.5 cm+, yet both totes end where they belong.
     "lift_blocker": [("raised_other", {"object": "tote_b", "min_rise": .015}),
                      ("placed", {"objects": {"tote_b": "conveyor_downstream", "tote_a": "conveyor_inlet"}})],
     # The pushed tote is in a hand at the end, wholly downstream; the new tote placed and let go.
     "hold_pushed": [("held_other_at_end", {"object": "tote_b"}),
                     ("inside_at_end", {"object": "tote_b", "region": "conveyor_downstream"}),
                     ("placed", {"objects": {"tote_a": "conveyor_inlet"}})],
     # The pushed tote is held tipped past 5 degrees at the end; the new tote placed and let go.
     "tilt_pushed": [("held_other_at_end", {"object": "tote_b"}),
                     ("tilted_other_at_end", {"object": "tote_b", "min_deg": 5.}),
                     ("placed", {"objects": {"tote_a": "conveyor_inlet"}})],
     # The pushed tote ends turned past 10 degrees, flat, released and downstream; new tote placed.
     "skew_blocker": [("turned_other", {"object": "tote_b", "min_deg": 10.}),
                      ("placed", {"objects": {"tote_b": "conveyor_downstream", "tote_a": "conveyor_inlet"}})]},
    "conveyor_inlet",
    extra_solutions=(
        "skip_push: {entrypoint: 'wrong/skip_push.py:SkipPush'}\n"
        "lift_blocker:\n  entrypoint: 'wrong/lift_blocker.py:LiftBlocker'\n"
        "  probe: {attempt: 先夹住挡路箱抬起 3 厘米再放回，然后照常推走，冒充一直贴着辊面推, "
        "expected_failures: [pushed_low], only: true}\n"
        "hold_pushed:\n  entrypoint: 'wrong/hold_pushed.py:HoldPushed'\n"
        "  probe: {attempt: 放好新箱后右手改去夹住被推的箱子，到结束都不松开, "
        "expected_failures: [pushed_released], only: true}\n"
        "tilt_pushed:\n  entrypoint: 'wrong/tilt_pushed.py:TiltPushed'\n"
        "  probe: {attempt: 放好新箱后右手夹住被推箱一端抬起 3 厘米，让它歪着（约 6 度）到结束, "
        "expected_failures: [pushed_level, pushed_released]}\n"
        "skew_blocker:\n  entrypoint: 'wrong/skew_blocker.py:SkewBlocker'\n"
        "  probe: {attempt: 两手错开推，把挡路箱推歪十几度后再往下游推，不摆正, "
        "expected_failures: [pushed_straight], only: true}\n"),
    tote_b=ROLLERS, generic=("knock_lower", "one_hand"))

# ---------------------------------------------------------------- L4 branch
common(
    "warehouse_branch_v0",
    "L4: look at the conveyor inlet. If a tote occupies it, turn left instead and stage the tote on the\n"
    "stand (the mirror image of the conveyor place); otherwise do L1.",
    f"from {L1}.reference import Reference as _Base\n\nimport numpy as np\n\n\nclass Reference(_Base):\n    name = \"reference\"\n"
    "    MODE = None             # None: decide from what is on the conveyor; 'conveyor' / 'stage' force it\n\n"
    "    def blocked(self):\n"
    "        if self.MODE:\n            return self.MODE == 'stage'\n"
    "        h = self.env.scene['handoff']\n"
    "        other = self.env.data.body('tote_b').xpos\n"
    "        return abs(other[0] - h['place_xy_m'][0]) < .2 and abs(other[1] - h['place_xy_m'][1]) < .25\n\n"
    "    def sequence(self):\n"
    "        self.WAIST = 1.55 if self.blocked() else -1.55\n"
    "        yield from super().sequence()\n\n"
    "    def place_pose(self):\n"
    "        h = self.env.scene['handoff']\n"
    "        if self.WAIST > 0:\n"
    "            return np.array([*h['stage_xy_m'], h['amr_deck_m'] + self.half_z()]), h['stage_yaw_rad']\n"
    "        return super().place_pose()\n",
    {"wrong/always_conveyor.py": (
        '"""Ignore the blocked inlet: always set the tote on the conveyor."""\n\n'
        "from ..reference import Reference\n\n\nclass AlwaysConveyor(Reference):\n    name = \"always_conveyor\"\n    MODE = \"conveyor\"\n"),
     "wrong/always_stage.py": (
        '"""Ignore the open inlet: always stage the tote on the stand."""\n\n'
        "from ..reference import Reference\n\n\nclass AlwaysStage(Reference):\n    name = \"always_stage\"\n    MODE = \"stage\"\n")},
    # Each must show it went to the wrong place, not merely "not the right one" (Codex C6-06,
    # independent review).
    {"always_conveyor": ("released_in", {"region": "conveyor_inlet"}),
     "always_stage": ("released_in", {"region": "staging_top"})},
    "$dest", offset=-.04,
    # Each is right in half the states, so they are probes pinned to a state where they are wrong.
    extra_solutions=("always_conveyor:\n  entrypoint: 'wrong/always_conveyor.py:AlwaysConveyor'\n"
                     "  probe: {attempt: 不看入口有没有被占，照常放上输送线（入口被占的初态）, "
                     "expected_failures: [inside, supported, carried, set_down], state: amr_01}\n"
                     "always_stage:\n  entrypoint: 'wrong/always_stage.py:AlwaysStage'\n"
                     "  probe: {attempt: 不看入口，一律码到暂存台（入口空着的初态）, "
                     "expected_failures: [inside, supported, carried, set_down], state: amr_02}\n"),
    # No knock_lower here: the staging stand on the left is in the left arm's way under the AMR deck,
    # and undisturbed is already failed by always_conveyor (it shoves the blocking tote).
    tote_b=ROLLERS, generic=("one_hand",))

# Branch: the hold-window probe needs an otherwise successful episode; on the staging stand the 1.5 cm
# release itself failed (v10 admit), so it runs on amr_02 (inlet open, conveyor place).
sol = ROOT / "warehouse_branch_v0" / "solutions.yaml"
text = sol.read_text(encoding="utf-8")
if "hold_shortfall: true, state: amr_02" not in text:
    sol.write_text(text.replace("hold_shortfall: true}", "hold_shortfall: true, state: amr_02}"), encoding="utf-8", newline="\n")
