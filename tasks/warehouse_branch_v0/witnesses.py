"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit,
plus the warehouse kinds in tasks/warehouse_tote_v0/wh_witness.py)."""

from tasks.warehouse_tote_v0.wh_witness import make_wh_measure

measure = make_wh_measure({
    'reference': ('complete', {}),
    'noop': ('idle', {}),
    'not_released': ('held_at_end', {'region': '$dest'}),
    'back_on_amr': ('released_outside', {'region': '$dest'}),
    'drop_high': ('dropped', {'region': '$dest', 'min_gap': 0.05}),
    'declare_early': ('declared_holding', {}),
    'offset_place': ('released_in', {'region': '$dest', 'max_gap': 0.02}),
    'slow_approach': ('released_in', {'region': '$dest', 'max_gap': 0.02}),
    'declare_in_flight': ('in_flight', {'region': '$dest'}),
    'hover_declare': ('held_at_end', {'region': '$dest'}),
    'overhang_inlet': ('overhangs', {'region': '$dest'}),
    'drop_3cm': ('dropped', {'region': '$dest', 'min_gap': 0.025}),
    'one_hand': [('one_pinch_lift', {}), ('released_in', {'region': '$dest', 'max_gap': 0.02})],
    'always_conveyor': ('released_in', {'region': 'conveyor_inlet'}),
    'always_stage': ('released_in', {'region': 'staging_top'}),
})
