"""Run and time a live episode, and publish the verdict computed during play."""

import json
from contextlib import closing
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from time import monotonic
from urllib.parse import quote

import mujoco

from rrl import __version__
from rrl.judge import JUDGE_VERSION, judge
from rrl.judge.live import LiveJudge
from rrl.judge.timeline import write_timeline
from rrl.schema import check, integer
from rrl.sim.control import Controller
from rrl.sim.env import Env, SimFault, random_stream
from rrl.sim.recorder import Recorder, save_observation
from rrl.sim.render import Renderer
from rrl.subjects.scripted import Scripted
from rrl.task import load_task
from rrl.trace import Trace, _decision, write_trace


def _play(env, trace, records, subject, renderer, directory, live, timing, instruction_suffix):
    task = env.task
    recorder = Recorder(env)
    control = Controller(env, subject.control_mode)
    origin = monotonic()
    feedback = deadline = end = None
    dt = env.model.opt.timestep

    def check_prefix(row):
        start = monotonic()
        try:
            verdict = live.observe(row) if live is not None else judge(task, trace)
        finally:
            timing["judge_s"] += monotonic() - start
        if verdict is None or verdict["reason"] == "running":
            return None
        result = {"reason": verdict["reason"]}
        if verdict["fault_kind"]:
            result["fault_kind"] = verdict["fault_kind"]
        if verdict["budget_limits"]:
            result["limit"] = verdict["budget_limits"][0]
        return result

    def sample(force=False):
        nonlocal end
        t = round(env.data.time, 12)
        last_tick = round(t + dt, 12) > task.budget["max_sim_s"]
        boundary = round(t / dt) % control.substeps == 0 or (deadline is not None and t >= deadline)
        frame = recorder.sample(monotonic() - origin, force or last_tick or boundary)
        if frame is not None:
            records.append(frame)
            trace.frames.append(frame)
            end = check_prefix(frame)
        if end is None and last_tick:
            end = {"reason": "budget_exhausted", "limit": "max_sim_s"}
        return end is not None

    sample(force=True)
    cost = Decimal(0)
    while end is None:
        index = len(trace.decisions)
        if index >= task.budget["max_decisions"]:
            return {"reason": "budget_exhausted", "limit": "max_decisions"}
        if cost > 0 and cost >= Decimal(str(task.budget["max_cost_usd"])):
            return {"reason": "budget_exhausted", "limit": "max_cost_usd"}
        sim_time = trace.frames[-1]["sim_time"]
        start = monotonic()
        try:
            images = {name: renderer.render(name) for name in env.scene["cameras"]}
        finally:
            timing["render_s"] += monotonic() - start
        observation = dict(instruction=task.instruction + instruction_suffix, sim_time=sim_time, feedback=deepcopy(feedback),
                           proprioception=control.proprioception(),
                           spec={**control.spec(), "budget": task.budget.copy(), "cameras": renderer.specs()},
                           images=images)
        snapshot = save_observation(observation, directory, "images", index)
        start = monotonic() - origin
        try:
            action = subject.act(observation)
            finish = monotonic() - origin
            # Detach adapter-owned mutable values before the next act() call.
            action, usage = json.loads(json.dumps([action, subject.usage], allow_nan=False))
            done = isinstance(action, dict) and set(action) == {"done"} and action["done"] is True
            decision = dict(type="decision", index=index, input=snapshot, action=action, usage=usage,
                            sim_time=sim_time, wall_start=start, wall_end=finish, subject_done=done)
            _decision(decision, index)  # Apply the v1 wire checks before admitting the record.
        except Exception as exc:
            return dict(reason="fault", fault_kind="subject_crash", detail=str(exc),
                        failed_decision=dict(index=index, input=snapshot, sim_time=sim_time,
                                             wall_start=start, wall_end=monotonic() - origin))
        records.append(decision)
        trace.decisions.append(decision)
        if usage is not None:
            cost += Decimal(str(usage["usd"]))
        end = check_prefix(decision)
        if end:
            break
        if done:
            deadline = round(sim_time + task.hold_s, 12)
            while end is None:
                env.step()  # Keep the last servo command during the declaration window.
                sample()
        else:
            feedback = control.execute(action, sample)
            decision["feedback"] = feedback.copy()
            if end is None:
                sample(force=True)  # Every decision references the most recent physical state.
    return end


def run_episode(task_dir, subject, init_state, repeat, out_dir, *, judge_mode="incremental",
                task=None, instruction_suffix=""):
    """Publish one validated attempt at out_dir/<episode_id>/trace.jsonl."""
    started = monotonic()
    check(judge_mode in ("incremental", "prefix"), "unknown online judge mode")
    timing = dict(judge_mode=judge_mode, judge_s=0., render_s=0.)
    task = task or load_task(task_dir)
    integer(repeat, "repeat")
    check(init_state in task.init_states, "unknown init_state")
    check(subject.control_mode in task.control_modes, "control mode unavailable for task")
    scripted = isinstance(subject, Scripted)
    check(scripted == (subject.type == "scripted"), "only internal scripted subjects can bind the environment")
    episode_id = "__".join(quote(v, safe="") for v in (task.id, subject.name, subject.control_mode,
                                                       init_state, f"r{repeat}"))
    directory = Path(out_dir) / episode_id
    directory.mkdir(parents=True, exist_ok=False)
    header = dict(type="header", schema_version=1, episode_id=episode_id, task_id=task.id,
                  task_version=task.version, init_state=init_state, repeat_index=repeat,
                  subject=dict(type=subject.type, name=subject.name, privileged=scripted),
                  control_mode=subject.control_mode, clock_rule="paused_during_inference",
                  versions=dict(rrl=__version__, judge=JUDGE_VERSION, simulator=f"MuJoCo {mujoco.__version__}",
                                assets="unavailable before scene assembly"))
    trace, records = Trace(header, [], []), [header]
    live = LiveJudge(task, trace) if judge_mode == "incremental" else None
    try:
        env = Env(task_dir, task=task)
        header["versions"]["assets"] = env.asset_version
        header["init_state_hash"] = env.reset(init_state)
        if scripted:
            subject.bind(env)
        try:
            subject.reset(random_stream(repeat, "subject"))
        except Exception as exc:
            end = dict(reason="fault", fault_kind="subject_crash", detail=str(exc))
        else:
            with closing(Renderer(env)) as renderer:
                header["versions"]["render_backend"] = renderer.backend
                end = _play(env, trace, records, subject, renderer, directory, live, timing, instruction_suffix)
    except SimFault as exc:
        if getattr(exc, "actual_hash", None):
            header["init_state_hash"] = exc.actual_hash
        end = dict(reason="fault", fault_kind="sim", detail=str(exc))
    except Exception as exc:
        end = dict(reason="fault", fault_kind="infra", detail=f"{type(exc).__name__}: {exc}")
    path = directory / "trace.jsonl"
    trace.end = {"type": "end", **end}
    start = monotonic()
    verdict = live.result() if live is not None else judge(task, trace)
    timing["judge_s"] += monotonic() - start
    write_trace(path, [*records, trace.end])
    (directory / "online-verdict.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")
    try:  # replay aid for the studio; never affects the verdict
        write_timeline(task, trace, directory)
    except Exception as exc:
        (directory / "timeline.json").write_text(json.dumps({"error": f"{type(exc).__name__}: {exc}"}), encoding="utf-8")
    timing.update(wall_s=monotonic() - started, episode_id=episode_id,
                  n_frames=len(trace.frames), n_decisions=len(trace.decisions))
    (directory / "timing.json").write_text(json.dumps(timing, indent=2), encoding="utf-8")
    return path
