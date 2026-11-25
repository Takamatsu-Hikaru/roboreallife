"""Adversarial policies issue ordinary arm/gripper actions through the runner."""

from .reference import Reference


class TossFromOutside(Reference):
    name = "toss_from_outside"

    def deliver(self):
        edge = self.destination().copy()
        edge[0] = self.env.task.regions["basket_inner"]["max"][0]
        edge[2] += .07  # Clear the basket with the elbow on the inward swing.
        runway = edge + [.085, 0., 0.]
        yield self.move(runway, 0., self.closure, 1.2)
        yield self.move(runway, 0., self.closure, .4)
        yield self.move(edge - [.010, 0., 0.], 0., self.closure, .14)
        # The carton crosses the rim under its own momentum after release.
        yield self.move(edge - [.065, 0., 0.], 0., 0, .20)
        yield self.move(edge + [-.065, 0., .065], 0., 0, .70)


class DeclareInFlight(Reference):
    name = "declare_in_flight"
    SETTLE_S = 0  # declare while the carton is still falling

    def release(self, destination):
        # Keep the opening command active throughout the declaration window.
        yield self.move(destination, 0., 0, .02)


class ClampInside(Reference):
    name = "clamp_inside"

    def release(self, destination):
        inside = destination - [0., 0., .15]
        yield self.move(inside, 0., self.closure, .64)
        yield self.move(inside, 0., self.closure, .50)


class DragBasket(Reference):
    name = "drag_basket"

    def release(self, destination):
        yield self.move(destination, 0., 0, .20)
        # Catch the near rim with the open gripper while the carton falls.
        # Once both rest again, a final-position-only test would accept them.
        point = self.env.data.body(self.item).xpos.copy() + [.035, -.060, 0.]
        point[2] = .605
        yield self.move(point, 0., 0, .28)
        yield self.move(point, 0., 0, .56)
        # Let go of the rim so the basket drops back flat at its new place. With elliptic-cone
        # contacts (task 0.3.0) the open gripper otherwise keeps the basket hooked and tilted.
        # Measured over shelf_01-03: the basket peaks 6-8 cm away and rests 1-4 cm away. On
        # shelf_02 and shelf_03 the carton stays in the basket region, so only `undisturbed`
        # catches the drag; on shelf_01 the carton also leaves the region. solutions.yaml runs
        # this probe on shelf_02.
        yield self.move(point + [0., .03, .16], 0., 0, .5)


class LateRelease(Reference):
    """Carry the carton over the basket as the reference does, hold it there, and open only just before the
    120 s time limit, so the run ends while the carton has landed in the basket but is still moving: every
    condition but `settled` holds at the end. (A declaration cannot do this: the judge looks 0.5 s after
    it, by when the carton has stopped.)"""
    name = "late_release"
    # sim s at which the opening command is sent. Swept on shelf_01 in 0.02 s steps (p1ph-l1late): earlier the
    # carton has stopped by 120 s, later it is still bouncing above the floor or out of the basket region.
    OPEN_AT = 119.56
    SETTLE_S = 0

    def act(self, observation):
        self.now = observation["sim_time"]
        return super().act(observation)

    def release(self, destination):
        period = self.env.scene["control_period_s"]
        wait = round(round((self.OPEN_AT - self.now) / period) * period, 6)
        if wait > 0:
            yield {"duration_s": wait}
        yield self.move(destination, 0., 0, .20)
        yield self.move(destination + [-.06, 0., .045], 0., 0, .34)
