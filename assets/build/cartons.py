"""Print original Chinese retail packaging onto six separately UV-mapped faces."""

import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import Asset

# Brand, display name, romanization, pack, ink, secondary ink, graphic family
STOCK = [
    ("暄栖笺", "星苓胶囊", "XINGLING JIAONANG", "0.25g×24粒", "#165f53", "#e79041", "botany"),
    ("暄栖笺", "星苓胶囊", "XINGLING JIAONANG", "0.50g×24粒", "#165f53", "#d57a3f", "botany"),
    ("沚穗屿", "青柚含片", "QINGYOU HANPIAN", "0.8g×16片", "#2e6a92", "#9bc957", "rings"),
    ("灯砚汀", "晴露颗粒", "QINGLU KELI", "5g×10袋", "#9c403b", "#eebd64", "sweep"),
    ("绛杉序", "白棠片", "BAITANG PIAN", "0.3g×36片", "#765481", "#ce9eb8", "rings"),
    ("沚穗屿", "橙穗胶囊", "CHENGSUI JIAONANG", "0.3g×20粒", "#2d657a", "#e79838", "botany"),
    ("灯砚汀", "晴露颗粒", "QINGLU KELI", "3g×12袋", "#9c403b", "#dba360", "sweep"),
    ("栈羽岑", "温萼口服液", "WEN'E KOUFUYE", "10mL×6支", "#284e78", "#78acbf", "sweep"),
    ("栈羽岑", "晚溪含片", "WANXI HANPIAN", "1g×12片", "#263e68", "#cd9f6d", "rings"),
    ("绛杉序", "白棠片", "BAITANG PIAN", "0.5g×24片", "#765481", "#ba7e9c", "rings"),
    ("暄栖笺", "夏蘩冲剂", "XIAFAN CHONGJI", "6g×8袋", "#387449", "#bbc26c", "botany"),
    ("沚穗屿", "青柚含片", "QINGYOU HANPIAN", "0.4g×24片", "#2e6a92", "#92bb68", "rings"),
]


@lru_cache(maxsize=None)
def font(size, bold=False):
    default = Path("C:/Windows/Fonts") / ("msyhbd.ttc" if bold else "msyh.ttc")
    path = os.environ.get("RRL_FONT_BOLD" if bold else "RRL_FONT", default)
    return ImageFont.truetype(str(path), size)


def txt(draw, xy, value, size, color, bold=False):
    draw.text(xy, value, font=font(size, bold), fill=color, anchor="lt")


def barcode(draw, x, y, index):
    # Code 39, *RRLnn*. Wide bars/spaces = 3 narrow modules; quiet zones supplied by panel.
    patterns = {"*":"nwnnwnwnn", "R":"wnnnnwwnn", "L":"nnwnnnnww", "0":"nnnwwnwnn",
                "1":"wnnwnnnnw","2":"nnwwnnnnw","3":"wnwwnnnnn","4":"nnnwwnnnw",
                "5":"wnnwwnnnn","6":"nnwwwnnnn","7":"nnnwnnwnw","8":"wnnwnnwnn","9":"nnwwnnwnn"}
    for char in f"*RRL{index:02d}*":
        for i, width in enumerate(patterns[char]):
            width = 3 if width == "w" else 1
            if i % 2 == 0:
                draw.rectangle((x, y, x+width-1, y+33), fill="#282b2b")
            x += width
        x += 1


