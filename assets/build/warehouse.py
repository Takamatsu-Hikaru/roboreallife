"""Warehouse tote-handling library: KLT-style small load carriers, an AMR with a two-level tote rack and
a roller-conveyor inlet. Reference deployment: Agility Digit x GXO (AMR brings a tote, the robot lifts
it with both hands and sets it on the outbound conveyor).

Run on a node with Pillow, PyYAML, NumPy and a CJK font (RRL_FONT / RRL_FONT_BOLD):
    python assets/build/warehouse.py
Everything is original and distributed as CC0-1.0; location codes and markings are fictional.
"""

import numpy as np
from PIL import Image, ImageDraw

from cartons import font
from common import ASSETS, Asset

WH = ASSETS / "warehouse"

# KLT 3147-class tote: 300 (long, local Y) x 200 (local X) x 147 mm. The robot faces the long side and
# pinches the two short ends from above, so the short ends carry a solid 20 mm grip rim.
TOTE = (.20, .30, .147)
WALL = .004
RIB = .003                  # vertical stiffening ribs on the outer walls
END_RIM = (.020, .028)      # grip rim on the short ends: thickness (Y) x height (Z)
SIDE_RIM = (.010, .016)     # stiffening rim on the long sides


def tag(folder, code, colour):
    im = Image.new("RGB", (320, 120), "#fbfbf6")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 319, 119), outline="#202020", width=5)
    d.rectangle((0, 0, 70, 119), fill=colour)
    d.text((195, 60), code, font=font(58, True), fill="#111111", anchor="mm")
    im.save(folder / "tag.png")


def tote(key, code, rgb, colour, contents_kg):
    x, y, z = TOTE
    shell = .65                                  # empty KLT 3147, PP
    a = Asset(key, TOTE, round(shell + contents_kg, 3), (.5, .02, .0001),
              f"设计标称 KLT 3147 类小号周转箱（300×200×147 mm，空箱约 {shell} kg）加内件 {contents_kg} kg 的工程估计。",
              library=WH, friction_basis="聚丙烯箱体的设计接触参数，接触维度 4，未经实测标定。",
              origin="geometric centre; long axis along +Y, label on the -X long side", location_code=code,
              grip_rim_m={"y_centre": y/2 - END_RIM[0]/2, "thickness": END_RIM[0], "height": END_RIM[1],
                          "top_from_centre": z/2})
    tag(a.folder, code, colour)
    a.material("pp", rgb, rough=.62)
    a.material("pp_dark", tuple(c*.55 for c in rgb), rough=.7)
    a.material("tag", (1, 1, 1), rough=.5, texture="tag.png")
    a.material("contents", (.74, .60, .43), rough=.85)
    pp, dark = a.mesh["pp"], a.mesh["pp_dark"]
    # Shell walls sit RIB inside the envelope; vertical ribs, rims and the label stay within it, so the
    # contact envelope (walls RIB + WALL thick) and the rendered envelope match.
    ox, oy = x/2 - RIB, y/2 - RIB              # outer faces of the walls
    pp.box((0, 0, -z/2 + WALL/2), (2*ox, 2*oy, WALL))
    for s in (-1, 1):
        pp.box((s*(ox - WALL/2), 0, 0), (WALL, 2*oy, z))
        pp.box((0, s*(oy - WALL/2), 0), (2*ox - 2*WALL, WALL, z))
    # Grip rims on the short ends and stiffening rims on the long sides, flush with the envelope.
    for s in (-1, 1):
        pp.box((0, s*(y/2 - END_RIM[0]/2), z/2 - END_RIM[1]/2), (x, END_RIM[0], END_RIM[1]))
        pp.box((s*(x/2 - SIDE_RIM[0]/2), 0, z/2 - SIDE_RIM[1]/2), (SIDE_RIM[0], y - 2*END_RIM[0], SIDE_RIM[1]))
    # Hand-hold openings on the short ends (dark recess on the wall face) and vertical ribs.
    for s in (-1, 1):
        dark.box((0, s*(oy + .0004), z/2 - .050), (.090, .0008, .026))
        for rx in (-.075, -.025, .025, .075):
            pp.box((rx, s*(oy + RIB/2), -.012), (.006, RIB, z - .055))
    for s in (-1, 1):
        for ry in (-.10, -.05, .05, .10):
            pp.box((s*(ox + RIB/2), ry, -.012), (RIB, .006, z - .055))
    # Label holder on the -X long side, between the ribs.
    a.mesh["tag"].box((-ox - .0006, -.0, .010), (.0008, .085, .045))
    # Contents: a closed carton resting on the floor (visual only; its mass is in mass_kg).
    a.mesh["contents"].box((0, 0, -z/2 + WALL + .045), (x - 2*WALL - .03, y - 2*END_RIM[0] - .05, .09))
    a.collision("floor", (0, 0, -z/2 + WALL/2), (x, y, WALL), 4, condim=4)
    for s in (-1, 1):
        a.collision(f"wall_x{int(s > 0)}", (s*(x/2 - (WALL + RIB)/2), 0, 0), (WALL + RIB, y, z), 1, condim=4)
        a.collision(f"wall_y{int(s > 0)}", (0, s*(y/2 - (WALL + RIB)/2), 0), (x - 2*(WALL + RIB), WALL + RIB, z), 1,
                    condim=4)
        a.collision(f"grip_rim_{int(s > 0)}", (0, s*(y/2 - END_RIM[0]/2), z/2 - END_RIM[1]/2),
                    (x, END_RIM[0], END_RIM[1]), .4, condim=4)
    a.save()


