"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

from tasks.parcel_induct_v0.witnesses import BEHAVIOURS, FRAME

measure = make_measure({**BEHAVIOURS,
                        # Delivered label-down: a set-down in the frame (label_up is what fails).
                        "no_flip": ("released_in", {**FRAME, "max_gap": .02}),
                        "wrong_item": ("delivered_other", {"object": "parcel_02"}),
                        "drop_high": ("dropped", {**FRAME, "min_gap": .05})})
