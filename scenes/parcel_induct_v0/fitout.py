"""Visual-only fit-out for the parcel induction hall. Dimensions are in metres."""

from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from scenes.pharmacy_v0.shopfit import box, numbers, tube


def materials(assets, texture_dir, relative_dir):
    colors = {
        "concrete": ((.54, .56, .55), .87, 0),
        "hall_wall": ((.76, .79, .77), .9, 0),
        "roof": ((.51, .55, .54), .76, .24),
        "structure": ((.30, .35, .36), .58, .42),
        "arch": ((.90, .34, .066), .49, .17),
        "blue": ((.10, .34, .61), .52, .20),
        "belt_background": ((.21, .23, .235), .88, 0),
        "arch_dark": ((.10, .12, .125), .58, .15),
        "hardware": ((.63, .66, .64), .45, .60),
        "lane": ((.78, .78, .68), .85, 0),
        "safety": ((.87, .61, .20), .75, 0),
        "red": ((.76, .045, .033), .42, 0),
        "beacon": ((.30, .85, .36), .44, 0),
        "lamp": ((.95, .96, .93), .64, 0),
        "glazing": ((.75, .82, .84), .56, 0),
        "mailer_grey": ((.67, .68, .65), .45, 0),
        "mailer_white": ((.86, .84, .77), .41, 0),
        "mailer_green": ((.26, .44, .26), .40, 0),
        "mailer_black": ((.17, .18, .18), .42, 0),
        "kraft_stock": ((.60, .43, .27), .82, 0),
    }
    emission = {"lamp": "1.25", "glazing": ".46", "beacon": ".5", "roof": ".09"}
    for name, (rgb, rough, metal) in colors.items():
        mat = ET.SubElement(assets, "material", name=name, rgba=numbers((*rgb, 1)),
                            roughness=str(rough), metallic=str(metal))
        if name in emission:
            mat.set("emission", emission[name])

    # The artwork is printed in place. Generate it once when building the base variant.
    if not relative_dir.startswith("..") or not (texture_dir / "floor.png").exists():
        print_graphics(texture_dir)
    for name, material, repeat in (("floor", "concrete", "8 8"), ("station", "station_print", "1 1"),
                                    ("mailer", "mailer_print", "1 1")):
        ET.SubElement(assets, "texture", name=name, type="2d", file=f"{relative_dir}/{name}.png")
        mat = assets.find(f"material[@name='{material}']")
        if mat is None:
            mat = ET.SubElement(assets, "material", name=material, roughness=".8")
        mat.set("texrepeat", repeat)
        if name == "floor":
            mat.set("rgba", "1 1 1 1")
        ET.SubElement(mat, "layer", role="rgb", texture=name)


def print_graphics(directory):
    directory.mkdir(exist_ok=True)
    rng = np.random.default_rng(32)
    noise = rng.normal(0, 2.5, (256, 256, 1))
    floor = Image.fromarray(np.uint8(np.clip(np.array([95, 101, 100]) + noise, 0, 255)))
    d = ImageDraw.Draw(floor)
    for _ in range(44):
        x, y = rng.integers(6, 242, 2)
        d.line((x, y, x + int(rng.integers(2, 13)), y + 2), fill="#555e5a")
    floor.save(directory / "floor.png")

    plate = Image.new("RGB", (512, 192), "#eae9db")
    d = ImageDraw.Draw(plate)
    d.rectangle((0, 0, 511, 191), fill="#232a2c")
    d.rectangle((8, 8, 503, 183), fill="#edede1")
    d.rectangle((15, 15, 111, 176), fill="#e37f2b")
    d.text((27, 57), "04", fill="#1b2327", font=ImageFont.load_default(size=59))
    d.text((130, 43), "YUANZHI POST", fill="#1b2327", font=ImageFont.load_default(size=40))
    d.text((131, 112), "INDUCTION  /  SCAN", fill="#1b2327", font=ImageFont.load_default(size=30))
    plate.save(directory / "station.png")

    label = Image.new("RGB", (128, 80), "#e4e3d7")
    d = ImageDraw.Draw(label)
    d.text((8, 4), "YZ POST", fill="#343733", font=ImageFont.load_default(size=16))
    for x in range(9, 119, 4):
        d.rectangle((x, 29, x + int(rng.integers(0, 2)), 55), fill="#343733")
    d.line((8, 64, 118, 64), fill="#696951", width=2)
    label.save(directory / "mailer.png")


