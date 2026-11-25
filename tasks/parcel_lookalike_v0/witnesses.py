"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from tasks.parcel_induct_v0.witnesses import BEHAVIOURS, FRAME, PROBES, parcel_measure

measure = parcel_measure({**BEHAVIOURS,
                          "pick_4147": ("delivered_other", {"object": "parcel_06"}),
                          "drop_high": ("dropped", {**FRAME, "min_gap": .05})}, PROBES)
