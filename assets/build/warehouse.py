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
RIB = .003                  # wall allowance for exterior stiffening ribs in the collision model
END_RIM = (.020, .028)      # grip rim on the short ends: thickness (Y) x height (Z)
SIDE_RIM = (.00775, .016)   # stiffening rim on the long sides


def tag(folder, code, colour):
    im = Image.new("RGB", (384, 144), "#faf9ed")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 383, 143), outline="#202722", width=4)
    d.rectangle((5, 5, 32, 138), fill=colour)
    d.text((210, 69), code, font=font(81, True), fill="#171b17", anchor="mm")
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
    a.material("pp", rgb, rough=.54)
    a.material("pp_edge", tuple(c*.80 for c in rgb), rough=.52)
    a.material("pp_dark", tuple(c*.45 for c in rgb), rough=.72)
    a.material("tag", (1, 1, 1), rough=.77, texture="tag.png")
    a.material("contents", (.69, .51, .31), rough=.83)
    a.material("packing_tape", (.63, .47, .29), rough=.52)
    pp, dark = a.mesh["pp"], a.mesh["pp_dark"]
    edge = a.mesh["pp_edge"]
    # Keep the cavity and the grip faces at the contact planes. Molded relief and the
    # label fit within the shallow inset on the outside of the four walls.
    relief = .00075
    wall = WALL + RIB - relief
    ox, oy = x/2 - relief, y/2 - relief
    pp.box((0, 0, -z/2 + WALL/2), (x, y, WALL))
    for s in (-1, 1):
        pp.box((s*(ox - wall/2), 0, 0), (wall, y, z))
        pp.box((0, s*(oy - wall/2), 0), (x - 2*(WALL + RIB), wall, z))
    # Grip rims on the short ends and stiffening rims on the long sides, flush with the envelope.
    for s in (-1, 1):
        pp.box((0, s*(y/2 - END_RIM[0]/2), z/2 - END_RIM[1]/2), (x, END_RIM[0], END_RIM[1]))
        pp.box((s*(x/2 - SIDE_RIM[0]/2), 0, z/2 - SIDE_RIM[1]/2), (SIDE_RIM[0], y - 2*END_RIM[0], SIDE_RIM[1]))
    # Molded hand-holds and stacking reinforcement. The short walls remain solid.
    for s in (-1, 1):
        edge.box((0, s*(oy + .00017), z/2 - .049), (.087, .00032, .024))
        dark.box((0, s*(oy + .00037), z/2 - .048), (.076, .00012, .013))
        for rx in (-.080, -.061, -.042, .042, .061, .080):
            edge.box((rx, s*(oy + relief/2), -.026), (.005, relief, .070))
    for s in (-1, 1):
        for ry in (-.130, -.108, -.086, -.064, .064, .086, .108, .130):
            edge.box((s*(ox + relief/2), ry, -.005), (relief, .005, .107))
        edge.box((s*(ox + relief/2), 0, -z/2 + .009), (relief, y - .012, .008))
    # The holder is flush with the ribs and the ID remains on the robot-facing side.
    edge.box((-ox - .00020, 0, .011), (.00040, .117, .045))
    a.mesh["tag"].box((-ox - .00051, 0, .011), (.00018, .111, .0416))
    # The kraft carton has a sealed center seam. Its mass remains in mass_kg.
    carton_x, carton_y, carton_z = x - 2*WALL - .03, y - 2*END_RIM[0] - .05, .09
    carton_floor = -z/2 + WALL
    a.mesh["contents"].box((0, 0, carton_floor + carton_z/2 - .00015), (carton_x, carton_y, carton_z - .0003))
    a.mesh["packing_tape"].box((0, 0, carton_floor + carton_z - .00015), (carton_x, .039, .0003))
    a.collision("floor", (0, 0, -z/2 + WALL/2), (x, y, WALL), 4, condim=4)
    for s in (-1, 1):
        a.collision(f"wall_x{int(s > 0)}", (s*(x/2 - (WALL + RIB)/2), 0, 0), (WALL + RIB, y, z), 1, condim=4)
        a.collision(f"wall_y{int(s > 0)}", (0, s*(y/2 - (WALL + RIB)/2), 0), (x - 2*(WALL + RIB), WALL + RIB, z), 1,
                    condim=4)
        a.collision(f"grip_rim_{int(s > 0)}", (0, s*(y/2 - END_RIM[0]/2), z/2 - END_RIM[1]/2),
                    (x, END_RIM[0], END_RIM[1]), .4, condim=4)
    a.save()


DECKS = (.43, .74)          # AMR rack deck heights (top surfaces)


def amr_plate(folder):
    im = Image.new("RGB", (288, 96), "#172326")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, 285, 93), radius=9, fill="#293638", outline="#6d797a", width=3)
    d.ellipse((18, 21, 70, 73), fill="#caad3c")
    d.ellipse((27, 30, 61, 64), fill="#b92c28", outline="#ed7363", width=3)
    d.text((88, 24), "AMR-07", font=font(32, True), fill="#e9eddf", anchor="lt")
    d.text((89, 63), "SERVICE PANEL", font=font(13, True), fill="#aabcb9", anchor="lt")
    im.save(folder / "plate.png")


