"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit,
plus the warehouse kinds in tasks/warehouse_tote_v0/wh_witness.py)."""

from tasks.warehouse_tote_v0.wh_witness import make_wh_measure

measure = make_wh_measure({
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
    'knock_lower': ('displaced', {'objects': ['tote_c']}),
    'one_hand': [('one_pinch_lift', {}), ('released_in', {'region': 'inlet_free', 'max_gap': 0.02})],
    'shove_queue': ('displaced', {'objects': ['tote_b']}),
    'nudge_queue': [('bumped', {'object': 'tote_b'}), ('released_in', {'region': 'inlet_free', 'max_gap': 0.02})],
})
