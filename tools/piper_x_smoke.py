"""Run PiPER-X's draft tabletop pick-and-place through the native RRL episode runner."""

import argparse
import json
from pathlib import Path

import yaml

from rrl.runner import run_episode
from rrl.sim.env import Env, generate_manifest
from rrl.subjects.scripted import Scripted
from tools.robot_profile import check_profile


REPO = Path(__file__).resolve().parents[1]
OBJECT = "test_block"
SOURCE = (0.37, 0.0)
DESTINATION = (0.37, 0.14)
HALF_SIZE = (0.02, 0.018, 0.027)
INSTRUCTION = "夹起橙色试块并放稳在蓝色接收垫上，然后松开夹爪。"
FIXTURE = """<mujoco model="piper_x_tabletop">
  <option timestep=".002" integrator="implicitfast" cone="elliptic" impratio="8"/>
  <statistic center=".26 0 .1" extent="1.1"/>
  <visual><headlight active="false"/></visual>
  <worldbody>
    <light name="bench_key" type="spot" pos=".25 -.7 1.5" dir="0 .4 -1"
           intensity="245000" diffuse="1 .94 .86" cutoff="65" bulbradius=".18"/>
    <light name="bench_fill" type="spot" pos="-.6 .72 1.1" dir=".5 -.55 -1"
           intensity="138000" diffuse=".82 .91 1" cutoff="72" castshadow="false"/>
    <light name="back_wall_wash" type="spot" pos=".64 -.14 .66" dir="-.2 .9 0"
           intensity="68000" diffuse=".89 .94 1" cutoff="68" castshadow="false"/>
    <geom name="table_top" type="box" pos=".23 0 -.025" size=".47 .36 .025"
          rgba=".48 .451 .400 1" friction=".7 .005 .0001"/>
    <geom name="table_support" type="box" pos=".24 0 -.40" size=".33 .28 .35"
          rgba=".26 .29 .29 1"/>
    <geom name="floor" type="plane" pos="0 0 -.75" size="2 2 .1" rgba=".56 .59 .60 1"/>
    <geom name="back_wall" type="box" pos=".26 .88 .38" size="1.35 .015 1.13"
          rgba=".58 .61 .62 1" contype="0" conaffinity="0"/>
    <geom name="receive_pad" type="box" pos=".37 .14 .003" size=".063 .046 .003"
          rgba=".17 .37 .48 1" friction=".85 .009 .0001"/>
    <body name="test_block" pos=".37 0 .027">
      <freejoint name="test_block_free"/>
      <geom name="test_block_shell" type="box" size=".02 .018 .027"
            rgba=".80 .33 .15 1" mass=".055" friction=".75 .006 .0001" condim="4"/>
    </body>
  </worldbody>
</mujoco>
"""


class Transfer(Scripted):
    name = "piper_x_transfer"
    control_mode = "ee_position"

    def reset(self, rng):
        super().reset(rng)
        self.commands = iter([
            self.move(SOURCE, 0.029, 1.6),
            self.move(SOURCE, 0.029, 0.2),
            {"grippers": {"right": 1.0}, "duration_s": 0.56},
            self.move(SOURCE, 0.115, 1.24),
            self.move(DESTINATION, 0.110, 1.1),
            self.move(DESTINATION, 0.038, 0.94),
            {"grippers": {"right": 0.0}, "duration_s": 0.7},
        ])

    @staticmethod
    def move(xy, z, duration):
        return dict(arm="right", position=[*xy, z], quat=[0, 0, 1, 0], duration_s=duration)

    def act(self, observation):
        feedback = observation.get("feedback")
        if feedback and not feedback["ok"]:
            raise RuntimeError(feedback["error"])
        return next(self.commands, {"done": True})


