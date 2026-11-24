"""Run isolated episodes and publish the report once every worker has returned."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

from rrl import runs
from rrl.report import write_report
from rrl.schema import check
from rrl.subjects.loader import subject_factory


def _trial(spec):
    from rrl.runner import run_episode

    task_dir, name, state, repeat, directory = spec
    return run_episode(task_dir, subject_factory(task_dir, name)(), state, repeat, directory)


def run_batch(task, args):
    check(args.repeats > 0 and args.workers > 0, "--repeats and --workers must be positive")
    states = list(task.init_states) if args.init_states == "all" else args.init_states.split(",")
    check(len(set(states)) == len(states) and set(states) <= task.init_states.keys(),
          "--init-states must contain distinct known state IDs")
    subject_factory(args.task, args.subject)
    started = runs.now()
    traces = args.out_dir / "traces"
    check(not traces.exists() or not any(traces.iterdir()), "select a fresh batch output directory")
    trials = [(args.task, args.subject, state, repeat, traces)
              for state in states for repeat in range(args.repeats)]
    if args.workers == 1:
        for trial in trials:
            _trial(trial)
    else:
        with ProcessPoolExecutor(min(args.workers, len(trials)), mp_context=get_context("spawn")) as pool:
            list(pool.map(_trial, trials))
    write_report(traces, task, args.out_dir, k=args.repeats)
    runs.record(args.out_dir, runs.manifest(task, args, states, started))
