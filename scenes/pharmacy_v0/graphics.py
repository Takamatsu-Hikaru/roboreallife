"""Original CC0 countertop display and shelf headers. Run on the authoring machine."""

import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent


def label(draw, pos, text, size, ink, bold=False):
    path = os.environ.get("RRL_FONT_BOLD" if bold else "RRL_FONT")
    path = path or ("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc")
    draw.text(pos, text, fill=ink, font=ImageFont.truetype(path, size), anchor="lt")


def screen():
    image = Image.new("RGB", (640, 390), "#edf2ed")
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, 640, 53), fill="#266e68")
    label(d, (18, 13), "门店配药工作台", 26, "white", True)
    label(d, (487, 21), "DISPENSARY   01", 14, "#c6e5dd")
    label(d, (20, 75), "货位库存", 19, "#264b48", True)
    for col, title in zip((24, 124, 348, 479), ("货位", "品类", "在库数量", "状态")):
        label(d, (col, 116), title, 16, "#395f5b")
    for row, kind in enumerate(("胶囊剂", "片剂", "冲剂", "含片", "口服制剂", "颗粒剂")):
        y = 145 + row*34
        d.rectangle((14, y, 624, y+31), fill="#deeddf" if row % 2 else "#f8faf4")
        for col, text in zip((24, 124, 367, 479), (f"B{2+row:02d}", kind, str(24-row*2), "已登记")):
            label(d, (col, y+8), text, 14, "#2d5651")
    image.save(HERE/"terminal.png", optimize=True)


def headers():
    for key, code, title, english in (
        ("centre", "B-02", "口服制剂", "ORAL PREPARATIONS"),
        ("north", "B-03", "日常用药", "GENERAL MEDICINES"),
        ("south", "B-01", "常备药品", "HOUSEHOLD MEDICINES"),
    ):
        image = Image.new("RGB", (1000, 108), "#f5f6ef")
        d = ImageDraw.Draw(image)
        d.rectangle((0, 0, 136, 108), fill="#32645c")
        d.rectangle((136, 100, 1000, 108), fill="#79a193")
        label(d, (24, 34), code, 36, "white", True)
        label(d, (170, 19), title, 48, "#30514b", True)
        label(d, (546, 51), english, 20, "#52726b")
        image.save(HERE/f"header_{key}.png", optimize=True)


def receiving_print():
    # Scanned-paper appearance from seeded fibre noise and faint flute impressions.
    rng = np.random.default_rng(19)
    x = np.arange(256)[None,:]
    grain = rng.normal(0,3.0,(256,256))+1.7*np.cos(x*2*np.pi/8)
    rgb = np.clip(np.array([187,149,105])+grain[:,:,None],0,255).astype("uint8")
    Image.fromarray(rgb).save(HERE/"kraft.png",optimize=True)
    label_image = Image.new("RGB",(450,246),"#eceae0")
    d = ImageDraw.Draw(label_image)
    d.rectangle((0,0,449,49),fill="#323934")
    label(d,(12,10),"门店配送   /   周转单",25,"white",True)
    label(d,(14,65),"B-02  库区",31,"#262b28",True)
    label(d,(219,75),"01 / 03",21,"#323833")
    d.line((14,109,435,109),fill="#656963",width=3)
    label(d,(14,121),"批号    R240815-17",20,"#414640")
    xx = 15
    for bar in rng.integers(1,5,112):
        d.rectangle((xx,159,xx+int(bar)-1,210),fill="#242824")
        xx += int(bar)+int(rng.integers(1,4))
        if xx>=427:
            break
    label(d,(15,218),"RRL    0837   006212",15,"#464a43")
    label_image.save(HERE/"receiving-label.png",optimize=True)


if __name__ == "__main__":
    screen()
    headers()
    receiving_print()
