"""Visual fixtures for the wind-turbine assembly bay, in metres."""

from math import cos, pi, sin, tau
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from scenes.pharmacy_v0.shopfit import box, camera, graphic, numbers, tube


def graphics(directory):
    """Create the original floor finish, HMI and electrical warning plate."""
    rng = np.random.default_rng(32)
    pixels = np.full((512, 512), 183.0)
    for grid, strength in ((10, 6), (44, 3), (128, 2), (512, 1.5)):
        layer = rng.normal(128, 17, (grid, grid)).clip(0, 255).astype(np.uint8)
        layer = Image.fromarray(layer).resize((512, 512), Image.Resampling.BICUBIC)
        pixels += (np.asarray(layer, dtype=float) - 128) * (strength / 17)
    floor = Image.fromarray(np.clip(pixels[..., None] + (0, 2, 3), 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(floor, "RGBA")
    for _ in range(68):
        x, y = rng.integers(4, 505, size=2)
        run = rng.integers(3, 32)
        draw.line((int(x), int(y), int(x + run), int(y + rng.integers(-2, 3))),
                  fill=(69, 76, 80, int(rng.integers(7, 24))))
    floor.save(directory / "epoxy.png")

    screen = Image.new("RGB", (480, 300), "#e8eef0")
    draw = ImageDraw.Draw(screen)
    draw.rectangle((0, 0, 479, 66), fill="#183751")
    draw.text((22, 13), "NORTHLINE   /   BAY 04", font=ImageFont.load_default(size=29), fill="white")
    for row, (key, value) in enumerate((("WORKCELL", "FASTENER SORT"), ("CONVEYOR", "READY"),
                                        ("ENCLOSURE", "CLOSED"))):
        y = 84 + row * 65
        draw.rectangle((12, y, 467, y + 53), fill=("#d8e2e8", "#f7fafb")[row % 2])
        draw.text((25, y + 11), key, font=ImageFont.load_default(size=21), fill="#31434d")
        draw.text((246, y + 11), value, font=ImageFont.load_default(size=21), fill="#196053")
    screen.save(directory / "bay_hmi.png")

    sign = Image.new("RGB", (480, 200), "#24313c")
    draw = ImageDraw.Draw(sign)
    draw.rounded_rectangle((8, 8, 471, 191), radius=9, fill="#edba37")
    draw.polygon(((105, 26), (178, 162), (30, 162)), fill="#24313c")
    draw.polygon(((109, 61), (77, 115), (101, 115), (91, 144), (131, 99), (106, 99)), fill="#edba37")
    draw.text((196, 41), "CAUTION", font=ImageFont.load_default(size=40), fill="#20272b")
    draw.text((196, 108), "ELECTRICAL PANEL", font=ImageFont.load_default(size=25), fill="#20272b")
    sign.save(directory / "bay_warning.png")


def finishes(assets, prefix):
    ET.SubElement(assets, "texture", name="bay_epoxy_rgb", type="2d", file=f"{prefix}epoxy.png")
    # Keep the floor material identifier so the original contact geom is identical in every variant.
    material = ET.SubElement(assets, "material", name="epoxy_green", rgba=".92 .94 .95 1", roughness=".38",
                             metallic="0", texrepeat="3 3", specular=".25")
    ET.SubElement(material, "layer", role="rgb", texture="bay_epoxy_rgb")
    for name, rgb, rough, metal, glow in (
        ("cladding", (.80, .82, .83), .76, 0, 0),
        ("plinth", (.55, .59, .61), .76, 0, 0),
        ("structure", (.62, .67, .71), .55, .28, 0),
        ("powder", (.86, .88, .89), .48, .03, 0),
        ("daylight", (.82, .91, .98), .28, 0, 1.7),
        ("cloud", (.73, .83, .88), .59, 0, .65),
        ("diffuser", (.96, .98, 1.), .37, 0, 4.8),
        ("graphite", (.063, .079, .091), .60, .05, 0),
        ("aluminum", (.62, .67, .71), .31, .62, 0),
        ("casting", (.78, .81, .82), .48, .24, 0),
        ("flange", (.53, .60, .65), .31, .64, 0),
        ("machine_blue", (.10, .28, .48), .44, .12, 0),
        ("tote_grey", (.34, .40, .44), .61, 0, 0),
        ("tote_rib", (.40, .47, .51), .58, 0, 0),
        ("yellow", (.93, .68, .13), .62, .02, 0),
        ("yellow_worn", (.58, .48, .26), .68, 0, 0),
        ("red", (.70, .11, .07), .35, 0, 0),
        ("green", (.26, .74, .52), .37, 0, .65),
    ):
        ET.SubElement(assets, "material", name=f"bay_{name}", rgba=numbers((*rgb, 1)),
                      roughness=str(rough), metallic=str(metal), emission=str(glow))


def floor_marks(world):
    # Main pedestrian lane and the three exposed sides of the sorting cell.
    for name, pos, half in (
        ("aisle_north", (0, 1.87), (3.87, .023)), ("aisle_south", (0, 2.75), (3.87, .023)),
        ("cell_south", (.13, -1.07), (1.23, .021)), ("cell_north", (.13, .43), (1.23, .021)),
        ("cell_east", (1.38, -.32), (.021, .774)),
    ):
        box(world, f"bay_{name}", (*pos, .0028), (*half, .0005), "bay_yellow")

    rng = np.random.default_rng(27)
    for i in range(17):
        x = rng.uniform(-.99, 1.27)
        y = rng.choice((-1.07, .43)) + rng.uniform(-.020, .020)
        box(world, f"bay_paint_scuff_{i}", (x, y, .00345), (rng.uniform(.006, .029), .0012, .00012),
            "bay_yellow_worn")


def hall(world):
    # Opposed clerestories set the scale in both the front and the robot-side camera angles.
    for side, x in (("east", 3.88), ("west", -3.88)):
        box(world, f"bay_{side}_low", (x, 0, .52), (.06, 3.88, .52), "bay_plinth")
        box(world, f"bay_{side}_high", (x, 0, 3.82), (.06, 3.88, .79), "bay_cladding")
        for i, y in enumerate((-3.23, -1.94, -.65, .65, 1.94, 3.23)):
            pane = "daylight" if (i % 3) else "cloud"
            box(world, f"bay_{side}_window_{i}", (x, y, 2.035), (.025, .64, .995), f"bay_{pane}")
        for i, y in enumerate((-3.87, -2.58, -1.29, 0, 1.29, 2.58, 3.87)):
            box(world, f"bay_{side}_mullion_{i}", (x, y, 2.04), (.072, .022, 1.02), "bay_powder")
            box(world, f"bay_{side}_panel_seam_{i}", (x, y, 3.81), (.062, .005, .77), "bay_structure")
        for i, z in enumerate((1.05, 1.86, 3.03)):
            box(world, f"bay_{side}_transom_{i}", (x, 0, z), (.072, 3.88, .026), "bay_powder")

    for side, y in (("south", -3.84), ("north", 3.84)):
        box(world, f"bay_{side}_wall", (0, y, 2.31), (3.91, .055, 2.31), "bay_cladding")
        box(world, f"bay_{side}_skirting", (0, y * .982, .14), (3.87, .03, .14), "bay_plinth")
        for i, x in enumerate((-2.96, -1.48, 0, 1.48, 2.96)):
            box(world, f"bay_{side}_column_{i}", (x, y * .965, 2.24), (.075, .075, 2.24), "bay_structure")
            box(world, f"bay_{side}_shoe_{i}", (x, y * .965, .056), (.107, .105, .054), "bay_plinth")
    box(world, "bay_roof", (0, 0, 4.61), (3.92, 3.87, .06), "bay_cladding")
    for i, x in enumerate((-3.05, -1.52, 0, 1.52, 3.05)):
        box(world, f"bay_roof_girder_{i}", (x, 0, 4.43), (.075, 3.83, .12), "bay_structure")
    for i, y in enumerate((-2.8, -1.4, 0, 1.4, 2.8)):
        box(world, f"bay_roof_purlin_{i}", (0, y, 4.50), (3.85, .044, .047), "bay_structure")


def gantry(world):
    for side, y in (("north", 2.18), ("south", -2.18)):
        box(world, f"bay_runway_{side}", (.06, y, 3.17), (2.72, .082, .082), "bay_powder")
        box(world, f"bay_runway_rail_{side}", (.06, y, 3.275), (2.72, .018, .022), "bay_aluminum")
        for i, x in enumerate((-2.39, 2.53)):
            box(world, f"bay_gantry_post_{side}_{i}", (x, y, 1.54), (.072, .084, 1.54), "bay_powder")
            box(world, f"bay_gantry_foot_{side}_{i}", (x, y, .026), (.135, .146, .024), "bay_structure")
            tube(world, f"bay_gantry_brace_{side}_{i}", (x, y, 2.64),
                 (x + (.4 if x < 0 else -.4), y, 3.09), .033, "bay_structure")
    x, y = 1.41, -.91
    box(world, "bay_bridge", (x, 0, 3.40), (.105, 2.23, .105), "bay_powder")
    box(world, "bay_bridge_rail", (x - .11, 0, 3.345), (.026, 2.15, .019), "bay_aluminum")
    body_z = 3.19
    box(world, "bay_hoist_trolley", (x - .095, y, 3.32), (.11, .17, .046), "bay_graphite")
    tube(world, "bay_hoist_motor", (x - .17, y - .14, body_z), (x - .17, y + .14, body_z), .079,
         "bay_machine_blue")
    tube(world, "bay_hoist_cap", (x - .17, y - .168, body_z), (x - .17, y - .139, body_z), .066,
         "bay_aluminum")
    for i, dy in enumerate((-.019, .019)):
        tube(world, f"bay_hoist_cable_{i}", (x - .17, y + dy, 3.12), (x - .17, y + dy, 2.52), .004,
             "bay_graphite")
    box(world, "bay_hoist_block", (x - .17, y, 2.49), (.040, .055, .035), "bay_yellow")
    hook = [(x - .17, y + .045 * sin(angle), 2.40 + .049 * cos(angle))
            for angle in np.linspace(0, 1.63 * pi, 11)]
    for i, (a, b) in enumerate(zip(hook, hook[1:])):
        tube(world, f"bay_hoist_hook_{i}", a, b, .008, "bay_flange")


def cabinet(world, assets, prefix):
    x, y = 1.76, -.97
    box(world, "bay_cabinet_base", (x, y, .058), (.235, .343, .054), "bay_graphite")
    box(world, "bay_cabinet_case", (x, y, .86), (.236, .355, .751), "bay_powder")
    for i, yy in enumerate((y - .168, y + .168)):
        box(world, f"bay_cabinet_door_{i}", (x - .241, yy, .55), (.008, .162, .414), "bay_cladding")
        tube(world, f"bay_cabinet_handle_{i}", (x - .256, yy + .074, .56),
             (x - .256, yy + .074, .68), .008, "bay_graphite")
    box(world, "bay_cabinet_panel", (x - .247, y - .01, 1.292), (.011, .231, .232), "bay_cladding")
    box(world, "bay_cabinet_bezel", (x - .260, y - .01, 1.357), (.009, .173, .112), "bay_graphite")
    graphic(world, assets, "bay_display", (x - .270, y - .01, 1.357), .316, .197, f"{prefix}bay_hmi.png")
    graphic(world, assets, "bay_warning", (x - .251, y + .075, .80), .169, .070, f"{prefix}bay_warning.png")
    for i, (dy, radius, material) in enumerate(((-.105, .012, "green"), (-.053, .012, "graphite"),
                                                (.036, .020, "red"))):
        tube(world, f"bay_cabinet_button_{i}", (x - .258, y + dy, 1.171), (x - .272, y + dy, 1.171),
             radius, f"bay_{material}")
    tube(world, "bay_status_stem", (x, y - .22, 1.611), (x, y - .22, 1.697), .015, "bay_graphite")
    tube(world, "bay_status_green", (x, y - .22, 1.695), (x, y - .22, 1.742), .023, "bay_green")
    for i in range(6):
        box(world, f"bay_cabinet_vent_{i}", (x, y - .357, 1.13 + .022 * i), (.083, .002, .003), "bay_graphite")
    cable = ((x + .13, y - .358, .27), (x + .13, y - .41, .13), (x + .055, y - .55, .022),
             (x + .11, y - .64, .016), (x + .30, y - .72, .016), (2.33, -2.02, .016))
    for i, (a, b) in enumerate(zip(cable, cable[1:])):
        tube(world, f"bay_cabinet_cable_{i}", a, b, .012, "bay_graphite")


def annular_mesh(assets, name, profile, steps=64):
    """Revolve a closed (axial X, radius) cross-section into a flanged ring."""
    vertices = []
    faces = []
    for x, radius in profile:
        vertices.extend((x, radius * cos(tau * i / steps), radius * sin(tau * i / steps)) for i in range(steps))
    for section in range(len(profile)):
        a, b = section * steps, ((section + 1) % len(profile)) * steps
        for i in range(steps):
            j = (i + 1) % steps
            faces.extend(((a + i, a + j, b + j), (a + i, b + j, b + i)))
    ET.SubElement(assets, "mesh", name=name, vertex=numbers(np.ravel(vertices)),
                  face=" ".join(str(index) for face in faces for index in face), smoothnormal="true")


def component_stands(world, assets):
    annular_mesh(assets, "bay_hub_shell", ((-.18, .66), (-.15, .76), (-.09, .785),
                 (.22, .70), (.32, .62), (.34, .52), (.23, .51), (-.18, .59)))
    annular_mesh(assets, "bay_hub_flange", ((-.230, .594), (-.230, .734), (-.204, .755),
                 (-.171, .745), (-.165, .602), (-.174, .582)))
    for i, (x, y, scale) in enumerate(((2.89, .66, 1), (3.21, -2.49, .78))):
        z = .54 + scale * .71
        stand = ET.SubElement(world, "frame", pos=numbers((x, y, .002)))
        box(stand, f"bay_hub_skid_{i}", (.05, 0, .065), (.46, .82 * scale, .063), "bay_machine_blue")
        for j, dy in enumerate((-.46 * scale, .46 * scale)):
            box(stand, f"bay_hub_skid_block_{i}_{j}", (-.02, dy, .289), (.32, .102, .175), "bay_machine_blue")
            tube(stand, f"bay_hub_brace_{i}_{j}", (.33, dy * 1.31, .14), (.23, dy, .49), .038, "bay_structure")
        # One dark bore is visible through the silver front ring, like the reference assembly line.
        tube(stand, f"bay_hub_bore_{i}", (.16, 0, z), (.30, 0, z), .54 * scale, "bay_graphite")
        for key, material in (("shell", "casting"), ("flange", "flange")):
            mesh = f"bay_hub_{key}"
            part = mesh if i == 0 else f"{mesh}_{i}"
            if i:
                mount = assets.find(f"mesh[@name='{mesh}']")
                ET.SubElement(assets, "mesh", {**mount.attrib, "name": part, "scale": numbers((scale,) * 3)})
            ET.SubElement(stand, "geom", name=f"{mesh}_{i}", type="mesh", mesh=part, pos=numbers((0, 0, z)),
                          material=f"bay_{material}", group="2", contype="0", conaffinity="0")
        for j in range(28):
            t = tau * j / 28
            fy, fz = .682 * scale * cos(t), z + .682 * scale * sin(t)
            tube(stand, f"bay_flange_insert_{i}_{j}", (-.236 * scale, fy, fz), (-.227 * scale, fy, fz),
                 .016 * scale, "bay_graphite")


def tote(world, name, x, y, z):
    hx, hy, h, t = .218, .171, .224, .012
    box(world, f"{name}_floor", (x, y, z + t), (hx, hy, t), "bay_tote_grey")
    for i, s in enumerate((-1, 1)):
        box(world, f"{name}_end_{i}", (x + s * (hx - t), y, z + h/2), (t, hy, h/2), "bay_tote_grey")
        box(world, f"{name}_side_{i}", (x, y + s * (hy - t), z + h/2), (hx - 2*t, t, h/2), "bay_tote_grey")
        box(world, f"{name}_lip_end_{i}", (x + s * (hx - t), y, z + h - t), (.017, hy, t), "bay_tote_rib")
        box(world, f"{name}_lip_side_{i}", (x, y + s * (hy - t), z + h - t), (hx, .017, t), "bay_tote_rib")
        box(world, f"{name}_grip_{i}", (x + s * (hx + .004), y, z + .173), (.004, .051, .015), "bay_graphite")
        for j, r in enumerate((-.155, -.074, .074, .155)):
            box(world, f"{name}_side_rib_{i}_{j}", (x + r, y + s * (hy - .003), z + .107),
                (.009, .006, .098), "bay_tote_rib")
        for j, r in enumerate((-.121, .121)):
            box(world, f"{name}_end_rib_{i}_{j}", (x + s * hx, y + r, z + .107),
                (.006, .009, .098), "bay_tote_rib")
    box(world, f"{name}_card", (x - hx - .008, y + .083, z + .118), (.0018, .025, .019), "bay_powder")


def line_supply(world):
    # Cart parked on the supply side and a pallet outside the robot aisle.
    x, y = .59, 1.23
    box(world, "bay_supply_cart", (x, y, .147), (.333, .258, .033), "bay_machine_blue")
    for i, dx in enumerate((-.258, .258)):
        for j, dy in enumerate((-.203, .203)):
            cx, cy = x + dx, y + dy
            tube(world, f"bay_cart_wheel_{i}_{j}", (cx, cy - .022, .062), (cx, cy + .022, .062), .060,
                 "bay_graphite")
            tube(world, f"bay_cart_hub_{i}_{j}", (cx, cy - .026, .062), (cx, cy + .026, .062), .024,
                 "bay_aluminum")
    for i, dy in enumerate((-.212, .212)):
        tube(world, f"bay_cart_push_{i}", (x + .29, y + dy, .17), (x + .43, y + dy, .93), .018, "bay_aluminum")
    tube(world, "bay_cart_handle", (x + .43, y - .212, .93), (x + .43, y + .212, .93), .023, "bay_graphite")
    tote(world, "bay_cart_lower", x, y, .180)
    tote(world, "bay_cart_upper", x + .014, y + .012, .404)
    box(world, "bay_return_pallet", (-1.74, -.82, .06), (.42, .44, .058), "bay_machine_blue")
    for i, y in enumerate((-1.02, -.62)):
        for j in range(2 + i):
            tote(world, f"bay_return_tote_{i}_{j}", -1.74, y, .118 + j * .224)


def fit_out(world, assets, prefix):
    hall(world)
    floor_marks(world)
    gantry(world)
    cabinet(world, assets, prefix)
    component_stands(world, assets)
    line_supply(world)


def illumination(world):
    for i, (x, y) in enumerate(((-2.64, -1.44), (-2.64, 1.36), (-.59, -1.44), (-.59, 1.36),
                                 (1.90, -1.44), (1.90, 1.36))):
        tube(world, f"bay_lamp_drop_{i}", (x, y, 4.50), (x, y, 3.99), .012, "bay_structure")
        box(world, f"bay_lamp_housing_{i}", (x, y, 3.954), (.465, .096, .043), "bay_powder")
        box(world, f"bay_lamp_lens_{i}", (x, y, 3.908), (.437, .079, .004), "bay_diffuser")
        ET.SubElement(world, "light", name=f"bay_highbay_{i}", pos=numbers((x, y, 3.875)),
                      dir=numbers((.14 if x < 0 else -.19, -.24 * np.sign(y), -1)),
                      type="spot", cutoff="79", exponent="2", diffuse=".73 .75 .78", specular=".18 .18 .18",
                      intensity="540000", bulbradius=".40", castshadow=str(i in (2, 5)).lower())
    # The rasteriser has no reflected room light; fill the camera-facing fronts as the windows do.
    for i, (dx, dy) in enumerate(((.68, .24), (-.68, -.26))):
        ET.SubElement(world, "light", name=f"gi_bay_windows_{i}", dir=numbers((dx, dy, -.48)),
                      type="directional", diffuse=".36 .38 .40", specular=".07 .07 .08",
                      intensity="75000", castshadow="false")


def review_cameras(world):
    camera(world, "overview", (-.73, -1.51, 1.62), (.56, -.31, .88), 49)
    camera(world, "review_factory", (-2.41, -2.87, 2.28), (1.08, -.13, 1.48), 54)
    camera(world, "review_rear_right", (-.79, -1.70, 1.99), (.44, -.26, .84), 56)
    camera(world, "review_front", (2.19, -.30, 1.55), (.22, -.31, .87), 56)
    camera(world, "review_left_side", (.16, 1.95, 1.78), (.42, -.34, .90), 55)
    camera(world, "review_top", (.27, -.22, 2.85), (.34, -.35, .85), 60)
