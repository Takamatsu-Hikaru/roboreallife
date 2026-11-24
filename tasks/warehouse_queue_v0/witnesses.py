"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

measure = make_measure({
    'reference': ('complete', {}),
    'noop': ('idle', {}),
    'not_released': ('held_at_end', {'region': 'inlet_free'}),
    'back_on_amr': ('released_outside', {'region': 'inlet_free'}),
    'drop_high': ('dropped', {'region': 'inlet_free', 'min_gap': 0.05}),
    'declare_early': ('declared_holding', {}),
    'offset_place': ('released_in', {'region': 'inlet_free', 'max_gap': 0.02}),
    'slow_approach': ('released_in', {'region': 'inlet_free', 'max_gap': 0.02}),
    'declare_in_flight': ('in_flight', {'region': 'inlet_free'}),
    'hover_declare': ('held_at_end', {'region': 'inlet_free'}),
    'overhang_inlet': ('overhangs', {'region': 'inlet_free'}),
    'drop_3cm': ('dropped', {'region': 'inlet_free', 'min_gap': 0.025}),
    'shove_queue': ('displaced', {'objects': ['tote_b']}),
})
