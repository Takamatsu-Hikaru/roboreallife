"""Before the pick, reach under the AMR's top deck with the left hand and shove the tote on the lower
deck about 5 cm back, then do the reference. Only undisturbed should fail.

The right arm cannot do it: reaching that low, its elbow drops onto the conveyor frame on the right
(tools.path_check, warehouse P1). The left hand rises 3 cm, goes in one joint-space move to beside the
AMR with its fingers level, straight in under the top deck (0.72 m) into the lower tote's front wall
(x 0.68 m, top 0.58 m), back out beside the AMR and further out, then home to its standby pose.

It is a probe pinned to amr_01, not a three-state wrong solution: with the top tote centred (amr_02,
amr_08) the knock drags the lower tote twice as far, the joint-space move home is rejected and the
pick that follows fails (P1 trials, all three tasks). In amr_01/03-07 only undisturbed failed.
"""

import numpy as np

from ..reference import DOWN, Reference

LEVEL = 0.                      # hand pitch: fingers pointing straight ahead


class KnockLower(Reference):
    name = "knock_lower"
    UP = .03                    # without this rise the sweep to BESIDE brushed the top tote (amr_02/03/06)
    BESIDE = (.34, .32, .58)    # left of the AMR, below its top deck
    OUT = (.26, .38, .60)       # clear of the deck before the joint-space move home
    LANE = (.12, .52)           # y, z of the closed fingertips under the top deck
    PUSH_TO_X = .74             # TCP; the closed fingers meet the front wall at about x = 0.69

    def sequence(self):
        yield from self.knock()
        yield from super().sequence()

    def knock(self):
        start = self.env.data.body(self.env.robot["arms"]["left"]["tcp"]).xpos.copy()
        y, z = self.LANE
        beside = np.array(self.BESIDE)
        self.tcps = {"left": start}
        yield from self.line_arms({"left": start + [0., 0., self.UP]}, 1., .4, 0., DOWN)
        yield self.move_arms({"left": beside}, 1., 2.5, 0., LEVEL)
        yield from self.line_arms({"left": [.55, y, z]}, 1., 1.6, 0., LEVEL)
        yield from self.line_arms({"left": [self.PUSH_TO_X, y, z]}, 1., 1.2, 0., LEVEL)
        yield from self.line_arms({"left": [.55, y, z]}, 1., 1.0, 0., LEVEL)
        yield from self.line_arms({"left": beside}, 1., 1.6, 0., LEVEL)
        yield {"grippers": {"left": 0.}, "duration_s": .4}
        yield from self.line_arms({"left": self.OUT}, 0., .8, 0., LEVEL)
        yield self.move_arms({"left": start + [0., 0., self.UP]}, 0., 2.5, 0., DOWN)
        yield from self.line_arms({"left": start}, 0., .4, 0., DOWN)
