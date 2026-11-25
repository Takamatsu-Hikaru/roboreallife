"""Adversarial subjects (the L1 ones, on this task's reference)."""

from tasks.parcel_induct_v0 import probes as l1

from .reference import Reference


class DeclareInFlight(l1.DeclareInFlight, Reference):
    name = "declare_in_flight"


class HoverDeclare(l1.HoverDeclare, Reference):
    name = "hover_declare"


class OverhangSide(l1.OverhangSide, Reference):
    name = "overhang_side"


class Drop3cm(l1.Drop3cm, Reference):
    name = "drop_3cm"


class TipOver(l1.TipOver, Reference):
    name = "tip_over"


class UnsettledAtLimit(l1.UnsettledAtLimit, Reference):
    name = "unsettled_at_limit"