def print_faces(index, stock):
    brand, name, latin, dosage, ink, accent, family = stock
    paper = "#f8f5e8" if family == "botany" else "#f8f7ef"
    text = "#182c32"
    front = Image.new("RGB", (630, 402), paper)
    d = ImageDraw.Draw(front)
    # Print registration stripes and an original publisher's maker mark.
    d.rectangle((0, 0, 629, 8), fill=ink)
    d.polygon(((24,41),(39,24),(54,41),(39,57)), fill=ink)
    d.line((32,42,38,47,47,34), fill=paper, width=3)
    txt(d,(65,29),brand,29,ink,True)
    d.rounded_rectangle((528,22,605,57), radius=17, fill="#a53235")
    txt(d,(537,27),"OTC",24,"#fff7ed",True)
    if family == "botany":
        # Fine line illustration of a seed head (the brand motif) around an outer margin.
        for branch in range(3):
            x0, y0 = 523 + 25*branch, 279
            x1, y1 = 555 + 29*branch, 122-8*branch
            d.line((x0,y0,x1,y1),fill="#b6c7a8",width=3)
            for k in range(6):
                t = (k+1)/7
                x, y = x0+(x1-x0)*t, y0+(y1-y0)*t
                off = 1 if k%2 else -1
                d.polygon(((x,y),(x+off*18,y-5),(x+off*26,y-26),(x+off*9,y-18)),fill="#c7d3b5")
    elif family == "rings":
        for ring in range(4):
            offset = 14*ring
            d.ellipse((526+offset,132+offset,759-offset,365-offset),outline=accent,width=4)
    else:
        for band in range(5):
            x = 538+band*16
            d.polygon(((x,93),(x+8,93),(x-47,274),(x-55,274)),fill=accent)
    txt(d,(23,107),name,92 if len(name)==4 else 77,ink,True)
    txt(d,(29,218),latin,25,ink,True)
    d.line((30,262,488,262),fill="#c3c4b5",width=2)
    txt(d,(30,276),"口 服  ·  独 立 包 装",20,text)
    strength, count = dosage.split("×")
    if family == "botany":
        d.rectangle((0,292,629,401),fill=ink)
        d.rectangle((0,286,629,292),fill=accent)
        txt(d,(23,301),strength,79,"#fffdf0",True)
        txt(d,(320,337),"× "+count,37,"#fffdf0",True)
        d.rectangle((483,319,485,376),fill=accent)
        txt(d,(499,338),"盒装",24,"#fffdf0")
        # Keep the transition to the dose band free of clipped text.
        d.rectangle((21,269,477,285),fill=paper)
    elif family == "rings":
        # Full bleed ink with a large two-colour circular foil seal, then an ivory foot.
        d.rectangle((0,0,629,401),fill=ink)
        d.ellipse((448,60,812,426),fill=accent)
        d.ellipse((496,108,765,376),outline=paper,width=4)
        d.ellipse((525,138,734,346),outline=paper,width=2)
        d.rectangle((0,331,629,401),fill=paper)
        d.line((22,68,206,68),fill=accent,width=5)
        txt(d,(24,26),brand+" 制药",25,paper,True)
        txt(d,(21,108),name,89 if len(name)<=4 else 78,paper,True)
        txt(d,(25,218),latin,23,paper,True)
        txt(d,(24,280),"独立铝塑包装",21,paper)
        txt(d,(24,344),dosage,44,ink,True)
    else:
        # Offset diagonal color field and side panel for the granule/liquid carton family.
        d.rectangle((0,0,629,401),fill=paper)
        d.rectangle((0,0,629,62),fill=ink)
        txt(d,(24,18),brand+"  /  "+latin,22,paper,True)
        d.polygon(((629,65),(629,401),(275,401)),fill=ink)
        d.polygon(((629,92),(629,116),(329,401),(303,401)),fill=accent)
        d.polygon(((629,124),(629,132),(345,401),(333,401)),fill=paper)
        txt(d,(20,102),name,92 if len(name)<=4 else 73,ink,True)
        txt(d,(27,209),"口服制剂   /   零售装",22,text)
        txt(d,(25,300),strength,61,ink,True)
        txt(d,(32,366),count+" 装",20,text,True)
        d.ellipse((507,287,590,370),outline=accent,width=3)
        d.ellipse((513,293,584,364),outline=accent,width=1)
        txt(d,(523,314),"口服",23,paper)
    d.rounded_rectangle((528,20,605,55),radius=17,fill="#aa3338")
    txt(d,(537,25),"OTC",24,"#fff7ed",True)
    back = Image.new("RGB", front.size, paper)
    d = ImageDraw.Draw(back)
    d.rectangle((0,0,630,13),fill=ink)
    txt(d,(23,32),name+"  |  包装信息",41,ink,True)
    for n,line in enumerate(("【规格】 "+dosage, "【包装】 纸盒外包装，内附独立包装。", "【贮藏】 密封，置于干燥处。", "【品类】 零售陈列模拟样品", f"【批号】 RRL 2609 {index:02d}")):
        txt(d,(22,99+46*n),line,22,text)
    d.line((23,328,605,328),fill=ink,width=2)
    txt(d,(23,344),brand+"  /  包装设计样品",22,ink,True)
    barcode(d,474,349,index)
    sides = []
    for side in range(2):
        # Compose along the long dimension, then rotate for upright end panels.
        panel = Image.new("RGB",(402,172),paper)
        d = ImageDraw.Draw(panel)
        d.rectangle((0,0,402,12),fill=accent)
        txt(d,(14,22),brand+" "+name,31,ink,True)
        txt(d,(16,76),dosage if side==0 else f"批号 RRL 2609 {index:02d}",25,text)
        if side == 1:
            barcode(d,255,95,index)
        else:
            txt(d,(17,127),latin,14,ink)
        sides.append(panel.transpose(Image.Transpose.ROTATE_90))
    lids = []
    for i in range(2):
        lid = Image.new("RGB",(630,160),paper if i==0 else ink)
        d=ImageDraw.Draw(lid)
        d.line((7,9,622,9,622,147,7,147,7,9), fill="#d0cbb7",width=3)
        txt(d,(24,31),name if i==0 else brand,50,ink if i==0 else paper,True)
        txt(d,(27,103),dosage+"   /   "+latin,21,ink if i==0 else paper)
        if i==0:
            d.polygon(((566,33),(595,33),(595,62)),fill=accent)
        lids.append(lid)
    return [front, back, *sides, *lids]


