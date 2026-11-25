"""Write the code files of the three harder warehouse tasks (run locally; plain file writing)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "tasks"   # this file: <repo>/scenes/warehouse_v0/gen/
L1 = "tasks.warehouse_tote_v0"
ROLLERS = "[" + ", ".join(f"conveyor_roller_{i:02d}" for i in range(16)) + "]"


def common(task, reference_doc, reference_body, extra_wrong, behaviours_extra, region, offset=.04,
           extra_solutions="", tote_b=None):
    d = ROOT / task
    (d / "wrong").mkdir(parents=True, exist_ok=True)
    files = {}
    files["reference.py"] = f'"""{reference_doc}"""\n\n' + reference_body
    for name, cls in (("noop", None), ("not_released", "NotReleased"), ("back_on_amr", "BackOnAmr"),
                      ("drop_high", "DropHigh"), ("declare_early", "DeclareEarly")):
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
        **behaviours_extra,
    }
    body = ",\n".join(f"    {k!r}: ({v[0]!r}, {v[1]!r})" for k, v in behaviours.items())
    files["witnesses.py"] = ('"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""\n\n'
                             "from rrl.admission.kit import make_measure\n\nmeasure = make_measure({\n" + body + ",\n})\n")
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
        "        yield from self.line_arms({s: p + [0., -.14, 0.] for s, p in behind.items()}, 0., 2.0, yaw, DOWN)\n")},
    {"shove_queue": ("displaced", {"objects": ["tote_b"]})},
    "inlet_free",
    extra_solutions="shove_queue: {entrypoint: 'wrong/shove_queue.py:ShoveQueue'}\n",
    tote_b="conveyor_roller_04")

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
        "    def make_room(self):\n        return iter(())\n")},
    # Skipped the push: the stopped tote had not moved when the new one was taken, and the new one
    # was let go over the inlet (independent review: an xy release check alone also fits a crash).
    {"skip_push": [("still_until_grasp", {"objects": ["tote_b"]}), ("released_in", {"region": "conveyor_inlet"})]},
    "conveyor_inlet",
    extra_solutions="skip_push: {entrypoint: 'wrong/skip_push.py:SkipPush'}\n",
    tote_b=ROLLERS)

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
    tote_b=ROLLERS)

# Branch: the hold-window probe needs an otherwise successful episode; on the staging stand the 1.5 cm
# release itself failed (v10 admit), so it runs on amr_02 (inlet open, conveyor place).
sol = ROOT / "warehouse_branch_v0" / "solutions.yaml"
text = sol.read_text(encoding="utf-8")
if "hold_shortfall: true, state: amr_02" not in text:
    sol.write_text(text.replace("hold_shortfall: true}", "hold_shortfall: true, state: amr_02}"), encoding="utf-8", newline="\n")