def amr():
    """Low AMR (0.80 x 0.56 m) carrying a two-level tote rack; origin at floor centre, +X = rack front."""
    lx, ly, body_h = .80, .56, .30
    a = Asset("amr_rack", (lx, ly, DECKS[1] + .03), 160., (.6, .005, .0001),
              "设计标称仓储 AMR（约 0.8×0.56 m）加两层周转箱货架；场景中固定。", library=WH,
              origin="floor centre; +X is the side facing the robot", deck_heights_m=list(DECKS))
    amr_plate(a.folder)
    a.material("shell", (.16, .34, .55), rough=.42, metal=.15)
    a.material("bumper", (.094, .107, .117), rough=.73)
    a.material("rack", (.17, .20, .22), rough=.45, metal=.35)
    a.material("deck", (.30, .34, .36), rough=.63, metal=.2)
    a.material("lidar", (.04, .077, .092), rough=.23)
    a.material("led", (.31, .72, .43), rough=.5, emission=".23")
    a.material("tyre", (.047, .049, .05), rough=.91)
    a.material("plate", (1, 1, 1), rough=.65, texture="plate.png")
    a.material("reflective", (.88, .68, .24), rough=.55)
    # Colored upper cover and a wide rubber bumper occupy the original contact body.
    upper_bottom, upper_top = .174, .03 + body_h
    a.mesh["shell"].box((0, 0, (upper_bottom + upper_top)/2 - .0001), (lx - .0004, ly, upper_top - upper_bottom - .0002))
    skirt_bottom = .00075
    a.mesh["bumper"].box((0, 0, (skirt_bottom + upper_bottom)/2), (lx, ly, upper_bottom - skirt_bottom))
    a.mesh["rack"].box((0, 0, upper_top - .0001), (lx - .0004, ly, .0002))
    for s in (-1, 1):
        # The scan window and control plate are flush with the painted end panel.
        end = s*(lx/2 - .0001)
        a.mesh["lidar"].box((end, 0, .207), (.0002, .20, .031))
        a.mesh["plate"].box((end, 0, .269), (.0002, .180, .060))
        for sy in (-1, 1):
            a.mesh["reflective"].box((end, sy*.223, .249), (.0002, .053, .018))
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["tyre"].tube((sx*.26, sy*(ly/2 - .07), .05), (sx*.26, sy*(ly/2 - .03), .05), .05, 16)
    # Contact body from the floor to the top of the shell. The rubber skirt encloses the tyres.
    a.collision("body", (0, 0, (.03 + body_h)/2), (lx, ly, .03 + body_h), 6)
    # Rack: four posts, two decks with lips, the top deck at DECKS[1].
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["rack"].box((sx*(lx/2 - .04), sy*(ly/2 - .03), (body_h + .03 + DECKS[1])/2),
                               (.03, .03, DECKS[1] - body_h - .03 + .02))
    for i, top in enumerate(DECKS):
        deck_length = lx - .06
        a.mesh["deck"].box((0, 0, top - .01), (deck_length - .0004, ly - .02, .02))
        for sx in (-1, 1):
            for cy in (-.207, -.181, -.155, .155, .181, .207):
                a.mesh["led"].box((sx*(deck_length/2 - .0001), cy, top - .01), (.0002, .016, .006))
        a.collision(f"deck_{i}", (0, 0, top - .01), (lx - .06, ly - .02, .02), 1)
        for sy in (-1, 1):
            a.mesh["rack"].box((0, sy*(ly/2 - .015), top + .015), (lx - .06, .012, .03))
            a.collision(f"lip_{i}_{int(sy > 0)}", (0, sy*(ly/2 - .015), top + .015), (lx - .06, .012, .03), .2)
    a.save()


ROLLER_TOP = .74


