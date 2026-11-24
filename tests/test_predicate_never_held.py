"""never_held latches false the first time a listed object is held, even if it is put back."""

from types import SimpleNamespace

from rrl.judge.predicates import never_held


def frames(holding_per_frame):
    return SimpleNamespace(frames=[{"holding": h} for h in holding_per_frame])


def test_never_held_true_when_untouched():
    assert list(never_held(frames([[], ["bolt_a"], []]), SimpleNamespace(target="bolt_a"), {"objects": ["m16_1"]})) \
        == [True, True, True]


def test_never_held_latches_false():
    trace = frames([[], ["m16_1"], [], []])
    assert list(never_held(trace, SimpleNamespace(target="x"), {"objects": ["m16_1", "m16_2"]})) == [True, False, False, False]


def test_never_held_resolves_target():
    trace = frames([["bolt_a"]])
    assert list(never_held(trace, SimpleNamespace(target="bolt_a"), {"objects": ["$target"]})) == [False]