def decor(world, name, pos, half, material, *, quat=None):
    return box(world, f"decor_{name}", pos, half, material, quat=quat)


def beam(world, name, start, end, radius, material):
    tube(world, f"decor_{name}", start, end, radius, material)


def pitch(degrees):
    angle = np.radians(degrees) / 2
    return np.cos(angle), 0., np.sin(angle), 0.


def hall_shell(world):
    box(world, "hall_floor", (0, 0, -.008), (4, 4, .01), "concrete", collision=True)
    box(world, "hall_wall_back", (-3.8, 0, 2.25), (.06, 3.8, 2.25), "hall_wall")
    box(world, "hall_wall_far", (3.8, 0, 2.25), (.06, 3.8, 2.25), "hall_wall")
    box(world, "hall_wall_right", (0, -3.8, 2.25), (3.8, .06, 2.25), "hall_wall")
    box(world, "hall_wall_left", (0, 3.8, 2.25), (3.8, .06, 2.25), "hall_wall")
    decor(world, "roof", (0, 0, 4.50), (3.79, 3.79, .035), "roof")
    for i, y in enumerate(np.arange(-3.58, 3.71, .26)):
        decor(world, f"roof_seam_{i}", (0, y, 4.46), (3.77, .012, .015), "structure")
    for i, x in enumerate((-3.70, 3.70)):
        for j, z in enumerate((.08, 2.39, 2.45)):
            decor(world, f"wall_girt_{i}_{j}", (x, 0, z), (.032, 3.65, .025), "structure")
    for i, y in enumerate((-2.75, -.90, .95, 2.80)):
        for sign in (-1, 1):
            x = sign * 3.71
            decor(world, f"bay_column_{i}_{sign}", (x, y, 2.20), (.07, .08, 2.20), "structure")
            decor(world, f"clerestory_{i}_{sign}", (x, y + .72, 3.68), (.019, .54, .24), "glazing")
            decor(world, f"window_bar_{i}_{sign}", (x - sign * .023, y + .72, 3.68),
                  (.014, .014, .24), "structure")
        decor(world, f"truss_chord_{i}", (0, y, 4.02), (3.76, .035, .035), "structure")
        for j, x in enumerate(np.arange(-3.6, 3.1, .9)):
            beam(world, f"truss_web_{i}_{j}", (x, y, 4.05), (x + .45, y, 4.46), .018, "structure")
            beam(world, f"truss_return_{i}_{j}", (x + .45, y, 4.46), (x + .9, y, 4.05), .018, "structure")
        for j, x in enumerate((-2.45, -.80, .85, 2.50)):
            decor(world, f"bay_light_{i}_{j}", (x, y, 3.96), (.47, .075, .023), "lamp")

    for side in (-1, 1):
        box(world, f"hall_floor_line_{side}", (-.76 + .31 * side, -.42, .00215),
            (.015, 2.45, .00010), "safety")
    for i in range(7):
        box(world, f"hall_floor_line_cross_{i}", (-1.46 + .19 * i, -1.95, .00215),
            (.043, .29, .00010), "lane")


def scanner(world, belt_x, belt_y):
    y = belt_y + .85
    for i, x in enumerate((belt_x - .27, belt_x + .27)):
        box(world, f"hall_arch_post_{i}", (x, y, .62), (.03, .05, .62), "arch")
        for j, z in enumerate((.14, 1.07)):
            decor(world, f"arch_bolt_{i}_{j}", (x, y - .051, z), (.006, .002, .006), "hardware")
    box(world, "hall_arch_beam", (belt_x, y, 1.28), (.308, .131, .090), "arch")
    box(world, "hall_arch_scanner", (belt_x, y, 1.17), (.175, .087, .022), "arch_dark")
    box(world, "hall_arch_beacon", (belt_x + .23, y, 1.405), (.023, .023, .036), "beacon")
    decor(world, "station_sign", (belt_x, y - .1313, 1.285), (.131, .00028, .040), "station_print")
    decor(world, "optics_strip", (belt_x, y - .047, 1.147), (.132, .014, .002), "glazing")
    # The operator station is on the far side of the line, beyond the original rail.
    decor(world, "console_stand", (1.17, y + .15, .59), (.036, .046, .46), "structure")
    decor(world, "console_box", (1.17, y + .15, 1.07), (.108, .127, .058), "arch")
    decor(world, "console_keyboard", (1.17, y + .165, 1.132), (.072, .084, .006), "arch_dark")
    for i in range(4):
        for j in range(7):
            decor(world, f"key_{i}_{j}", (1.12 + .027 * i, y + .105 + .018 * j, 1.139),
                  (.009, .006, .0014), "structure")
    decor(world, "console_stop", (1.098, y + .05, 1.136), (.017, .019, .009), "red")
    decor(world, "console_screen", (1.26, y + .195, 1.23), (.016, .10, .064), "arch_dark")
    decor(world, "console_display", (1.243, y + .195, 1.23), (.002, .082, .048), "glazing")
    beam(world, "scanner_grip", (1.13, y + .266, 1.14), (1.15, y + .267, 1.19), .013, "arch_dark")
    decor(world, "scanner_handset", (1.13, y + .267, 1.19), (.040, .024, .013), "arch_dark")
    for i, (a, b) in enumerate(zip(
        [(1.16, y + .26, 1.14), (1.18, y + .30, .92), (1.23, y + .27, .79)],
        [(1.18, y + .30, .92), (1.23, y + .27, .79), (1.23, y + .15, .52)],
    )):
        beam(world, f"console_cable_{i}", a, b, .0032, "arch_dark")


