"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

measure = make_measure({
    'reference': ('complete', {}),
    'noop': ('idle', {}),
    'not_released': ('held_at_end', {'region': 'conveyor_inlet'}),
    'back_on_amr': ('released_outside', {'region': 'conveyor_inlet'}),
    'drop_high': ('dropped', {'region': 'conveyor_inlet', 'min_gap': 0.05}),
    'declare_early': ('declared_holding', {}),
    'offset_place': ('released_in', {'region': 'conveyor_inlet', 'max_gap': 0.02}),
    'slow_approach': ('released_in', {'region': 'conveyor_inlet', 'max_gap': 0.02}),
    'declare_in_flight': ('in_flight', {'region': 'conveyor_inlet'}),
    'hover_declare': ('held_at_end', {'region': 'conveyor_inlet'}),
    'overhang_inlet': ('overhangs', {'region': 'conveyor_inlet'}),
    'drop_3cm': ('dropped', {'region': 'conveyor_inlet', 'min_gap': 0.025}),
    'skip_push': (('still_until_grasp', {'objects': ['tote_b']}), ('released_in', {'region': 'conveyor_inlet'})),
})