DECKS = (.43, .74)          # AMR rack deck heights (top surfaces)


def amr():
    """Low AMR (0.80 x 0.56 m) carrying a two-level tote rack; origin at floor centre, +X = rack front."""
    lx, ly, body_h = .80, .56, .30
    a = Asset("amr_rack", (lx, ly, DECKS[1] + .03), 160., (.6, .005, .0001),
              "设计标称仓储 AMR（约 0.8×0.56 m）加两层周转箱货架；场景中固定。", library=WH,
              origin="floor centre; +X is the side facing the robot", deck_heights_m=list(DECKS))
    a.material("shell", (.16, .17, .19), rough=.45, metal=.1)
    a.material("bumper", (.95, .72, .08), rough=.5)
    a.material("rack", (.78, .80, .82), rough=.35, metal=.7)
    a.material("deck", (.30, .32, .35), rough=.6, metal=.3)
    a.material("lidar", (.04, .05, .06), rough=.15)
    a.material("led", (.25, .75, 1.0), rough=.3, emission=".8")
    a.material("tyre", (.05, .05, .05), rough=.9)
    # Shell .04 short of the envelope in X; the bumpers make up the difference.
    a.mesh["shell"].box((0, 0, .03 + body_h/2), (lx - .04, ly, body_h))
    for s in (-1, 1):
        a.mesh["bumper"].box((s*(lx/2 - .01), 0, .09), (.02, ly - .04, .06))
        a.mesh["led"].box((s*(lx/2 - .0195), 0, .27), (.001, ly - .12, .012))
        # Lidar window on both ends, set into the shell.
        a.mesh["lidar"].box((s*(lx/2 - .022), 0, .17), (.006, .26, .04))
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["tyre"].tube((sx*.26, sy*(ly/2 - .07), .05), (sx*.26, sy*(ly/2 - .03), .05), .05, 16)
    # Contact body from the floor (tyres) to the top of the shell.
    a.collision("body", (0, 0, (.03 + body_h)/2), (lx, ly, .03 + body_h), 6)
    # Rack: four posts, two decks with lips, the top deck at DECKS[1].
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["rack"].box((sx*(lx/2 - .04), sy*(ly/2 - .03), (body_h + .03 + DECKS[1])/2),
                               (.03, .03, DECKS[1] - body_h - .03 + .02))
    for i, top in enumerate(DECKS):
        a.mesh["deck"].box((0, 0, top - .01), (lx - .06, ly - .02, .02))
        a.collision(f"deck_{i}", (0, 0, top - .01), (lx - .06, ly - .02, .02), 1)
        for sy in (-1, 1):
            a.mesh["rack"].box((0, sy*(ly/2 - .015), top + .015), (lx - .06, .012, .03))
            a.collision(f"lip_{i}_{int(sy > 0)}", (0, sy*(ly/2 - .015), top + .015), (lx - .06, .012, .03), .2)
    a.save()