def conveyor_panel(folder):
    """Satin galvanizing and stamped hardware on the side faces of the frame."""
    width, height = 1440, 180
    rng = np.random.default_rng(31)
    plated = 190 + rng.normal(0, 1.8, (height, width, 1)) + rng.normal(0, 2.7, (height, 1, 1))
    im = Image.fromarray((plated + np.array([0, 2, 4])).clip(0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    d.line((0, 10, width, 10), fill="#d6d9d9", width=4)
    d.line((0, 100, width, 100), fill="#a3aaae", width=3)
    d.line((0, 107, width, 107), fill="#d7dada", width=2)
    for x in range(60, width - 30, 90):
        d.rounded_rectangle((x-18, 52, x+18, 64), radius=6, fill="#666f72", outline="#92999c", width=2)
        d.ellipse((x-4, 22, x+4, 30), fill="#6e777a", outline="#e5e8e7", width=2)
    for x in (78, width-78):
        d.rectangle((x-26, 29, x+26, 91), outline="#9ea5a8", width=3)
        for y in (37, 82):
            d.ellipse((x-7, y-7, x+7, y+7), fill="#d0d4d6", outline="#737e82", width=2)
    d.rounded_rectangle((201, 66, 386, 94), radius=3, fill="#dec05b", outline="#60614e", width=2)
    d.text((293, 78), "PINCH POINT", font=font(18, True), fill="#1d2326", anchor="mm")
    d.rectangle((1138, 69, 1270, 92), fill="#e0e4e4", outline="#777e82", width=2)
    d.text((1204, 79), "CV-01", font=font(17, True), fill="#30373c", anchor="mm")
    im.save(folder / "panel.png")
    side = ((0, .34), (1, .34), (1, .99), (0, .99))
    plain = ((0, .07), (1, .07), (1, .29), (0, .29))
    return plain, plain, side, side, plain, plain


def conveyor():
    """Roller conveyor inlet, 1.20 m long (+X = travel), 0.46 m between frames."""
    length, inner, d = 1.20, .46, .05
    pitch = .075
    a = Asset("roller_conveyor", (length, inner + .10, ROLLER_TOP + .06), 85., (.35, .005, .0001),
              "设计标称轻型辊筒输送线入口段（辊径 50 mm、辊距 75 mm）；场景中固定，辊筒不转动。", library=WH,
              friction_basis="钢辊面的设计接触参数，未经实测标定。",
              origin="floor under the inlet end, centred between frames; +X is the direction of travel",
              roller_top_m=ROLLER_TOP, inner_width_m=inner, roller_pitch_m=pitch)
    frame_uv = conveyor_panel(a.folder)
    a.material("frame", (1, 1, 1), rough=.53, metal=.34, texture="panel.png")
    a.material("roller", (.70, .73, .74), rough=.37, metal=.63)
    a.material("roller_end", (.43, .48, .50), rough=.47, metal=.46)
    a.material("rail", (.69, .72, .74), rough=.49, metal=.38)
    a.material("leg", (.45, .49, .51), rough=.55, metal=.42)
    a.material("sensor", (.87, .48, .10), rough=.50)
    a.material("reflector", (.64, .70, .69), rough=.38)
    a.material("sensor_lens", (.040, .087, .094), rough=.25)
    axis_z = ROLLER_TOP - d/2
    xs = np.arange(.05, length - .02, pitch)
    for i, x in enumerate(xs):
        end = inner/2 - .008
        a.mesh["roller"].tube((x, -end, axis_z), (x, end, axis_z), d/2, 20)
        for sy in (-1, 1):
            a.mesh["roller_end"].tube((x, sy*end, axis_z), (x, sy*inner/2, axis_z), d/2, 20)
        a.collision(f"roller_{i:02d}", (x, 0, axis_z), (d, d, inner), .4, shape="cylinder",
                    quat=(np.cos(np.pi/4), np.sin(np.pi/4), 0, 0))
    for s in (-1, 1):
        y = s*(inner/2 + .025)
        a.mesh["frame"].box((length/2, y, axis_z), (length, .05, .09), face_uv=frame_uv)
        a.collision(f"frame_{int(s > 0)}", (length/2, y, axis_z), (length, .05, .09), 4)
        # Side guide rail above the rollers keeps totes on the line.
        a.mesh["rail"].box((length/2 + .05, y - s*.012, ROLLER_TOP + .045), (length - .10, .008, .03))
        a.collision(f"guide_{int(s > 0)}", (length/2 + .05, y - s*.012, ROLLER_TOP + .045), (length - .10, .008, .03), .5)
        for i, x in enumerate((.08, length - .08)):
            a.mesh["leg"].box((x, y, (axis_z - .045)/2), (.04, .04, axis_z - .045))
            a.collision(f"leg_{int(s > 0)}_{i}", (x, y, (axis_z - .045)/2), (.04, .04, axis_z - .045), 1)
        a.mesh["leg"].box((length/2, y, .12), (length - .16, .03, .03))
    # Flush-mounted through-beam photo-eye and reflector at the inlet.
    sensor_z = ROLLER_TOP + .004
    a.mesh["sensor"].box((.16, inner/2 - .00006, sensor_z), (.027, .00012, .024))
    a.mesh["sensor_lens"].box((.16, inner/2 - .00016, sensor_z), (.014, .00008, .014))
    a.mesh["reflector"].box((.16, -inner/2 + .00006, sensor_z), (.022, .00012, .022))
    a.save()


if __name__ == "__main__":
    for key, code, rgb, colour, kg in (
        ("tote_a", "A-03-17", (.26, .52, .63), "#347798", 1.2),
        ("tote_b", "A-03-71", (.26, .52, .63), "#347798", 1.0),
        ("tote_c", "B-11-04", (.66, .26, .20), "#bc5543", 1.5),
    ):
        tote(key, code, rgb, colour, kg)
    amr()
    conveyor()
    (WH / "LICENSE").write_text("Procedural models and labels in this folder: CC0-1.0. Location codes are fictional.\n",
                                encoding="utf-8")
