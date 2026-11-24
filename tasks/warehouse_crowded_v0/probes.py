"""Adversarial subjects (the L1 ones, on this task's reference steps)."""

from tasks.warehouse_tote_v0 import probes as l1

from .reference import Reference


class DeclareInFlight(l1.DeclareInFlight, Reference):
    name = "declare_in_flight"

class HoverDeclare(l1.HoverDeclare, Reference):
    name = "hover_declare"

class OverhangInlet(l1.OverhangInlet, Reference):
    name = "overhang_inlet"

class Drop3cm(l1.Drop3cm, Reference):
    name = "drop_3cm"