ROLLER_TOP = .74


def conveyor():
    """Roller conveyor inlet, 1.20 m long (+X = travel), 0.46 m between frames."""
    length, inner, d = 1.20, .46, .05
    pitch = .075
    a = Asset("roller_conveyor", (length, inner + .10, ROLLER_TOP + .06), 85., (.35, .005, .0001),
              "设计标称轻型辊筒输送线入口段（辊径 50 mm、辊距 75 mm）；场景中固定，辊筒不转动。", library=WH,
              friction_basis="钢辊面的设计接触参数，未经实测标定。",
              origin="floor under the inlet end, centred between frames; +X is the direction of travel",
              roller_top_m=ROLLER_TOP, inner_width_m=inner, roller_pitch_m=pitch)
    a.material("frame", (.30, .45, .62), rough=.4, metal=.6)
    a.material("roller", (.80, .82, .84), rough=.25, metal=.9)
    a.material("rail", (.92, .93, .94), rough=.3, metal=.8)
    a.material("leg", (.35, .37, .40), rough=.5, metal=.5)
    a.material("sensor", (.95, .65, .10), rough=.4)
    a.material("reflector", (.85, .12, .10), rough=.2)
    axis_z = ROLLER_TOP - d/2
    xs = np.arange(.05, length - .02, pitch)
    for i, x in enumerate(xs):
        a.mesh["roller"].tube((x, -inner/2, axis_z), (x, inner/2, axis_z), d/2, 16)
        a.collision(f"roller_{i:02d}", (x, 0, axis_z), (d, d, inner), .4, shape="cylinder",
                    quat=(np.cos(np.pi/4), np.sin(np.pi/4), 0, 0))
    for s in (-1, 1):
        y = s*(inner/2 + .025)
        a.mesh["frame"].box((length/2, y, axis_z), (length, .05, .09))
        a.collision(f"frame_{int(s > 0)}", (length/2, y, axis_z), (length, .05, .09), 4)
        # Side guide rail above the rollers keeps totes on the line.
        a.mesh["rail"].box((length/2 + .05, y - s*.012, ROLLER_TOP + .045), (length - .10, .008, .03))
        a.collision(f"guide_{int(s > 0)}", (length/2 + .05, y - s*.012, ROLLER_TOP + .045), (length - .10, .008, .03), .5)
        for i, x in enumerate((.08, length - .08)):
            a.mesh["leg"].box((x, y, (axis_z - .045)/2), (.04, .04, axis_z - .045))
            a.collision(f"leg_{int(s > 0)}_{i}", (x, y, (axis_z - .045)/2), (.04, .04, axis_z - .045), 1)
        a.mesh["leg"].box((length/2, y, .12), (length - .16, .03, .03))
    # Photo-eye at the inlet: emitter on one frame, reflector on the other (both on the frame tops).
    a.mesh["sensor"].box((.16, inner/2 + .035, ROLLER_TOP + .035), (.03, .03, .05))
    a.mesh["reflector"].box((.16, -inner/2 - .035, ROLLER_TOP + .035), (.008, .03, .05))
    a.save()


if __name__ == "__main__":
    for key, code, rgb, colour, kg in (
        ("tote_a", "A-03-17", (.16, .38, .70), "#2f6fd0", 1.2),
        ("tote_b", "A-03-71", (.16, .38, .70), "#2f6fd0", 1.0),
        ("tote_c", "B-11-04", (.78, .20, .16), "#d0402f", 1.5),
    ):
        tote(key, code, rgb, colour, kg)
    amr()
    conveyor()
    (WH / "LICENSE").write_text("Procedural models and labels in this folder: CC0-1.0. Location codes are fictional.\n",
                                encoding="utf-8")