def main_line(world):
    # Downstream landing feeds the blue-sided background sorter.
    decor(world, "transfer_belt", (1.172, .79, .713), (.148, .173, .017), "belt_background")
    decor(world, "transfer_backplate", (1.172, .96, .714), (.148, .013, .047), "arch")
    for i in range(18):
        y = -2.91 + i * .329
        decor(world, f"main_carrier_{i}", (1.65, y, .735), (.33, .157, .025), "belt_background")
        for side in (-1, 1):
            x = 1.65 + side * .346
            decor(world, f"main_panel_{i}_{side}", (x, y, .699), (.018, .161, .087), "blue")
            decor(world, f"main_fastener_{i}_{side}", (x + .019 * side, y, .705), (.002, .008, .007), "hardware")
        if i % 3 == 0:
            for side in (-1, 1):
                decor(world, f"main_leg_{i}_{side}", (1.65 + side * .27, y, .31),
                      (.023, .027, .31), "structure")
        if i in (1, 4, 11, 12, 16):
            decor(world, f"main_carton_{i}", (1.60, y, .815), (.079, .047, .054), "kraft_stock")
    for i, y in enumerate((-2.05, 1.60, 2.46)):
        decor(world, f"background_chute_{i}", (2.33, y, .691), (.347, .25, .030), "belt_background", quat=pitch(13))
        for sign in (-1, 1):
            decor(world, f"background_chute_side_{i}_{sign}", (2.33, y + sign * .251, .748),
                  (.347, .016, .057), "arch", quat=pitch(13))
        for side in (-1, 1):
            decor(world, f"satellite_post_{i}_{side}", (2.62, y + side * .252, .61),
                  (.025, .022, .61), "arch")
        decor(world, f"satellite_hood_{i}", (2.62, y, 1.21), (.114, .283, .059), "arch")
        decor(world, f"satellite_optics_{i}", (2.62, y, 1.142), (.078, .21, .024), "arch_dark")
        decor(world, f"satellite_beacon_{i}", (2.66, y + .225, 1.289), (.014, .014, .022), "beacon")
        decor(world, f"satellite_chassis_{i}", (2.64, y, .26), (.12, .23, .21), "structure")
    for i, y in enumerate((-.95, -.60, -.25, .10, .45, .80)):
        decor(world, f"sorter_door_{i}", (3.43, y, .68), (.145, .169, .62), "blue")
        decor(world, f"sorter_handle_{i}", (3.28, y - .067, .84), (.012, .012, .04), "hardware")
        decor(world, f"sorter_bumper_{i}", (3.23, y, .14), (.040, .16, .035), "safety")


