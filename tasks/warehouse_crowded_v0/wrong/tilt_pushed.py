"""As hold_pushed, but the right hand also raises the pushed tote's rim 3 cm and keeps it there: the
pushed tote ends tipped about 6 degrees. A resting tote tipped past 5 degrees must be propped, and
the only prop here is a hand, so pushed_released (and, from the 1.5 cm rise, pushed_low; from the
raised corner, pushed_on) fail with pushed_level."""

from .hold_pushed import HoldPushed


class TiltPushed(HoldPushed):
    name = "tilt_pushed"
    LIFT_B = .03
