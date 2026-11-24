"""Regenerate the frozen MJCF and task configuration with python -m scenes.pharmacy_v0.build."""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import yaml

from rrl.assets.library import AssetLibrary
from . import shopfit

HERE = Path(__file__).resolve().parent
SHELF_X = .642
CENTRE = -.22
BASKET = (.335,-.605,.618)
ACTIVE = [f"med_{i:02d}" for i in range(1,6)]
SLOTS = [[.70,round(CENTRE+(i-2)*.15,3),.76] for i in range(5)]


def build():
    lib = AssetLibrary()
    scene = ET.Element("mujoco", model="pharmacy_v0")
    # Same contact model as the store scenes. With MuJoCo's defaults (pyramidal cone, impratio 1)
    # a medicine box crept down a 16.5-degree slope that statics says it should hold to 25.6 degrees
    # and tip (rrl.assets.physics; tests/test_asset_physics.py).
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene,"asset")
    world = ET.SubElement(scene,"worldbody")
    shopfit.finishes(assets)
    objects, stock_surfaces = [], {}

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        body = lib.place(scene,asset,name,pos,dynamic=dynamic,yaw=yaw,file_base=HERE)
        if dynamic:
            half = (np.array(lib.meta(asset)["dimensions_m"])/2).round(5).tolist()
            objects.append(dict(name=name,half_extents=half))
        return body

    place("room","room",(-2.40,0,.002))
    shelf_meta = lib.meta("shelf")
    levels = shelf_meta["shelf_surface_heights_m"]
    bay_width = shelf_meta["dimensions_m"][1]
    for bay,direction in (("centre",0),("north",1),("south",-1)):
        y_mid = CENTRE+direction*bay_width
        name = "shelf" if not direction else f"shelf_{bay}"
        place("shelf",name,(SHELF_X,y_mid,0))
        shopfit.graphic(world,assets,f"section_{bay}",(SHELF_X+.291,y_mid,1.53),
                        1.033,.109,f"header_{bay}.png")
        for level,top in enumerate(levels):
            board = f"{name}_board_{level}"
            if direction == 0 and level == 1:
                for sku,slot in zip(ACTIVE,SLOTS):
                    half_z = lib.meta(sku)["dimensions_m"][2]/2
                    place(sku,sku,(*slot[:2],top+half_z),dynamic=True)
                    stock_surfaces[sku] = board
                for i in range(7):
                    sku = f"med_{6+i:02d}"
                    name_back = f"centre_back_{i}"
                    z = top+lib.meta(sku)["dimensions_m"][2]/2
                    place(sku,name_back,(SHELF_X+.245,round(CENTRE+(i-3)*.151,4),z),
                          dynamic=True,yaw=(i%3)-1)
                    stock_surfaces[name_back] = board
                continue
            for col in range(7):
                # Product facings are grouped by SKU with uneven replenishment depth.
                kind = 6+(col//2+2*level+2*(direction+1))%7
                sku = f"med_{kind:02d}"
                half_z = lib.meta(sku)["dimensions_m"][2]/2
                y = round(y_mid+(col-3)*.151,4)
                copies = 1+(col+level+direction)%3
                for depth in range(copies):
                    x = SHELF_X+.052+depth*.074+((col+level)%3)*.004
                    instance = f"{bay}_{level}_{col}_{depth}"
                    place(sku,instance,(round(x,4),y,top+half_z),dynamic=True,
                          yaw=((col*3+depth+level)%5)-2)
                    stock_surfaces[instance] = board

    basket_meta = lib.meta("basket")
    half_height = basket_meta["dimensions_m"][2]/2
    shopfit.cart(world,BASKET[:2],BASKET[2]-half_height)
    place("basket","basket",BASKET,dynamic=True)
    # A white crate of packed orders on the cart's lower tray, as in the deployment photo. The packs
    # are static: nothing in the task reaches under the cart top.
    tray_top = .199
    shopfit.crate(world,BASKET[:2],tray_top)
    for i,sku in enumerate(("med_07","med_09","med_06","med_11","med_08")):
        half_z = lib.meta(sku)["dimensions_m"][2]/2
        place(sku,f"crate_pack_{i}",(round(BASKET[0]-.13+i*.062,4),round(BASKET[1]+(-.01,.012,0,-.015,.008)[i],4),
                                     tray_top+.006+half_z),yaw=(-4,3,-1,6,-2)[i])
    shopfit.terminal(world,assets)
    shopfit.receiving_cartons(world,assets)
    shopfit.waste_bin(world,assets,(-.32,-1.08))
    shopfit.enclosure(world)
    shopfit.illumination(world)
    shopfit.overview(world)

    low = np.array(BASKET)+basket_meta["cavity_min_m"]
    high = np.array(BASKET)+basket_meta["cavity_max_m"]
    # Contact compliance depresses basket and carton by sub-mm at rest.
    floor_low = [*low[:2],BASKET[2]-half_height-.001]
    inner_low = [*low[:2],low[2]-.001]
    def region(lo,hi):
        return {"min":np.round(lo,5).tolist(),"max":np.round(hi,5).tolist()}

    config = dict(
        initial_joints={"leg_joint1":.30,"leg_joint2":.60,"leg_joint3":.30,"head_joint1":-.30},
        cameras={"head":{"mount":{"fovy":53}}},
        layout={"objects":ACTIVE,"slots":SLOTS,"yaw_deg":5},
        regions={
            "basket_floor":region(floor_low,[*high[:2],low[2]]),
            "basket_inner":region(inner_low,high),
        },
        surfaces={"basket_floor":"basket_bottom"},
        objects=objects,
        reachability={"arm":"right","pregrasp_offset_m":.08,"release_world_m":[BASKET[0],BASKET[1],.79]},
        stock_supports=stock_surfaces,
    )
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(HERE/"scene.xml",encoding="utf-8",xml_declaration=True)
    note = ("# Settled torso origin 0.786 m, right shoulder 0.958 m. The three leg angles keep the\n"
            "# trunk upright and allow the right TCP to approach all five 0.760 m shelf slots horizontally.\n")
    (HERE/"layout.yaml").write_text(note+yaml.safe_dump(config,sort_keys=False,default_flow_style=None),
                                    encoding="utf-8")


if __name__ == "__main__":
    build()
