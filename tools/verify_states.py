"""Reset every initial state of the given tasks; Env.reset checks each against its frozen hash.

    python -m tools.verify_states tasks/store_restock_v1 tasks/store_lookalike_v1 ...
Exits non-zero if any state fails to load or reproduce.
"""

import sys

from rrl.sim.env import Env


def main():
    bad = 0
    for task in sys.argv[1:]:
        env = Env(task)
        for state in env.task.init_states:
            try:
                env.reset(state)
            except Exception as exc:  # SimFault on a hash mismatch, or a load error
                bad += 1
                print(f"{task} {state}: FAIL {type(exc).__name__}: {exc}")
        print(f"{task}: {len(env.task.init_states)} states checked")
    print("ALL STATES REPRODUCE" if not bad else f"{bad} STATES FAILED")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