def carton(index, row):
    dims = (.036,.116,.075) if index <= 6 else [(.043,.132,.086),(.055,.13,.10),(.031,.102,.071),
              (.034,.109,.073),(.051,.12,.091),(.032,.108,.072)][index-7]
    mass = [.052,.059,.045,.080,.042,.050,.075,.119,.042,.047,.082,.046][index-1]
    asset = Asset(f"med_{index:02d}",dims,mass,(.72,.004,.0001),
                  "设计标称整盒尺寸；纸板盒、内托及独立药板/袋/小瓶合计的装箱工程估重，非商品实测。",
                  friction_basis="纸板外盒采用统一的设计接触参数。滑动、扭转、滚动三项均为仿真假设，未经实测标定。",
                  brand=row[0], product=row[1], pack=row[3], front_normal=[-1,0,0], origin="geometric centre")
    faces = print_faces(index, row)
    atlas = Image.new("RGB",(1024,1280),"#f2ebd6")
    origins = [(8,8),(8,420),(654,8),(838,8),(8,836),(8,1008)]
    uv = []
    for (x,y), face in zip(origins,faces):
        # Padded gutters keep bilinear/mipmap samples from bleeding across distant faces.
        atlas.paste(face.resize((face.width+8,face.height+8)),(x-4,y-4))
        atlas.paste(face,(x,y))
        l,r = (x+.5)/atlas.width,(x+face.width-.5)/atlas.width
        b,t = 1-(y+face.height-.5)/atlas.height,1-(y+.5)/atlas.height
        uv.append(((l,b),(r,b),(r,t),(l,t)))
    atlas.save(asset.folder/"print.png",optimize=True)
    asset.material("print",(1,1,1),rough=.72,texture="print.png")
    mesh = asset.mesh["print"]
    mesh.box((0,0,0),dims,uv)
    # Narrow fold radii and exposed card edges join the six printed faces.
    uncut = np.array(mesh.vertices).copy()
    bevel = .00045
    joins = {}
    for face in range(6):
        sl = slice(face*4,face*4+4)
        corners=uncut[sl]
        flat = np.ptp(corners,axis=0)==0
        clipped = corners - np.sign(corners)*np.where(flat,0.,bevel)
        mesh.vertices[sl]=list(clipped)
        for j in range(4):
            original=(tuple(corners[j]),tuple(corners[(j+1)%4]))
            joins[original]=(clipped[j],clipped[(j+1)%4])
    edge_uv = [(0.95,.05)]*4
    while joins:
        edge,(a,b)=joins.popitem()
        c,d=joins.pop(edge[::-1])
        mesh.quad((b,a,d,c),edge_uv)
    # Cap the eight triangular corners.
    for corner in set(map(tuple,uncut)):
        points=np.asarray([p for p,q in zip(mesh.vertices[:24],uncut) if tuple(q)==corner])
        if np.dot(np.cross(points[1]-points[0],points[2]-points[0]),corner)<0:
            points=points[::-1]
        n=len(mesh.vertices)+1
        mesh.vertices.extend(points)
        mesh.uvs.extend(edge_uv[:3])
        mesh.faces.append((n,n+1,n+2))
    asset.collision("box",(0,0,0),dims,1)
    asset.save()
