"""Bolt-sorting library: hex bolts standing head-down in a foam tray, a workbench and labelled bins.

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
    ("bolt_m16", .016, .060, .024, .010, (.80, .82, .84), .30, .85, "镀锌"),
    ("bolt_m20", .020, .080, .030, .0125, (.13, .13, .14), .45, .60, "发黑"),
    ("bolt_m24", .024, .090, .036, .015, (.55, .57, .58), .65, .55, "热镀锌"),
    # Same thread and finish as M20x80, 20 mm shorter (bolt_length_v0: tell them apart by length).
    ("bolt_m20x60", .020, .060, .030, .0125, (.13, .13, .14), .45, .60, "发黑"),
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
    a.material("steel", rgb, rough=rough, metal=metal)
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


def bench():
    a = Asset("workbench", (.60, .90, BENCH_TOP), 48., (.6, .005, .0001),
              "设计标称钳工工作台（钢架、复合板台面）。", library=BOLTS, origin="floor centre", top_height_m=BENCH_TOP)
    a.material("frame", (.20, .36, .62), rough=.45, metal=.5)
    a.material("top", (.62, .58, .52), rough=.8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.mesh["frame"].box((sx*.27, sy*.42, (BENCH_TOP-.03)/2), (.05, .05, BENCH_TOP-.03))
            a.collision(f"leg_{int(sx>0)}{int(sy>0)}", (sx*.27, sy*.42, (BENCH_TOP-.03)/2), (.05, .05, BENCH_TOP-.03), .6)
    a.mesh["frame"].box((0, 0, .15), (.55, .85, .02))
    a.collision("shelf", (0, 0, .15), (.55, .85, .02), 2)
    a.mesh["top"].box((0, 0, BENCH_TOP-.015), (.60, .90, .03))
    a.collision("top", (0, 0, BENCH_TOP-.015), (.60, .90, .03), 6)
    a.save()


def tray(key="part_tray", front=.040):
    """Foam-lined part tray, 40 mm tall; bolts stand on the foam floor. `front`: height of the robot-side
    (-X) wall; part_tray_low has a 15 mm lip there so a level hand can grip short bolts at 60% height."""
    basis = "设计标称零件托盘（ABS 壳 + EVA 泡沫衬）。" if front == .040 else "设计标称零件托盘（ABS 壳 + EVA 泡沫衬），靠机器人一侧为 15 毫米矮边。"
    a = Asset(key, (.26, .36, .040), .9, (.7, .005, .0001), basis,
              library=BOLTS, origin="centre of the outer bottom", floor_height_m=.012)
    a.material("shell", (.85, .42, .10), rough=.6)
    a.material("foam", (.16, .17, .18), rough=.95)
    a.mesh["foam"].box((0, 0, .006), (.25, .35, .012))
    a.collision("floor", (0, 0, .006), (.26, .36, .012), 3)
    for sx in (-1, 1):
        h = front if sx < 0 else .040
        a.mesh["shell"].box((sx*.125, 0, h/2), (.01, .36, h))
        a.collision(f"wall_x{int(sx>0)}", (sx*.125, 0, h/2), (.01, .36, h), .5)
    for sy in (-1, 1):
        a.mesh["shell"].box((0, sy*.175, .020), (.26, .01, .040))
        a.collision(f"wall_y{int(sy>0)}", (0, sy*.175, .020), (.26, .01, .040), .5)
    a.save()


def bin_label(folder, text):
    im = Image.new("RGB", (256, 128), "#ffffff")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 255, 127), outline="#111111", width=6)
    # Three-character labels as before; longer ones (M20×60) at a size that fits the 256 px plate.
    d.text((128, 64), text, font=font(76 if len(text) <= 3 else 50, True), fill="#111111", anchor="mm")
    im.save(folder / "label.png")


def sort_bin(key, thread, rgb, height=.10):
    """Open sorting bin 0.14 x 0.16 m, `height` tall (0.10 m; the shallow M16 tray 0.045 m), with a size
    label on the robot-facing (-X) wall."""
    if height == .10:
        a = Asset(key, (.14, .16, .10), .35, (.6, .005, .0001), "设计标称零件分拣盒（聚丙烯）。", library=BOLTS,
                  origin="centre of the outer bottom", thread=thread, cavity_m=[.12, .14, .092])
        lo, hi = .02, .08            # label band on the wall
    else:
        a = Asset(key, (.14, .16, height), .25, (.6, .005, .0001), "设计标称浅口零件分拣盒（聚丙烯）。", library=BOLTS,
                  origin="centre of the outer bottom", thread=thread, cavity_m=[.12, .14, round(height - .008, 4)])
        lo, hi = .012, round(height - .006, 4)
    bin_label(a.folder, thread)
    a.material("pp", rgb, rough=.6)
    a.material("label", (1, 1, 1), rough=.5, texture="label.png")
    a.mesh["pp"].box((0, 0, .004), (.14, .16, .008))
    a.collision("floor", (0, 0, .004), (.14, .16, .008), 2)
    for sx in (-1, 1):
        a.mesh["pp"].box((sx*.065, 0, height/2), (.01, .16, height))
        a.collision(f"wall_x{int(sx>0)}", (sx*.065, 0, height/2), (.01, .16, height), 1)
    for sy in (-1, 1):
        a.mesh["pp"].box((0, sy*.075, height/2), (.12, .01, height))
        a.collision(f"wall_y{int(sy>0)}", (0, sy*.075, height/2), (.12, .01, height), 1)
    # Label: a thin closed slab just proud of the -X wall, image up = +Z, image right = -Y.
    lab = a.mesh["label"]
    x = -.0700 - .0002     # 0.2 mm proud of the wall, inside the 0.3 mm envelope tolerance
    w = .06 if height == .10 else round((hi - lo), 4)     # half width: keep the 2:1 plate aspect
    lab.quad([(x, w, lo), (x, -w, lo), (x, -w, hi), (x, w, hi)])
    lab.quad([(x+.0002, -w, lo), (x+.0002, w, lo), (x+.0002, w, hi), (x+.0002, -w, hi)], uv=((0, 0),)*4)
    for edge in ([(x, w, lo), (x+.0002, w, lo), (x+.0002, -w, lo), (x, -w, lo)],
                 [(x, -w, hi), (x+.0002, -w, hi), (x+.0002, w, hi), (x, w, hi)],
                 [(x, w, hi), (x+.0002, w, hi), (x+.0002, w, lo), (x, w, lo)],
                 [(x, -w, lo), (x+.0002, -w, lo), (x+.0002, -w, hi), (x, -w, hi)]):
        lab.quad(edge, uv=((0, 0),)*4)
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
    for thread, rgb in (("M16", (.20, .45, .80)), ("M20", (.15, .62, .30)), ("M24", (.85, .25, .20))):
        sort_bin(f"bin_{thread.lower()}", thread, rgb)
    # bolt_length_v0: two bins of the same colour (same thread), told apart by the length on the label.
    for key, label in (("bin_m20x60", "M20×60"), ("bin_m20x80", "M20×80")):
        sort_bin(key, label, (.15, .62, .30))
    # bolt_misplaced_v0: a shallow M16 tray-bin (45 mm walls) the hand can reach into from the front.
    sort_bin("bin_m16_shallow", "M16", (.20, .45, .80), height=.045)
    (BOLTS / "LICENSE").write_text("Procedural models and labels in this folder: CC0-1.0.\n", encoding="utf-8")
