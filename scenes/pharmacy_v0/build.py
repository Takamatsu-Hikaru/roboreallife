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
# Variants for the harder tasks (each writes scenes/pharmacy_v0/<variant>/; "base" is the L1 scene, which
# the L3 order task also uses):
#   upper   (L2): the five active boxes stand on the next level up (1.06 m) instead of 0.76 m.
#   blocked (L4): med_01 stands in a back position, med_02 right in front of it; med_03-05 take three of
#                 the other four front slots, the front slot next to the stack stays free (somewhere to
#                 set med_02 aside). A second back box (med_02_back, the same brand's 0.50 g pack) stands
#                 behind one of med_03-05, so the target is not simply "the one box in the back row"
#                 (Codex review C7-04).
VARIANTS = ("base", "upper", "blocked")
BACK_X = .775                   # back position: 7.5 cm behind the front slots (box depth 3.6 cm)
DECOY = "med_02_back"           # L4 only: the other back box (asset med_02)
STATES = [f"shelf_{i:02d}" for i in range(1, 21)]


def blocked_layout(states, top, half_z):
    """Per state: the slot of the med_02/med_01 stack and of the free slot; the rest in order."""
    layout = {}
    for i, state in enumerate(states):
        # The free slot is the neighbour of the stack on the basket side (slot 1 when the stack is in slot 0),
        # so the blocker is only carried 15 cm aside and back. With the free slot always at the basket end,
        # the blocker crossed the shelf twice and slipped in the fingers (pharmacy_blocked q1: 18 of 20).
        pair = i % 5
        free = pair - 1 if pair else 1
        others = [s for s in range(5) if s not in (pair, free)]
        # 5 slots x 3 yaws = 15 combinations for 20 states: the fourth round also sits 4 mm deeper.
        cycle = i // 5
        yaw = np.radians((-3, 0, 3)[cycle % 3]) / 2
        depth = .004 if cycle == 3 else 0.
        quat = [float(np.cos(yaw)), 0., 0., float(np.sin(yaw))]
        y = lambda s: SLOTS[s][1]
        layout[state] = {"med_01": [BACK_X + depth, y(pair), top + half_z, *quat],
                         "med_02": [SLOTS[pair][0] + depth, y(pair), top + half_z, *quat]}
        for name, s in zip(("med_03", "med_04", "med_05"), others):
            layout[state][name] = [SLOTS[s][0], y(s), top + half_z, 1., 0., 0., 0.]
        # The decoy stands behind a front box two or more slots away from the stack (one slot away, the
        # open fingers reaching for the target would pass 1.7 cm from it), cycling through the candidates.
        far = [s for s in others if abs(s - pair) >= 2]
        decoy = far[cycle % len(far)]
        turn = np.radians((3, -3, 0)[cycle % 3]) / 2
        layout[state][DECOY] = [BACK_X + depth, y(decoy), top + half_z,
                                float(np.cos(turn)), 0., 0., float(np.sin(turn))]
    return layout


def build(variant="base"):
    out = HERE if variant == "base" else HERE / variant
    out.mkdir(exist_ok=True)
    active_level = 2 if variant == "upper" else 1
    lib = AssetLibrary()
    scene = ET.Element("mujoco", model="pharmacy_v0" if variant == "base" else f"pharmacy_v0_{variant}")
    # Same contact model as the store scenes. With MuJoCo's defaults (pyramidal cone, impratio 1)
    # a medicine box crept down a 16.5-degree slope that statics says it should hold to 25.6 degrees
    # and tip (rrl.assets.physics; tests/test_asset_physics.py).
    ET.SubElement(scene, "option", cone="elliptic", impratio="10", noslip_iterations="5")
    assets = ET.SubElement(scene,"asset")
    world = ET.SubElement(scene,"worldbody")
    shopfit.finishes(assets, HERE)
    objects, stock_surfaces, instances = [], {}, {}

    def place(asset, name, pos, *, dynamic=False, yaw=0):
        body = lib.place(scene,asset,name,pos,dynamic=dynamic,yaw=yaw,file_base=out)
        if dynamic:
            instances[name] = asset
            half = (np.array(lib.meta(asset)["dimensions_m"])/2).round(5).tolist()
            objects.append(dict(name=name,half_extents=half))
        return body

    place("room","room",(-2.40,0,.002))
    shelf_meta = lib.meta("shelf")
    levels = shelf_meta["shelf_surface_heights_m"]
    bay_width = shelf_meta["dimensions_m"][1]
    slots = [[x, y, levels[active_level]] for x, y, _ in SLOTS]
    for bay,direction in (("centre",0),("north",1),("south",-1)):
        y_mid = CENTRE+direction*bay_width
        name = "shelf" if not direction else f"shelf_{bay}"
        place("shelf",name,(SHELF_X,y_mid,0))
        shopfit.graphic(world,assets,f"section_{bay}",(SHELF_X+.291,y_mid,1.53),
                        1.033,.109,f"header_{bay}.png")
        for level,top in enumerate(levels):
            board = f"{name}_board_{level}"
            if direction == 0 and level == active_level:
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
                if variant == "blocked":
                    # Built behind the last front slot; every initial state sets its own place.
                    half_z = lib.meta("med_02")["dimensions_m"][2]/2
                    place("med_02",DECOY,(BACK_X,SLOTS[-1][1],top+half_z),dynamic=True)
                    stock_surfaces[DECOY] = board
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
        layout={"objects":ACTIVE,"slots":slots,"yaw_deg":5},
        regions={
            "basket_floor":region(floor_low,[*high[:2],low[2]]),
            "basket_inner":region(inner_low,high),
        },
        surfaces={"basket_floor":"basket_bottom"},
        objects=objects,
        reachability={"arm":"right","pregrasp_offset_m":.08,"release_world_m":[BASKET[0],BASKET[1],.79]},
        stock_supports=stock_surfaces,
    )
    if variant != "base":
        # Which asset each movable instance is (task admission declares assets per instance).
        config["instances"] = instances
    if out != HERE:
        # shopfit textures are named relative to this folder; variants live one level down.
        for texture in scene.iter("texture"):
            name = texture.get("file", "")
            if name and "/" not in name:
                texture.set("file", f"../{name}")
    if variant == "blocked":
        config["layout"]["states"] = blocked_layout(STATES, levels[1], lib.meta("med_01")["dimensions_m"][2]/2)
        config["blocked"] = {"back_x_m": BACK_X, "front_x_m": SLOTS[0][0], "slot_ys_m": [s[1] for s in SLOTS]}
    ET.indent(scene, space="  ")
    ET.ElementTree(scene).write(out/"scene.xml",encoding="utf-8",xml_declaration=True)
    note = ("# Settled torso origin 0.786 m, right shoulder 0.958 m. The three leg angles keep the\n"
            "# trunk upright and allow the right TCP to approach all five 0.760 m shelf slots horizontally.\n"
            f"# Variant: {variant}. Generated by scenes/pharmacy_v0/build.py.\n")
    (out/"layout.yaml").write_text(note+yaml.safe_dump(config,sort_keys=False,default_flow_style=None),
                                   encoding="utf-8")


if __name__ == "__main__":
    for name in VARIANTS:
        build(name)
