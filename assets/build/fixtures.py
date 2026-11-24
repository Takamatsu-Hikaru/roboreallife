"""Manufactured fixtures: perforated uprights, shelf tickets, an open-work basket and room finishes."""

import hashlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
import yaml

from cartons import font
from common import ASSETS, Asset


def shelf():
    width, depth, height = 1.18,.34,1.53
    levels = [.46,.76,1.06,1.36]
    a = Asset("shelf",(depth,width,height),43.,(.7,.005,.0001),
              "设计标称单节货架。薄钢层板、背板、立柱和踢脚板折边焊接总成估重。",
              origin="centre of front bottom edge", shelf_surface_heights_m=levels)
    a.material("enamel",(.82,.84,.81),rough=.48,metal=.18)
    a.material("trim",(.48,.55,.55),rough=.38,metal=.46)
    a.material("divider",(.77,.79,.76),rough=.36,metal=.30)
    # Repeated paired holes in the pressed steel back panel, with a bright lower stamped lip.
    image=Image.new("RGB",(160,160),"#d4d8d2")
    d=ImageDraw.Draw(image)
    for x in (40,120):
        for y in (40,120):
            d.rounded_rectangle((x-4,y-9,x+5,y+11),radius=2,fill="#e9ece4")
            d.rounded_rectangle((x-4,y-10,x+4,y+8),radius=2,fill="#929c97")
            d.rectangle((x-3,y-8,x+2,y-4),fill="#76817f")
    image.save(a.folder/"perforations.png")
    a.material("perforated",(.94,.95,.93),rough=.6,metal=.12,texture="perforations.png",texrepeat="14 17")
    a.mesh["perforated"].box((.329,0,.778),(.016,1.138,1.482))
    a.collision("back",(.329,0,.778),(.016,1.138,1.482),6)
    for sign in (-1,1):
        y=sign*(width/2-.011)
        a.mesh["enamel"].box((depth-.018,y,height/2),(.036,.022,height))
        for z in np.arange(.16,1.48,.050):
            a.mesh["trim"].box((.303,y,z),(.002,.005,.012))
        a.mesh["enamel"].box((depth/2,y,.041),(depth,.021,.082))
        a.collision("upright_"+str(int(sign>0)),(.322,y,height/2),(.036,.022,height),3)
        a.collision("foot_"+str(int(sign>0)),(depth/2,y,.041),(depth,.021,.082),.6)
    a.mesh["enamel"].box((.018,0,.183),(.032,1.157,.318))
    a.mesh["trim"].box((.020,0,.018),(.034,1.157,.036))
    a.mesh["enamel"].box((.164,0,.335),(.318,1.159,.020))
    a.collision("plinth",(.162,0,.170),(.317,1.156,.332),3.)
    ticket = Image.new("RGB",(2048,80),"#d9ded7")
    d=ImageDraw.Draw(ticket)
    for i in range(10):
        x=15+i*204
        d.rectangle((x,9,x+151,68),fill="#fcfcf1",outline="#acb6ad",width=2)
        d.rectangle((x+2,11,x+11,65),fill=("#599274","#83a453","#dfa046")[i%3])
        d.text((x+18,14),"零售药品",font=font(13),fill="#35443f",anchor="lt")
        d.text((x+18,45),f"货位 {i+1:02d}",font=font(11),fill="#526159",anchor="lt")
        d.text((x+74,25),["16.80","24.50","12.00","28.60"][i%4],font=font(23,True),fill="#28372e",anchor="lt")
    ticket.save(a.folder/"price-strip.png",optimize=True)
    a.material("tickets",(1,1,1),rough=.54,texture="price-strip.png")
    for i,top in enumerate(levels):
        a.mesh["enamel"].box((.163,0,top-.011),(.324,1.158,.022))
        a.collision(f"board_{i}",(.163,0,top-.011),(.324,1.158,.022),3.45)
        a.mesh["trim"].box((.0035,0,top-.025),(.006,1.158,.047))
        a.mesh["tickets"].box((.002,0,top-.024),(.004,1.154,.035))
        a.mesh["enamel"].box((.002,0,top-.044),(.004,1.157,.004))
        for sign in (-1,1):
            y=sign*.556
            # A wire divider with two rails, outside the manipulable slots.
            a.mesh["divider"].tube((.054,y,top+.004),(.054,y,top+.075),.0025)
            a.mesh["divider"].tube((.054,y,top+.075),(.295,y,top+.075),.0025)
            a.mesh["divider"].tube((.295,y,top+.075),(.295,y,top+.004),.0025)
            a.mesh["divider"].tube((.054,y,top+.041),(.295,y,top+.041),.002)
            a.collision(f"divider_{i}_{int(sign>0)}",(.175,y,top+.038),(.246,.005,.076),.07)
    a.save()


