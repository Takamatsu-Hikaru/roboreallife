"""Bolt-sorting library: hex bolts, a molded tray, a slotted aluminum bench and labelled bins.

Run on a node with Pillow, PyYAML, NumPy and a CJK font (RRL_FONT / RRL_FONT_BOLD):
    python assets/build/bolts.py
Everything is original and distributed as CC0-1.0.
"""

import numpy as np
from PIL import Image, ImageDraw

from cartons import font
from common import ASSETS, Asset

BOLTS = ASSETS / "bolts"
BENCH_TOP = .76

# key, thread d (m), length under head (m), head across flats (m), head height (m), finish rgb, rough, metal, finish name
SIZES = [
    ("bolt_m16", .016, .060, .024, .010, (.78, .83, .89), .26, .64, "镀锌"),
    ("bolt_m20", .020, .080, .030, .0125, (.11, .118, .135), .29, .46, "发黑"),
    ("bolt_m24", .024, .090, .036, .015, (.60, .66, .70), .40, .64, "热镀锌"),
    # Same thread and finish as M20x80, 20 mm shorter (bolt_length_v0: tell them apart by length).
    ("bolt_m20x60", .020, .060, .030, .0125, (.11, .118, .135), .29, .46, "发黑"),
]
STEEL = 7850.0