def stock_hopper(world, assets):
    # Soft packs are a static backdrop. The admitted parcels still enter on the flat laminate panel.
    decor(world, "hopper_bed", (.36, -1.49, .655), (.45, .391, .023), "arch_dark",
          quat=(.988, -.154, 0., 0.))
    for sign in (-1, 1):
        decor(world, f"hopper_side_{sign}", (.36 + sign * .454, -1.49, .77), (.022, .39, .114),
              "arch", quat=(.988, -.154, 0., 0.))
        decor(world, f"hopper_leg_{sign}", (.36 + sign * .38, -1.78, .34), (.028, .033, .34), "arch")
    decor(world, "hopper_back", (.36, -1.89, .83), (.452, .018, .126), "arch")
    decor(world, "hopper_lip", (.36, -1.102, .578), (.452, .014, .041), "arch")

    ring = [(-1, -.63), (-.46, -1), (.52, -.96), (.98, -.49), (.91, .62), (.41, 1), (-.56, .92), (-1, .52)]
    vertices = [(x, y, .05) for x, y in ring]
    vertices += [(x * .70, y * .68, .42 + .05 * (i % 3)) for i, (x, y) in enumerate(ring)]
    vertices += [(0, 0, .57), (0, 0, -.08)]
    faces = []
    for i in range(8):
        j = (i + 1) % 8
        faces.extend(((i, j, 8 + j), (i, 8 + j, 8 + i), (8 + i, 8 + j, 16), (j, i, 17)))
    ET.SubElement(assets, "mesh", name="soft_mailer", scale=".098 .063 .077",
                  vertex=numbers(np.ravel(vertices)), face=" ".join(str(i) for row in faces for i in row))
    rng = np.random.default_rng(11)
    shades = ("grey", "white", "green", "black", "white")
    for i in range(17):
        col, row = i % 5, i // 5
        x = .018 + col * .167 + rng.uniform(-.025, .025)
        y = min(-1.26, -1.76 + row * .18 + rng.uniform(-.046, .046))
        z = .688 + (-1.49 - y) * .312 + .008 * (i % 3)
        a = rng.uniform(-.9, .9)
        quat = (np.cos(a/2), 0., 0., np.sin(a/2))
        ET.SubElement(world, "geom", name=f"decor_soft_pack_{i}", type="mesh", mesh="soft_mailer",
                      pos=numbers((x, y, z)), quat=numbers(quat), material=f"mailer_{shades[i % len(shades)]}",
                      contype="0", conaffinity="0")
        decor(world, f"mailer_label_{i}", (x, y, z + .0425), (.038, .025, .0004), "mailer_print", quat=quat)
    for i, (x, y, z) in enumerate(((.05, -1.47, .728), (.28, -1.66, .784), (.61, -1.39, .714))):
        quat = (np.cos(.18 + .2*i), 0., 0., np.sin(.18 + .2*i))
        decor(world, f"hopper_carton_{i}", (x, y, z), (.070, .043, .030), "kraft_stock", quat=quat)
        decor(world, f"hopper_carton_label_{i}", (x, y, z + .0303), (.039, .026, .00022),
              "mailer_print", quat=quat)


def cage_cart(world, x, y):
    decor(world, "cart_bottom", (x, y, .15), (.27, .34, .019), "structure")
    for side in (-1, 1):
        for end in (-1, 1):
            decor(world, f"cart_post_{side}_{end}", (x + .26*side, y + .33*end, .56),
                  (.014, .014, .43), "structure")
            beam(world, f"cart_wheel_{side}_{end}", (x + .21*side, y + .25*end, .074),
                 (x + .26*side, y + .25*end, .074), .055, "arch_dark")
        for j in range(7):
            z = .21 + j * .121
            beam(world, f"cart_x_rail_{side}_{j}", (x - .26, y + side*.33, z), (x + .26, y + side*.33, z),
                 .004, "structure")
            beam(world, f"cart_y_rail_{side}_{j}", (x + side*.26, y - .33, z), (x + side*.26, y + .33, z),
                 .004, "structure")
            yy = y - .28 + j * .091
            beam(world, f"cart_y_upright_{side}_{j}", (x + side*.26, yy, .17), (x + side*.26, yy, .973),
                 .004, "structure")
            xx = x - .207 + j * .068
            beam(world, f"cart_x_upright_{side}_{j}", (xx, y + side*.33, .17), (xx, y + side*.33, .973),
                 .004, "structure")
    for i, (dx, dy, z) in enumerate(((-.11, -.12, .26), (.10, -.09, .26), (0, .15, .26), (.02, -.10, .45))):
        decor(world, f"cart_stock_{i}", (x + dx, y + dy, z), (.099, .102, .093), "kraft_stock")


def hall(world, assets, belt_x, belt_y, texture_dir, relative_dir):
    materials(assets, texture_dir, relative_dir)
    hall_shell(world)
    scanner(world, belt_x, belt_y)
    main_line(world)
    stock_hopper(world, assets)
    cage_cart(world, 2.68, -1.46)
