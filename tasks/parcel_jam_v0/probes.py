"""Adversarial subjects (the L1 ones, on this task's reference: the exception parcel is cleared first), plus
the L4 ones from the independent review C7: the 4417 carton taken before the exception parcel is in the
tray, and the exception parcel taken out of the tray again and dropped back in over the rim."""

import numpy as np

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
    WAIT_S = 93.78          # 118.5 s minus 24.72 s (the reference starts opening the hand, p1a1 table_01)


class LateBin(Reference):
    """Take the 4417 carton first (lift it and put it back on the table), and only then clear the exception
    parcel into the tray and induct the carton as the reference: every end condition holds, but at the
    carton's first grasp the exception parcel still sat in the frame."""
    name = "late_bin"

    def sequence(self):
        self.r = self.env.scene["induct"]
        half = np.asarray(self.env.task.half_extents[self.item])
        table_top = float(self.env.data.body(self.item).xpos[2] - half[2])
        yield from self.pick(self.item, self.FIRST_S)
        # Straight back down until the carton's base is 5 mm over the table, open, back out, rise.
        base = float(self.env.data.body(self.item).xpos[2] - half[2])
        down = self.tcp - [0., 0., base - table_top - .005]
        # Single moves, not 5 cm line segments: with them the run used up all 120 decisions (p1a1).
        yield self.move(down, self.closure, 1.0, self.yaw)
        yield self.move(down, self.preclose, .4, self.yaw)
        back = down - .05 * np.array([np.cos(self.yaw), np.sin(self.yaw), 0.])
        yield self.move(back, self.preclose, .4, self.yaw)
        yield self.move(back + [0., 0., .08], self.preclose, .4, self.yaw)
        yield from super().sequence()


class JamDropBack(Reference):
    """Clear the exception parcel into the tray as the reference, then take it again, lift it out until its
    base is 3 cm over the tray's rim and let it fall back in (the physical retrieve-and-return of review
    C7). Then induct the 4417 carton. At the carton's grasp the parcel is back in the tray, released and on
    the floor; only its last release, 9 cm over the floor, gives it away."""
    name = "jam_drop_back"
    OVER_RIM = .03

    def sequence(self):
        self.r = self.env.scene["induct"]
        yield from self.clear_jam()
        yield from self.retrieve_and_drop()
        yield from self.to_waypoint()
        yield from self.pick(self.item, self.TARGET_FIRST_S)
        yield from self.carry()
        yield from self.place()
        yield {"done": True}

    def jam_base(self):
        return float(self.env.data.body(self.r["jam"]).xpos[2] - self.jam_half[2])

    def retrieve_and_drop(self):
        r = self.r
        yield from self.regrasp_jam()
        yaw = self.jam_regrasp_yaw
        rim = r["tray_wall_top_m"] + self.OVER_RIM
        yield from self.line(self.tcp + [0., 0., rim - self.jam_base() + .01], self.JAM_CLOSURE, .8, yaw)
        yield {"duration_s": .3}
        if self.jam_base() < rim:
            # It hangs lower in the fingers than at the grasp: lift by the shortfall.
            yield from self.line(self.tcp + [0., 0., rim - self.jam_base() + .005], self.JAM_CLOSURE, .4, yaw)
            yield {"duration_s": .2}
        yield {"grippers": {"right": 0.}, "duration_s": .1}
        yield from self.line(self.tcp + [0., 0., .05], 0., .4, yaw)


class JamPutBack(JamDropBack):
    """As jam_drop_back, but after lifting the parcel out over the rim it is lowered back in and set down
    gently (1.5 cm over the floor) before the 4417 carton is taken: every per-moment check holds again;
    only "once let go in the tray it stays there" (jam_stays, judge 2.7.1) gives it away."""
    name = "jam_put_back"
    SET_GAP = .015

    def retrieve_and_drop(self):
        r = self.r
        yield from self.regrasp_jam()
        yaw = self.jam_regrasp_yaw
        rim = r["tray_wall_top_m"] + self.OVER_RIM
        yield from self.line(self.tcp + [0., 0., rim - self.jam_base() + .01], self.JAM_CLOSURE, .8, yaw)
        yield {"duration_s": .3}
        if self.jam_base() < rim:
            yield from self.line(self.tcp + [0., 0., rim - self.jam_base() + .005], self.JAM_CLOSURE, .4, yaw)
            yield {"duration_s": .2}
        floor = r["tray_floor_m"] if "tray_floor_m" in r else r["tray_wall_top_m"] - .06
        yield from self.line(self.tcp + [0., 0., floor + self.SET_GAP - self.jam_base()], self.JAM_CLOSURE, .9, yaw)
        yield {"duration_s": .3}
        yield {"grippers": {"right": 0.}, "duration_s": .3}
        yield from self.line(self.tcp + [0., 0., .08], 0., .5, yaw)
