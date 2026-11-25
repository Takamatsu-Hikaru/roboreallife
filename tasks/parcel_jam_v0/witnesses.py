"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

from tasks.parcel_induct_v0.witnesses import BEHAVIOURS, FRAME

measure = make_measure({**BEHAVIOURS,
                        # Cleared the exception parcel, never touched the carton to induct.
                        "jam_only": [("declared", {}), ("untouched", {"objects": ["parcel_01"]}),
                                     ("placed", {"objects": {"parcel_07": "exception_tray"}})],
                        # Moved the exception parcel (to the floor); the carton was inducted.
                        "jam_on_floor": ("displaced", {"objects": ["parcel_07"], "ignore": ["jam_binned"]}),
                        "drop_high": ("dropped", {**FRAME, "min_gap": .05})})