def hexagon(mesh, z0, z1, across_flats):
    """Hex prism with corners on +-X: X extent = 2 x circumradius, Y extent = across flats."""
    r = across_flats / np.sqrt(3)
    pts = [(r*np.cos(k*np.pi/3), r*np.sin(k*np.pi/3)) for k in range(6)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        mesh.quad([(x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)])
    for k in range(1, 5):
        (xa, ya), (xb, yb) = pts[k], pts[k+1]
        mesh.tri([(pts[0][0], pts[0][1], z1), (xa, ya, z1), (xb, yb, z1)])
        mesh.tri([(pts[0][0], pts[0][1], z0), (xb, yb, z0), (xa, ya, z0)])


def bolt(row):
    key, d, length, af, hh, rgb, rough, metal, finish = row
    total = hh + length
    head_r = af / np.sqrt(3)
    mass = STEEL * (np.pi * (d/2)**2 * length * .93 + 3*np.sqrt(3)/2 * head_r**2 * hh)
    # X extent exactly as the compiled head box (its half size is written with 7 significant digits):
    # rounded to 1 µm the M16 and M24 failed the admission dimension check (rrl.admission.physics).
    a = Asset(key, (2 * float(f"{head_r:.7g}"), af, round(total, 6)), round(float(mass), 4), (.45, .02, .0001),
              f"ISO 4014 六角头螺栓 M{int(d*1000)}×{int(length*1000)} 公称尺寸，质量按钢密度 7850 kg/m³ 计算（螺纹段按 93% 实心）。",
              library=BOLTS, friction_basis="钢-钢设计接触参数，接触维度 4（含扭转摩擦），未经实测标定。",
              origin="geometric centre; head down, shank up (+Z)", thread=f"M{int(d*1000)}", finish=finish,
              grasp_z_from_bottom_m=round(hh + length * .55, 4))
    a.material("steel", rgb, rough=rough, metal=metal, specular="0.7", shininess="0.65")
    z0 = -total / 2
    hexagon(a.mesh["steel"], z0, z0 + hh, af)
    # Thread as a ridged lathe profile (crests and roots every pitch); slight chamfer at the tip.
    pitch = {16: .002, 20: .0025, 24: .003}[int(d*1000)]
    prof = [(d/2*.80, z0 + hh)]
    z = z0 + hh + .004
    prof.append((d/2*.98, z0 + hh + .002))
    while z < z0 + total - .002:
        prof += [(d/2, z), (d/2*.86, z + pitch/2)]
        z += pitch
    prof += [(d/2*.85, z0 + total), (0, z0 + total)]
    a.mesh["steel"].lathe(prof, n=20)
    # Box around the hex head: same envelope as the visual prism, flat bottom to stand on.
    a.collision("head", (0, 0, z0 + hh/2), (2*head_r, af, hh), .35, condim=4)
    a.collision("shank", (0, 0, z0 + hh + length/2), (d, d, length), .65, shape="cylinder", condim=4)
    a.save()


def slotted_post(mesh, x, y, z0, z1):
    """50 mm profile with beveled corners and a recessed longitudinal slot on each face."""
    edge = [(-.023, -.025), (-.004, -.025), (-.003, -.020),
            (.003, -.020), (.004, -.025), (.023, -.025)]
    ring = edge + [(-v, u) for u, v in edge] + [(-u, -v) for u, v in edge] + [(v, -u) for u, v in edge]
    for (u0, v0), (u1, v1) in zip(ring, ring[1:] + ring[:1]):
        p, q = (x + u0, y + v0), (x + u1, y + v1)
        mesh.quad([(*p, z0), (*q, z0), (*q, z1), (*p, z1)])
        mesh.tri([(x, y, z0), (*q, z0), (*p, z0)])
        mesh.tri([(x, y, z1), (*p, z1), (*q, z1)])


def brushed_surface(folder):
    rng = np.random.default_rng(482)
    grain = rng.normal(0, 1.8, (512, 1, 1)) + rng.normal(0, 1.2, (512, 768, 1))
    pixels = np.clip([183, 191, 196] + grain, 0, 255).astype(np.uint8)
    im = Image.fromarray(pixels)
    wear = ImageDraw.Draw(im, "RGBA")
    for _ in range(160):
        x, y = rng.integers((0, 0), (768, 512))
        end = (x + int(rng.integers(7, 58)), y + int(rng.integers(-3, 4)))
        wear.line([(x, y), end], fill=(79, 88, 94, 22), width=1)
    im.save(folder / "brushed.png")


def bench():
    a = Asset("workbench", (.60, .90, BENCH_TOP), 48., (.6, .005, .0001),
              "设计标称钳工工作台（钢架、复合板台面）。", library=BOLTS, origin="floor centre", top_height_m=BENCH_TOP)
    brushed_surface(a.folder)
    a.material("frame", (.64, .69, .73), rough=.36, metal=.55)
    a.material("top", (.73, .76, .79), rough=.50, metal=.30, texture="brushed.png")
    for sx in (-1, 1):
        for sy in (-1, 1):
            slotted_post(a.mesh["frame"], sx*.27, sy*.42, 0, BENCH_TOP-.03)
            a.collision(f"leg_{int(sx>0)}{int(sy>0)}", (sx*.27, sy*.42, (BENCH_TOP-.03)/2), (.05, .05, BENCH_TOP-.03), .6)
    a.mesh["frame"].box((0, 0, .152), (.514, .85, .016))
    for sx in (-1, 1):
        a.mesh["frame"].box((sx*.266, 0, .15), (.018, .85, .02))
    a.collision("shelf", (0, 0, .15), (.55, .85, .02), 2)
    a.mesh["top"].box((0, 0, BENCH_TOP-.015), (.60, .90, .03))
    a.collision("top", (0, 0, BENCH_TOP-.015), (.60, .90, .03), 6)
    a.save()


def pocket_lining(folder):
    rng = np.random.default_rng(108)
    grain = rng.normal(0, 2.2, (384, 512, 1))
    im = Image.fromarray(np.clip([82, 89, 95] + grain, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(im)
    # Recessed pocket outlines are printed on the liner: the grasp paths and support plane stay clear.
    for i in range(3):
        u = 35 + 147*i
        draw.rounded_rectangle((u, 34, u+144, 344), radius=14, outline="#666e76", width=3)
        draw.rounded_rectangle((u+3, 35, u+142, 342), radius=12, outline="#384046", width=3)
        draw.text((u+15, 62), f"0{i+1}", font=font(19, True), fill="#adb5bb", anchor="lt")
    im.save(folder / "pockets.png")


def tray(key="part_tray", front=.040):
    """Foam-lined part tray, 40 mm tall; bolts stand on the foam floor. `front`: height of the robot-side
    (-X) wall; part_tray_low has a 15 mm lip there so a level hand can grip short bolts at 60% height."""
    basis = "设计标称零件托盘（ABS 壳 + EVA 泡沫衬）。" if front == .040 else "设计标称零件托盘（ABS 壳 + EVA 泡沫衬），靠机器人一侧为 15 毫米矮边。"
    a = Asset(key, (.26, .36, .040), .9, (.7, .005, .0001), basis,
              library=BOLTS, origin="centre of the outer bottom", floor_height_m=.012)
    pocket_lining(a.folder)
    a.material("shell", (.31, .34, .37), rough=.47)
    a.material("foam", (1, 1, 1), rough=.91, texture="pockets.png")
    a.mesh["foam"].box((0, 0, .006), (.25, .35, .012))
    a.collision("floor", (0, 0, .006), (.26, .36, .012), 3)
    for sx in (-1, 1):
        h = front if sx < 0 else .040
        a.mesh["shell"].box((sx*.124, 0, (h-.003)/2), (.008, .36, h-.003))
        a.mesh["shell"].box((sx*.125, 0, h-.0015), (.01, .36, .003))
        a.collision(f"wall_x{int(sx>0)}", (sx*.125, 0, h/2), (.01, .36, h), .5)
    for sy in (-1, 1):
        a.mesh["shell"].box((0, sy*.174, .0185), (.24, .008, .037))
        a.mesh["shell"].box((0, sy*.175, .0385), (.24, .01, .003))
        a.collision(f"wall_y{int(sy>0)}", (0, sy*.175, .020), (.26, .01, .040), .5)
    a.save()


def bin_label(folder, text):
    im = Image.new("RGB", (384, 128), "#242d35")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, 375, 119), radius=7, fill="#c8cfd2", outline="#697680", width=2)
    d.rectangle((20, 20, 26, 106), fill="#4d5b65")
    d.text((38, 13), "ISO 4014 / SORT", font=font(20), fill="#364047", anchor="lt")
    d.text((36, 34), text, font=font(68, True), fill="#171d22", anchor="lt")
    for y in (36, 93):
        d.ellipse((340, y-5, 350, y+5), outline="#78838a", width=2)
    im.save(folder / "label.png")


def sort_bin(key, thread, height=.10):
    """Open sorting bin 0.14 x 0.16 m, `height` tall (0.10 m; the shallow M16 tray 0.045 m), with a size
    label on the robot-facing (-X) wall."""
    if height == .10:
        a = Asset(key, (.14, .16, .10), .35, (.6, .005, .0001), "设计标称零件分拣盒（聚丙烯）。", library=BOLTS,
                  origin="centre of the outer bottom", thread=thread, cavity_m=[.12, .14, .092])
    else:
        a = Asset(key, (.14, .16, height), .25, (.6, .005, .0001), "设计标称浅口零件分拣盒（聚丙烯）。", library=BOLTS,
                  origin="centre of the outer bottom", thread=thread, cavity_m=[.12, .14, round(height - .008, 4)])
    bin_label(a.folder, thread)
    a.material("pp", (.075, .30, .56), rough=.43)
    a.material("label", (1, 1, 1), rough=.5, texture="label.png")
    pp = a.mesh["pp"]
    pp.box((0, 0, .004), (.14, .16, .008))
    for sx in (-1, 1):
        pp.box((sx*.065, 0, (height+.008)/2), (.01, .16, height-.008))
    for sy in (-1, 1):
        # Keep the cavity and rim at the contact planes. Recess the exterior panel by 1 mm
        # so its ribs remain visible within the contact envelope.
        pp.box((0, sy*.0745, (height+.005)/2), (.12, .009, height-.011))
        pp.box((0, sy*.075, height-.0015), (.12, .01, .003))
        for x in (.004, .024, .044):
            pp.box((x, sy*.077, (.008 + height-.003)/2), (.004, .006, height-.011))
    a.collision("floor", (0, 0, .004), (.14, .16, .008), 2)
    for sx in (-1, 1):
        a.collision(f"wall_x{int(sx>0)}", (sx*.065, 0, height/2), (.01, .16, height), 1)
    for sy in (-1, 1):
        a.collision(f"wall_y{int(sy>0)}", (0, sy*.075, height/2), (.12, .01, height), 1)
    # The e-paper plate sits flat against the front wall, image up = +Z, image right = -Y.
    lo, hi = (.012, .044) if height == .10 else (.010, .036)
    w = 1.5 * (hi - lo)
    x = -.0702
    front = [(x, w, lo), (x, -w, lo), (x, -w, hi), (x, w, hi)]
    back = [(x+.0004, y, z) for x, y, z in front]
    plate = a.mesh["label"]
    frame_uv = ((.002, .002), (.012, .002), (.012, .012), (.002, .012))
    plate.quad(front)
    plate.quad(back[::-1], uv=frame_uv)
    for i in range(4):
        j = (i + 1) % 4
        plate.quad([front[j], front[i], back[i], back[j]], uv=frame_uv)
    a.save()


if __name__ == "__main__":
    for row in SIZES:
        (BOLTS / row[0]).mkdir(parents=True, exist_ok=True)
        bolt(row)
    for key in ("workbench", "part_tray", "bin_m16", "bin_m20", "bin_m24"):
        (BOLTS / key).mkdir(parents=True, exist_ok=True)
    bench()
    tray()
    tray("part_tray_low", front=.015)
    for thread in ("M16", "M20", "M24"):
        sort_bin(f"bin_{thread.lower()}", thread)
    # bolt_length_v0: two bins of the same colour (same thread), told apart by the length on the label.
    for key, label in (("bin_m20x60", "M20×60"), ("bin_m20x80", "M20×80")):
        sort_bin(key, label)
    # bolt_misplaced_v0: a shallow M16 tray-bin (45 mm walls) the hand can reach into from the front.
    sort_bin("bin_m16_shallow", "M16", height=.045)
    (BOLTS / "LICENSE").write_text("Procedural models and labels in this folder: CC0-1.0.\n", encoding="utf-8")
