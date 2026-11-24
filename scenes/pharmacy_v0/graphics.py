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
    # Order-picking grid like the one on the deployment photo: a dense table whose pending rows are
    # highlighted green, a title bar and a status strip with action buttons.
    rng = np.random.default_rng(7)
    width, height = 960, 580
    image = Image.new("RGB", (width, height), "#f4f6f3")
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, width, 34), fill="#2f5d8a")
    label(d, (12, 6), "门店订单拣药   ·   B 区货架", 18, "white", True)
    label(d, (760, 9), "工位 01   14:26", 14, "#d6e4f2")
    columns = (0, 62, 190, 420, 540, 640, 760, 960)
    titles = ("序号", "订单号", "品名规格", "货位", "数量", "状态", "复核")
    d.rectangle((0, 38, width, 62), fill="#dfe5e3")
    for x, title in zip(columns, titles):
        label(d, (x+6, 42), title, 14, "#3a4746", True)
    names = ("星苓胶囊 0.25g", "晴露颗粒 10g", "橙穗胶囊 0.3g", "白棠片 0.5g", "青柚含片", "夏萤冲剂 6g",
             "温宁口服液 10mL", "鹿禾片 0.3g")
    for row in range(18):
        y = 64 + row*24
        pending = row < 11 and row % 4 != 3
        fill = ("#9fdc8f" if row % 2 else "#b4e6a5") if pending else ("#ffffff" if row % 2 else "#f3f5f2")
        d.rectangle((0, y, width, y+23), fill=fill)
        cells = (str(row+1), f"R{2611240+int(rng.integers(100, 999))}", names[int(rng.integers(len(names)))],
                 f"B-0{int(rng.integers(1, 4))}-{int(rng.integers(1, 6))}{int(rng.integers(1, 8))}",
                 str(int(rng.integers(1, 4))), "待拣" if pending else "已拣", "" if pending else "已复核")
        for x, text in zip(columns, cells):
            label(d, (x+6, y+4), text, 13, "#24412a" if pending else "#4b5653")
        for x in columns[1:-1]:
            d.line((x, y, x, y+23), fill="#c8d0cc")
    d.rectangle((0, 500, width, height), fill="#e6eae8")
    for i, (text, colour) in enumerate((("确认出库", "#2f8a4c"), ("打印小票", "#3f6f9e"), ("异常上报", "#b0473b"))):
        d.rounded_rectangle((14+i*150, 514, 150+i*150, 556), 6, fill=colour)
        label(d, (36+i*150, 524), text, 17, "white", True)
    label(d, (620, 526), "待拣 9   已拣 9   共 18", 16, "#3a4746")
    image.save(HERE/"terminal.png", optimize=True)


def nameplate():
    image = Image.new("RGB", (352, 232), "#e9ebe8")
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, 351, 231), outline="#8c9290", width=4)
    label(d, (16, 12), "智能配药工作站", 26, "#232a28", True)
    for i, (key, value) in enumerate((("型号", "RX-DS200"), ("电源", "AC 220V 50Hz"), ("功率", "350 W"),
                                      ("编号", "2611-0237"))):
        label(d, (18, 60+i*36), key, 18, "#4b5250")
        label(d, (98, 60+i*36), value, 18, "#232a28")
    d.rectangle((262, 170, 336, 218), outline="#232a28", width=3)
    label(d, (275, 180), "CCC", 20, "#232a28", True)
    image.save(HERE/"nameplate.png", optimize=True)


def notice():
    image = Image.new("RGB", (420, 300), "#fbfbf8")
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, 419, 52), fill="#c6372d")
    label(d, (18, 9), "设备使用须知", 28, "white", True)
    for i, line in enumerate(("1. 拣药前核对订单号与品名规格", "2. 出药口有药品时请勿伸手", "3. 异常时按下红色急停按钮",
                              "4. 每日营业结束后清洁台面")):
        label(d, (18, 72+i*52), line, 20, "#2b2f2e")
    image.save(HERE/"notice.png", optimize=True)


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
    nameplate()
    notice()
    headers()
    receiving_print()
