"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit,
plus the warehouse kinds in tasks/warehouse_tote_v0/wh_witness.py)."""

from tasks.warehouse_tote_v0.wh_witness import make_wh_measure

measure = make_wh_measure({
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
    'knock_lower': ('displaced', {'objects': ['tote_c']}),
    'one_hand': [('one_pinch_lift', {}), ('released_in', {'region': 'conveyor_inlet', 'max_gap': 0.02})],
    'skip_push': [('still_until_grasp', {'objects': ['tote_b']}), ('released_in', {'region': 'conveyor_inlet'})],
    'lift_blocker': [('raised_other', {'object': 'tote_b', 'min_rise': 0.015}), ('placed', {'objects': {'tote_b': 'conveyor_downstream', 'tote_a': 'conveyor_inlet'}})],
    'hold_pushed': [('held_other_at_end', {'object': 'tote_b'}), ('inside_at_end', {'object': 'tote_b', 'region': 'conveyor_downstream'}), ('placed', {'objects': {'tote_a': 'conveyor_inlet'}})],
    'tilt_pushed': [('held_other_at_end', {'object': 'tote_b'}), ('tilted_other_at_end', {'object': 'tote_b', 'min_deg': 5.0}), ('placed', {'objects': {'tote_a': 'conveyor_inlet'}})],
    'skew_blocker': [('turned_other', {'object': 'tote_b', 'min_deg': 10.0}), ('placed', {'objects': {'tote_b': 'conveyor_downstream', 'tote_a': 'conveyor_inlet'}})],
})
