"""L3: a tote stopped half-way into the conveyor inlet. With empty hands, turn to the conveyor, push it
16 cm down the line with closed fingers against its near wall, turn back, then do L1."""

from math import cos, pi

from tasks.warehouse_tote_v0.reference import DOWN, Reference as _Base


class Reference(_Base):
    name = "reference"
    PUSH = .16               # 17 cm sat at the edge of reach (v11 amr_03); fingers transmit ~90 % (v12)
    PUSH_Z = .84             # finger pads against the near wall (wall .74-.887 m)

    def sequence(self):
        yield from self.make_room()
        yield from super().sequence()

    def turn_to(self, angle):
        start = float(self.env.data.joint('leg_joint4').qpos[0])
        period = self.env.scene['control_period_s']
        step_s = round(round(self.TURN_S / self.TURN_STEPS / period) * period, 6)
        for k in range(1, self.TURN_STEPS + 1):
            s = (1 - cos(pi * k / self.TURN_STEPS)) / 2
            yield {'joints': {'leg_joint4': start + (angle - start) * s}, 'duration_s': step_s}
        yield {'duration_s': .8}
        self.tcps = {side: self.env.data.body(self.env.robot['arms'][side]['tcp']).xpos.copy()
                     for side in ('left', 'right')}

    def make_room(self):
        x0 = self.env.scene['handoff']['place_xy_m'][0]
        near_wall = self.env.data.body('tote_b').xpos[1] + .10     # its 0.20 m depth runs along the line
        yield from self.turn_to(self.WAIST)
        behind = {'left': [x0 + .10, near_wall + .025, .95], 'right': [x0 - .10, near_wall + .025, .95]}
        yield self.move_arms(behind, 1., 2.0, -pi / 2, DOWN)
        down = {s: [p[0], p[1], self.PUSH_Z] for s, p in behind.items()}
        yield from self.line_arms(down, 1., .6, -pi / 2, DOWN)
        pushed = {s: [p[0], p[1] - self.PUSH, self.PUSH_Z] for s, p in down.items()}
        yield from self.line_arms(pushed, 1., 2.4, -pi / 2, DOWN)
        yield from self.line_arms({s: [p[0], p[1], .95] for s, p in pushed.items()}, 1., .6, -pi / 2, DOWN)
        # Arms stretched down the line sweep a wide arc when the waist turns back: in v13 amr_03 they
        # brushed the AMR tote 6 cm aside. Pull them in and up first.
        yield from self.line_arms(behind, 1., 1.0, -pi / 2, DOWN)
        yield from self.line_arms({s: [p[0], p[1], 1.02] for s, p in behind.items()}, 1., .4, -pi / 2, DOWN)
        yield from self.turn_to(0.)
