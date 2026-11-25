"""Adversarial subjects (the L1 ones, on this task's reference: the exception parcel is cleared first)."""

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