def write_task(directory):
    directory.mkdir(parents=True, exist_ok=True)
    fixture = directory / "fixture.xml"
    fixture.write_text(FIXTURE, encoding="utf-8")
    conditions = [
        dict(name="grasped", kind="was_grasped", params={"object": OBJECT}, basis="夹起橙色试块"),
        dict(name="lifted", kind="was_lifted", params={"object": OBJECT, "min_lift": .045}, basis="夹起橙色试块"),
        dict(name="placed", kind="inside_region", params={"object": OBJECT, "region": "destination", "margin": 0},
             basis="放稳在蓝色接收垫上"),
        dict(name="supported", kind="supported_by", params={"object": OBJECT, "surface": "pad_contact"},
             basis="放稳在蓝色接收垫上"),
        dict(name="settled", kind="at_rest", params={"object": OBJECT, "max_speed": .012}, basis="放稳"),
        dict(name="released", kind="not_held", params={"object": OBJECT}, basis="松开夹爪"),
    ]
    task = dict(
        id="piper_x_smoke", version="0.1.0", draft=True, level="L1", instruction=INSTRUCTION,
        case_card=dict(source=dict(company="AgileX Robotics", product="PiPER-X with AGX gripper",
                                   url="https://global.agilex.ai/products/piper-x-6-dof-robotic-arm-spherical-wrist",
                                   date="2026-11-26"),
                       evidence_level="demo", real_action="桌面工作站的单臂夹取转放。",
                       work_unit=INSTRUCTION, our_changes="仿真台面、接收垫和标准试块用于验证控制与接触接口。"),
        scene=dict(ref=fixture.relative_to(REPO).as_posix(), robot="assets/robots/piper_x/robot.yaml",
                   manifest="init_states.json", settle_steps=250, control_period_s=.02, render_mode="fast",
                   cameras={"head": {"width": 640, "height": 480}, "right_wrist": {"width": 320, "height": 240}},
                   initial_joints={"gripper_joint1": .05, "gripper_joint2": -.05},
                   layout_jitter_xy_m=0, objects=[{"name": OBJECT, "half_extents": list(HALF_SIZE)}],
                   regions={"destination": {"min": [.307, .094, .0055], "max": [.433, .186, .08]},
                            "pad_contact": {"min": [.307, .094, .006], "max": [.433, .186, .006]}},
                   surfaces={"pad_contact": "receive_pad"}),
        init_states=["tabletop_01"], target=OBJECT, conditions=conditions, stages=["grasped", "lifted", "placed"],
        success={"all": [row["name"] for row in conditions], "hold_s": .3},
        control_modes=["ee_position"], budget={"max_sim_s": 8.0, "max_decisions": 9, "max_cost_usd": 1.0},
        reference_solution="TODO internal smoke rollout",
        wrong_solutions=[{"path": "TODO no-op", "expected_failures": ["grasped", "lifted", "placed"]}],
    )
    (directory / "task.yaml").write_text(yaml.safe_dump(task, allow_unicode=True, sort_keys=False), encoding="utf-8")


def summarize(path):
    with path.open(encoding="utf-8") as source:
        rows = [json.loads(line) for line in source]
    frames = [row for row in rows if row["type"] == "frame"]
    verdict = json.loads((path.parent / "online-verdict.json").read_text(encoding="utf-8"))
    block = [frame["objects"][OBJECT]["pos"] for frame in frames]
    report = {
        "trace": path.as_posix(), "result": verdict, "end": rows[-1],
        "held_frames": sum(frame["holding_by"].get(OBJECT) == ["right"] for frame in frames),
        "peak_lift_m": max((pos[2] - block[0][2] for pos in block), default=0),
        "final_block_m": block[-1] if block else None,
    }
    (path.parent.parent / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return verdict["success"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", type=Path, default=REPO / "out/piper_x_smoke", help="new output inside the repository")
    args = parser.parse_args()
    output = args.o.resolve()
    if not output.is_relative_to(REPO) or output.exists():
        parser.error("output must be a new directory inside the repository")
    task = output / "task"
    write_task(task)
    generate_manifest(task)
    env = Env(task)
    print(json.dumps(check_profile(env.model, env.robot, env.scene["cameras"]), indent=2))
    trace = run_episode(task, Transfer(), "tabletop_01", 0, output)
    raise SystemExit(0 if summarize(trace) else 1)


if __name__ == "__main__":
    main()
