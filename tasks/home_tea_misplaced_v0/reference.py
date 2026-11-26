"""Reference: lead/tasks/H1-household-spec.md section 7."""

from scenes.home_kitchen_v1.policy import TeaTray


class Reference(TeaTray):
    name = "reference"
    CARRY_S = 3.0      # 30 cm diagonal carries: at 1.8 s the tin slid 36 mm in the pads and fell (home_04)