def basket():
    dims=(.36,.25,.17)
    a=Asset("basket",dims,.465,(.67,.006,.0001),
            "设计标称便携小型周转篮；质量按开孔篮壁、实底、折叠双柄的聚丙烯用量工程估计。",
              friction_basis="聚丙烯篮壁与篮底采用统一的设计接触参数。滑动、扭转、滚动三项均为仿真假设，未经实测标定。",
              origin="geometric centre", cavity_min_m=[-.171,-.116,-.075],cavity_max_m=[.171,.116,.085])
    a.material("blue",(.045,.187,.72),rough=.39)
    a.material("lip",(.075,.235,.77),rough=.32)
    a.material("handle",(.068,.128,.30),rough=.43)
    a.material("rivet",(.49,.55,.59),rough=.32,metal=.73)
    a.mesh["blue"].box((0,0,-.080),(.351,.241,.010))
    a.collision("bottom",(0,0,-.080),(.36,.25,.010),.35)
    for dim in (0,1):
        other=1-dim
        span=dims[other]
        for sign in (-1,1):
            def wall(mesh,offset,along,z,thick,length,height):
                center=[0.,0.,z]
                center[dim]=sign*offset
                center[other]=along
                size=[0.,0.,height]
                size[dim],size[other]=thick,length
                a.mesh[mesh].box(center,size)
            # Open windows are actual gaps between moulded struts, including a grip rim.
            for z in (-.068,-.020,.025,.062):
                wall("blue",dims[dim]/2-.0045,0,z,.008,span-.009,.012 if z<-.06 else .005)
            wall("lip",dims[dim]/2-.005,0,.074,.010,span,.017)
            for t in np.linspace(-span/2+.01,span/2-.01,round(span/.017)):
                wall("blue",dims[dim]/2-.0045,t,-.002,.008,.006,.144)
            size=[0.,0.,.16]; center=[0.,0.,.005]
            size[dim]=.009; size[other]=span if dim==0 else span-.018
            center[dim]=sign*(dims[dim]/2-.0045)
            a.collision(f"wall_{dim}_{int(sign>0)}",center,size,.17)
    # Folded twin handles run lengthwise along the outer lip; no bar blocks the drop region.
    for s in (-1,1):
        pts=[(-.13,s*.115,.059),(-.116,s*.115,.082),(.116,s*.115,.082),(.13,s*.115,.059)]
        for p,q in zip(pts,pts[1:]):
            a.mesh["handle"].tube(p,q,.003)
        for x in (-.13,.13):
            a.mesh["rivet"].tube((x,s*.116,.060),(x,s*.124,.060),.005)
    a.save()


def room():
    dims=(7.,8.,3.)
    a=Asset("room",dims,14300.,(.86,.008,.0002),
            "设计标称一间店铺的楼板饰面与两面围护墙。板墙质量按 70 mm 等效厚度与混合建材密度工程估计；场景中固定。",
            origin="floor centre at walking surface", third_party="assets/third_party/terrazzo_tiles/source.yaml")
    src=ASSETS/"third_party"/"terrazzo_tiles"
    url="https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/terrazzo_tiles/terrazzo_tiles_"
    maps={}
    for key, role in [("diff","rgb"),("rough","roughness"),("nor_gl","normal")]:
        file=src/(key+".jpg")
        maps[file.name]=dict(url=url+key+"_1k.jpg",sha256=hashlib.sha256(file.read_bytes()).hexdigest())
        img=Image.open(file).convert("RGB").resize((512,512),Image.Resampling.LANCZOS)
        if key=="diff":
            # Light ivory aggregate with shallow warm-grey joints like the reference floor.
            img=ImageOps.colorize(ImageOps.grayscale(img),(161,152,129),(242,237,214))
        img.save(a.folder/f"floor-{key}.png",optimize=True)
    info=dict(title="Terrazzo Tiles",author="Amal Kumar",page="https://polyhaven.com/a/terrazzo_tiles",
              license="CC0-1.0",license_url="https://polyhaven.com/license",source_files=maps,
              modifications="1K JPEG to 512 px PNG; regrade diffuse to ivory, retain measured roughness and normal.")
    (src/"source.yaml").write_text(yaml.safe_dump(info,sort_keys=False),encoding="utf-8")
    a.material("terrazzo",(1,1,1),rough=.8,layers={"rgb":"floor-diff.png","roughness":"floor-rough.png","normal":"floor-nor_gl.png"},texrepeat="3.5 4")
    a.material("paint",(.84,.86,.83),rough=.91)
    a.material("baseboard",(.59,.63,.60),rough=.50)
    a.mesh["terrazzo"].box((0,0,-.035),(7.,8.,.07))
    a.collision("floor",(0,0,-.035),(7.,8.,.07),.62)
    for i in (0,1):
        center=[0.,0.,1.465]; center[i]=dims[i]/2-.04
        size=[7.,8.,2.93]; size[i]=.08
        a.mesh["paint"].box(center,size)
        a.collision(f"wall_{i}",center,size,.19)
        center[i]-=.044
        center[2]=.057
        size[2]=.114
        size[i]=.010
        a.mesh["baseboard"].box(center,size)
    a.save()
