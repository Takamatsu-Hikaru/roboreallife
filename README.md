# RoboRealLife

**A SWE-bench-style benchmark for robot deployment.** Each task is rebuilt from a real robot deployment or vendor demo (pharmacy picking, convenience-store restocking, parcel induction, bolt sorting, warehouse totes, household tidying) as a reproducible MuJoCo simulation. A candidate (an LLM agent, a VLA or any control program) sees only what a robot would see — the instruction, three RGB cameras, proprioception and camera calibration — and must output ordinary arm/gripper actions. We report success, time and inference cost per success.

The part we care most about is that **a task's verdict can be trusted**: every task goes through an admission procedure that tries to break its own judge before any candidate is scored.

[中文说明见下](#中文)

## What is in the repository

| | |
|---|---|
| `rrl/` | simulator layer (MuJoCo), controllers (end-effector / joint), recorder, judge, admission, metrics, reports |
| `scenes/` | pharmacy, cooler-corridor store, store front counter, warehouse, parcel station, bolt sorting, two household kitchens, robot work cells and smoke tests |
| `tasks/` | 35 task packages, 31 of them graded L1–L4; each has frozen initial states, a scripted reference, wrong solutions, adversarial probes, legal variants and trajectory witnesses |
| `assets/` | procedurally built objects and fixtures (each folder carries its own `LICENSE`); robot models are downloaded from their official sources at build time |
| `candidate_kit/` | the candidate interface: client library, protocol description, runnable example |
| `studio/` | local web viewer for runs, replays and reference-photo comparison |
| `tools/` | build, freeze, admission-coverage and diagnostic scripts |
| `docs/` | design documents (index below) |

Robots: Galbot One (main), Galaxea R1 Lite, AgileX PiPER-X, Unitree G1.

## Candidate interface

A submission is a directory with `program.yaml` and an entry script. The runner starts it as a **separate process** and exchanges one JSON line per decision:

- in: instruction, simulated time, feedback on the previous action, joint angles and gripper openings, camera intrinsics/extrinsics, robot base pose, and three RGB images (head 640×480, both wrists 320×240);
- out: an end-effector or joint-space action, or `done`;
- never given: object poses, object lists, depth, the simulator, the task package or the judge.

```sh
python -m rrl run-batch --task tasks/home_tea_return_v0 --subject program:candidate_kit/examples/look -o out/look
```

Protocol and fields: [candidate_kit/README.md](candidate_kit/README.md). The scripted references read privileged state and only prove that a task is feasible; they are not a candidate baseline.

## Task admission

A task enters the benchmark only if `python -m rrl admit --task tasks/<task> -o <dir>` exits 0 and `python -m tools.admit_coverage <dir>` reports `uncovered: none`. Admission checks that:

1. every success condition quotes the instruction or the real-world case card it comes from;
2. doing nothing fails, and the reference succeeds on every frozen initial state;
3. legal variations (placing 1 cm off, moving slower) still succeed;
4. each declared wrong solution (wrong slot, never releasing, dropping from height, declaring early, knocking a neighbour, …) fails for exactly the declared reasons, with trajectory evidence that it really did the wrong thing;
5. **every success condition is broken on its own by at least one non-trivial wrong solution or adversarial probe** — a condition nothing can break is a hole in the judge;
6. the candidate's observation contains no privileged state;
7. initial states reproduce exactly (hash-frozen), independent of process and episode history, with the declared physics parameters;
8. anti-cheat probes (declaring done mid-flight, while hovering, during landing, …) fail.

`tools/all_tests.sh` rebuilds every scene and task and fails if anything differs from the committed files.

Details: [docs/admission.md](docs/admission.md) · formats: [docs/formats.md](docs/formats.md) · one task family with its full design and the changes made during admission: [docs/tasks-household-h1.md](docs/tasks-household-h1.md).

## Setup

Python 3.12 on x86_64. The pinned environment is in `requirements.txt`; initial-state hashes are only guaranteed with these versions (on another MuJoCo build, re-freeze with `tools/freeze_initial_states` and re-admit).

```sh
uv venv --python 3.12.12 env && uv pip install -r requirements.txt
python -m rrl run-batch --task tasks/pharmacy_pick_v0 --subject reference -o out/pharmacy_ref
python -m rrl admit --task tasks/pharmacy_pick_v0 -o out/pharmacy_admit --workers 8
```

Admission and rendering are CPU-heavy; we run them on a Linux cluster (`tools/moore.ps1` is our launcher; adapt node names and paths to yours).

## Status

Research preview: interfaces and task packages may still change. Most documentation is in Chinese.

## License

Code: [Apache-2.0](LICENSE). Assets: the `LICENSE` file in each `assets/` folder. Robot models keep the licenses of their upstream sources (linked from `assets/robots/*/README.md`).

---

## 中文

RoboRealLife 从真实机器人部署和厂商演示出发（药店取药、便利店补货、快递供件、螺栓分拣、仓储周转箱、家居整理），把任务重建成可复现的 MuJoCo 仿真题。考生（大模型智能体、VLA 或任意控制程序）只拿到机器人能拿到的信息：题面、三路 RGB 相机、本体关节角和相机标定，输出普通的手臂/夹爪动作。我们统计成功率、用时和每次成功的推理成本。

我们最看重**判定可信**：每道题入库前，先用错误解和对抗探针去打它自己的判定；每一条成功条件都必须能被单独打破，打不破的就是判定漏洞。准入项目见上文 “Task admission” 和 [docs/admission.md](docs/admission.md)。

文档索引：

- [任务入库：检查项与写法](docs/admission.md)
- [离线评测格式：任务包与轨迹](docs/formats.md)
- [家居题 L1–L4 设计](docs/tasks-household-h1.md) · [家居流程](docs/household-workflows.md)
- [便利店 v1 题目](docs/tasks-store-v1.md) · [仓储题目](docs/tasks-warehouse-v0.md)
- [仿真层与控制接口](docs/sim-step1a.md) · [药店场景](docs/sim-step1b.md) · [参考解与错解](docs/sim-step1c.md)
- [机器人模型接入](docs/robot-profiles.md) · [Studio 本地查看器](docs/studio.md)
- [设计决策记录](docs/decisions.md) · [总体规格](SPEC.md)
