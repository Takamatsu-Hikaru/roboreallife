"""Retail fixtures built in metres. Materials and designed print graphics are CC0."""

from xml.etree import ElementTree as ET

import numpy as np


def numbers(values):
    return " ".join(f"{value:.7g}" for value in values)


def box(parent, name, pos, half, material, *, collision=False, quat=None):
    geom = ET.SubElement(parent, "geom", name=name, type="box", pos=numbers(pos), size=numbers(half),
                         material=material, contype=str(int(collision)), conaffinity=str(int(collision)))
    if quat is not None:
        geom.set("quat", numbers(quat))
    return geom


def pitch_y(degrees):
    """Rotation about +Y that lifts local +X towards +Z by `degrees`."""
    half = np.radians(-degrees)/2
    return (np.cos(half), 0, np.sin(half), 0)


def tube(parent, name, start, end, radius, material):
    ET.SubElement(parent, "geom", name=name, type="cylinder", fromto=numbers((*start, *end)),
                  size=str(radius), material=material, contype="0", conaffinity="0")


def finishes(asset, scene_dir):
    from PIL import Image, ImageEnhance

    # The room asset still supplies its collision floor and UV mesh. Replace the floor
    # finish when assembling this shop, using the same material slots from the room asset.
    tiles = scene_dir.parents[1] / "assets/third_party/ambientcg_tiles107"
    color = Image.open(tiles / "color.jpg").convert("RGB")
    color = ImageEnhance.Color(color).enhance(.26)
    color = Image.blend(color, Image.new("RGB", color.size, (184, 178, 161)), .42)
    color.save(scene_dir / "pharmacy_floor_rgb.png", optimize=True)
    ET.SubElement(asset, "texture", name="room_terrazzo_rgb", type="2d", file="pharmacy_floor_rgb.png")
    # A uniform matte finish prevents specular pools on the large imported UV mesh.
    ET.SubElement(asset, "material", name="room_terrazzo", rgba="1 1 1 1", texture="room_terrazzo_rgb",
                  roughness=".82", metallic="0", texrepeat="1.5 1.7")

    for name, rgb, rough, metal in (
        ("powder", (.77,.80,.78), .58, .09), ("steel", (.54,.59,.61), .39, .64),
        ("caster", (.085,.10,.105), .8, 0), ("worktop", (.86,.88,.85), .56, .03),
        ("graphite", (.085,.097,.101), .38, .22), ("keycap", (.18,.19,.19), .62, 0),
        ("mint", (.14,.36,.31), .57, .05), ("diffuser", (.98,.98,.94), .74, .01),
        # Dispensing-station and back-of-shop finishes matched to the deployment photo.
        ("enclosure", (.87,.90,.91), .49, .12), ("safety_yellow", (.93,.70,.06), .42, 0),
        ("stop_red", (.78,.06,.05), .30, 0), ("button_white", (.93,.93,.91), .35, 0),
        ("status_green", (.20,.95,.55), .2, 0), ("bin_black", (.035,.037,.04), .72, 0),
        ("liner", (.032,.034,.037), .33, 0), ("crate_white", (.94,.95,.94), .52, 0),
        ("ceiling_tile", (.93,.94,.92), .9, 0),
        ("service_frame", (.56,.61,.60), .72, .10), ("service_leaf", (.72,.76,.72), .76, 0),
        ("service_glass", (.30,.42,.43), .56, .09),
    ):
        ET.SubElement(asset, "material", name=name, rgba=numbers((*rgb,1)),
                      roughness=str(rough), metallic=str(metal))
    # Fast-renderer (OpenGL) terms: the classic default specular .5 turns black plastic into mirrors,
    # and the luminaire lenses glow.
    for material in asset.iter("material"):
        extra = {"bin_black": dict(specular=".08", shininess=".15"), "liner": dict(specular=".18", shininess=".35"),
                 "diffuser": dict(emission=".9"), "ceiling_tile": dict(specular=".02")}.get(material.get("name"))
        material.attrib.update(extra or {})


def graphic(body, assets, name, pos, width, height, file):
    # A closed, thin slab gives the importer a valid convex hull. The printed face
    # has its own UV indices; viewed from the aisle texture-right is world -Y.
    w, h = width/2, height/2
    vertices = [(x,y,z) for x in (0,.002) for y,z in ((w,-h),(-w,-h),(-w,h),(w,h))]
    faces = "0 1 2 0 2 3 4 7 6 4 6 5 0 4 5 0 5 1 1 5 6 1 6 2 2 6 7 2 7 3 3 7 4 3 4 0"
    # The back face's UVs sit 0.001 off the front's so no side triangle has zero UV area; the path
    # tracer derives surface tangents from UVs and returned NaN (black speckles) on those sides.
    ET.SubElement(assets, "mesh", name=name, vertex=numbers(np.ravel(vertices)), face=faces,
                  texcoord="0 1 1 1 1 0 0 0 .001 .999 .999 .999 .999 .001 .001 .001")
    ET.SubElement(assets, "texture", name=name, type="2d", file=file)
    ET.SubElement(assets, "material", name=name, texture=name, roughness=".75", specular=".08")
    ET.SubElement(body, "geom", name=name, type="mesh", mesh=name, material=name, pos=numbers(pos),
                  conaffinity="0", contype="0")


def cart(world, centre, height):
    x,y = centre
    half_x,half_y = .214,.158
    box(world, "cart_top", (x,y,height-.009),(half_x,half_y,.009),"worktop",collision=True)
    box(world, "cart_apron", (x,y,height-.026),(.209,.152,.009),"steel")
    box(world, "cart_lower_tray", (x,y,.19),(.203,.149,.009),"powder")
    for i,dx in enumerate((-.186,.186)):
        for j,dy in enumerate((-.133,.133)):
            p,q=x+dx,y+dy
            stem=f"trolley_{i}_{j}"
            tube(world,stem+"_post",(p,q,.085),(p,q,height-.024),.009,"steel")
            tube(world,stem+"_fork",(p,q,.04),(p,q,.092),.014,"steel")
            tube(world,stem+"_tyre",(p,q-.012,.035),(p,q+.012,.035),.033,"caster")
            tube(world,stem+"_hub",(p,q-.014,.035),(p,q+.014,.035),.015,"steel")
    for dy in (-.115,.115):
        tube(world,"handle_arm_"+str(dy),(x-.205,y+dy,height-.030),(x-.247,y+dy,height+.049),.007,"steel")
    tube(world,"trolley_handle",(x-.247,y-.115,height+.049),(x-.247,y+.115,height+.049),.011,"graphite")


def terminal(world, assets):
    # A dispensing terminal on the neighbouring bay, outside the picking lane.
    body = ET.SubElement(world, "body", name="terminal", pos=".41 1.00 0")
    box(body,"terminal_foot",(.018,0,.055),(.149,.245,.055),"graphite")
    # Reference photo (Galbot pharmacy deployment photo, not redistributed): a tall enclosed dispensing station
    # with the monitor in an upper recess, a stepped output chute beside the keyboard, and red
    # mushroom emergency stops on yellow guards low on the front. Collision boxes (cabinet, bench,
    # panel) keep their footprint; everything else is visual.
    box(body,"cabinet",(.018,0,.419),(.175,.278,.32),"enclosure",collision=True)
    for i,y in enumerate((-.139,.139)):
        box(body,f"door_{i}",(-.161,y,.43),(.005,.134,.29),"worktop")
        tube(body,f"pull_{i}",(-.172,y-np.sign(y)*.115,.56),(-.172,y-np.sign(y)*.115,.66),.006,"steel")
    graphic(body,assets,"station_nameplate",(-.1665,.175,.64),.088,.058,"nameplate.png")
    graphic(body,assets,"station_notice",(-.1665,-.13,.63),.14,.10,"notice.png")
    # Emergency stops: yellow guard plate, red mushroom head; a white reset button between them.
    for i,(y,z) in enumerate(((.205,.505),(.205,.325))):
        box(body,f"estop_guard_{i}",(-.170,y,z),(.008,.036,.036),"safety_yellow")
        tube(body,f"estop_stem_{i}",(-.178,y,z),(-.190,y,z),.012,"graphite")
        tube(body,f"estop_head_{i}",(-.190,y,z),(-.206,y,z),.021,"stop_red")
    tube(body,"reset_button",(-.166,.205,.415),(-.176,.205,.415),.011,"button_white")
    box(body,"bench",(.010,0,.752),(.212,.303,.014),"worktop",collision=True)
    # Upper recess: back column, two cheeks and a hood.
    box(body,"tower_back",(.160,0,1.30),(.033,.278,.534),"enclosure")
    for i,y in enumerate((-.272,.272)):
        box(body,f"tower_cheek_{i}",(.035,y,1.30),(.158,.006,.534),"enclosure")
    box(body,"tower_hood",(.035,0,1.849),(.170,.286,.015),"worktop")
    box(body,"hood_lip",(-.131,0,1.822),(.004,.278,.012),"powder")
    box(body,"status_lamp",(-.124,.255,1.80),(.004,.010,.006),"status_green")
    for i, (y, height, depth, width) in enumerate(((-.106,.161,.126,.111),(.122,.103,.111,.095))):
        box(body,f"cabinet_carton_{i}",(.029,y,1.864+height/2),
            (depth,width,height/2),"corrugated" if i else "corrugated_dark")
        box(body,f"cabinet_carton_tape_{i}",(.029,y,1.865+height),
            (depth,.018,.001),"packing_tape")
    box(body,"bracket",(.118,0,1.40),(.010,.05,.06),"steel")
    monitor = ET.SubElement(body,"body",name="terminal_panel",pos=".080 0 1.40",
                            quat=".996195 0 .087156 0")
    box(monitor,"panel",(0,0,0),(.016,.250,.160),"graphite",collision=True)
    graphic(monitor,assets,"dispensary_screen",(-.0162,0,.004),.476,.290,"terminal.png")
    # Keyboard on the far half of the bench, stepped output chute on the half facing the robot.
    box(body,"keyboard",(-.091,.12,.774),(.060,.140,.008),"graphite")
    for row in range(4):
        for col in range(12):
            box(body,f"key_{row}_{col}",(-.136+row*.026,.008+col*.0205,.784),
                (.010,.0085,.003),"keycap")
    ramp = 33
    for i in range(6):
        box(body,f"chute_slat_{i}",(-.165+i*.046,-.155,.792+i*.030),(.021,.108,.005),"graphite")
        box(body,f"chute_riser_{i}",(-.145+i*.046,-.155,.778+i*.030),(.003,.108,.014),"powder")
    for i,y in enumerate((-.268,-.042)):
        box(body,f"chute_side_{i}",(-.050,y,.860),(.150,.005,.030),"enclosure",quat=pitch_y(ramp))


def receiving_cartons(world, assets):
    # Frames transform visual geoms into the world body without adding joints or bodies.
    area = ET.SubElement(world,"frame",pos="-.24 1.23 .002",quat=".99863 0 0 -.052336")
    ET.SubElement(assets,"texture",name="paper_fibres",type="2d",file="kraft.png")
    for name,rgba,rough in (
        ("corrugated",".98 .95 .90 1",".93"),("corrugated_dark",".79 .74 .66 1",".96"),
        ("fold_line",".34 .21 .10 1",".90"),("packing_tape",".59 .41 .21 1",".36"),
    ):
        mat = ET.SubElement(assets,"material",name=name,rgba=rgba,roughness=rough)
        if name.startswith("corrugated"):
            mat.set("texture","paper_fibres")
    box(area,"sealed_case",(0,0,.110),(.228,.246,.110),"corrugated_dark")
    box(area,"taped_seam",(0,0,.221),(.021,.245,.001),"packing_tape")
    for sign in (-1,1):
        box(area,f"tape_return_{sign}",(0,sign*.247,.183),(.021,.001,.037),"packing_tape")
    # A narrower opened carton rests on the taped case. All four flaps hinge at the
    # top score. The near flap falls outwards to expose the inner liner and bottom.
    opened = ET.SubElement(area,"frame",pos=".009 .003 .221",quat=".99939 0 0 .034900")
    # The floor fits inside the walls. Overlapping coplanar outer surfaces
    # cause depth fighting along the bottom edge in the third-person camera.
    box(opened,"open_case_floor",(0,0,.004),(.195,.220,.004),"corrugated_dark")
    for i,sign in enumerate((-1,1)):
        box(opened,f"short_wall_{i}",(sign*.197,0,.113),(.002,.220,.113),"corrugated")
        box(opened,f"long_wall_{i}",(0,sign*.222,.113),(.198,.002,.113),"corrugated")
        box(opened,f"corner_seam_{i}",(sign*.195,-.2243,.118),(.0018,.0006,.105),"fold_line")
        for axis,extent,length,bend in (("x",.197,.089,(-.59,.82)[i]),("y",.222,.106,(-.50,.70)[i])):
            # Set the flap's local +X or +Y direction to point out and slightly up/down.
            if axis=="x":
                anchor=(sign*extent,0,.226)
                rot=(np.cos(bend/2),0,-sign*np.sin(bend/2),0)
                centre=(sign*length/2,0,0)
                half=(length/2,.217,.0017)
            else:
                anchor=(0,sign*extent,.226)
                rot=(np.cos(bend/2),sign*np.sin(bend/2),0,0)
                centre=(0,sign*length/2,0)
                half=(.190,length/2,.0017)
            flap=ET.SubElement(opened,"frame",pos=numbers(anchor),quat=numbers(rot))
            box(flap,f"folded_{axis}_{i}",centre,half,"corrugated_dark" if axis=="x" else "corrugated")
    label_face=ET.SubElement(area,"frame",pos=".080 -.247 .105",quat=".707107 0 0 .707107")
    graphic(label_face,assets,"receiving_ticket",(0,0,0),.172,.094,"receiving-label.png")


def waste_bin(world, assets, centre):
    # Black square bin with a glossy liner folded over the rim, standing on a sealed carton
    # (reference photo, right of the robot).
    area = ET.SubElement(world,"frame",pos=numbers((*centre,.002)),quat=".99619 0 0 .08716")
    box(area,"bin_carton",(0,0,.115),(.205,.180,.115),"corrugated_dark",collision=True)
    box(area,"bin_carton_tape",(0,0,.2305),(.022,.180,.001),"packing_tape")
    base, height, hx, hy, wall = .23, .42, .155, .145, .006
    box(area,"bin_floor",(0,0,base+.005),(hx,hy,.005),"bin_black",collision=True)
    for i,sign in enumerate((-1,1)):
        box(area,f"bin_wall_x_{i}",(sign*(hx-wall),0,base+height/2),(wall,hy,height/2),"bin_black",collision=True)
        box(area,f"bin_wall_y_{i}",(0,sign*(hy-wall),base+height/2),(hx,wall,height/2),"bin_black",collision=True)
        # Liner turned down over the rim, hanging unevenly.
        drop = (.060,.085)[i]
        box(area,f"liner_x_{i}",(sign*(hx+.002),0,base+height-drop/2+.004),(.002,hy+.003,drop/2),"liner")
        box(area,f"liner_y_{i}",(0,sign*(hy+.002),base+height-(drop+.012)/2+.004),(hx+.003,.002,(drop+.012)/2),"liner")
    top = base+height
    # Bunched bag above the rim and folds in the turn-down.
    for i,(x,y,sx,sy,sz) in enumerate(((0,0,.150,.140,.022),(.05,-.03,.09,.07,.034),(-.06,.045,.08,.06,.028))):
        ET.SubElement(area,"geom",name=f"liner_bunch_{i}",type="ellipsoid",pos=numbers((x,y,top+.005)),
                      size=numbers((sx,sy,sz)),material="liner",contype="0",conaffinity="0")
    folds = (
        (hx+.004,-.094,hx+.007,-.080,.033), (hx+.004,-.026,hx+.005,-.047,.058),
        (hx+.004,.039,hx+.007,.021,.052), (hx+.004,.082,hx+.006,.094,.037),
        (-.090,hy+.004,-.072,hy+.007,.047), (.042,hy+.004,.025,hy+.006,.056),
        (.092,-(hy+.004),.082,-(hy+.006),.063),
    )
    for i,(x,y,tip_x,tip_y,drop) in enumerate(folds):
        ET.SubElement(area,"geom",name=f"liner_fold_{i}",type="capsule",
                      fromto=numbers((x,y,top-drop,tip_x,tip_y,top+.001)),size=".006",material="liner",
                      contype="0",conaffinity="0")


def crate(world, centre, floor):
    """White ventilated plastic crate on the cart's lower tray (reference photo, lower left)."""
    x0, y0 = centre
    hx, hy, height, bar = .185, .135, .130, .004
    box(world,"crate_floor",(x0,y0,floor+.003),(hx,hy,.003),"crate_white")
    for i,z in enumerate((.010,.048,.086,.124)):
        thick = .007 if i == 3 else .004
        for j,sign in enumerate((-1,1)):
            box(world,f"crate_rail_x_{i}_{j}",(x0+sign*hx,y0,floor+z),(bar,hy,thick),"crate_white")
            box(world,f"crate_rail_y_{i}_{j}",(x0,y0+sign*hy,floor+z),(hx,bar,thick),"crate_white")
    for j,sign in enumerate((-1,1)):
        for k,y in enumerate(np.linspace(-hy,hy,9)):
            box(world,f"crate_post_x_{j}_{k}",(x0+sign*hx,y0+y,floor+height/2),(bar,.003,height/2),"crate_white")
        for k,x in enumerate(np.linspace(-hx,hx,12)):
            box(world,f"crate_post_y_{j}_{k}",(x0+x,y0+sign*hy,floor+height/2),(.003,bar,height/2),"crate_white")


def enclosure(world):
    # The room asset has two walls. Close the other two sides and add a ceiling so review cameras
    # and the path tracer never see past the shop. Visual only; nothing reaches them.
    box(world,"wall_south",(-2.40,-3.96,1.48),(3.50,.04,1.48),"room_paint")
    box(world,"wall_west",(-3.20,0,1.48),(.04,4.0,1.48),"room_paint")
    box(world,"ceiling",(-2.40,0,2.985),(3.50,4.0,.025),"ceiling_tile")
    # Visual backdrop on the far staff-room wall, beyond the picking aisle.
    box(world,"service_door_frame",(-1.23,-3.916,1.11),(.56,.034,1.11),"service_frame")
    box(world,"service_door",(-1.23,-3.876,1.06),(.504,.012,1.06),"service_leaf")
    box(world,"service_window_frame",(-1.23,-3.860,1.55),(.272,.009,.330),"service_frame")
    box(world,"service_window",(-1.23,-3.848,1.55),(.249,.004,.306),"service_glass")
    tube(world,"service_door_pull",(-1.60,-3.839,1.01),(-1.47,-3.839,1.01),.012,"steel")
    box(world,"south_wall_skirt",(-3.56,-3.911,.075),(1.71,.011,.075),"room_baseboard")
    box(world,"west_wall_skirt",(-3.145,0,.075),(.011,3.91,.075),"room_baseboard")


def illumination(world):
    # Recessed panel luminaires (cool white, about 4500 K as in the photo): three over the aisle and
    # six over the rest of the shop. Their lenses glow, which the path tracer treats as area lights.
    # The aisle panels also get a shadow-casting spot each. No directional lights: the ceiling
    # would block them.
    rest = ((-1.0,-1.6),(-1.0,0.),(-1.0,1.6),(-2.4,-1.6),(-2.4,0.),(-2.4,1.6))
    for i,(x,y) in enumerate([(.24,-1.55),(.24,.06),(.24,1.67),*rest]):
        box(world,f"ceiling_panel_{i}",(x,y,2.945),(.15,.56,.015),"powder")
        box(world,f"ceiling_panel_{i}_lens",(x,y,2.928),(.13,.54,.003),"diffuser")
        if i < 3:
            ET.SubElement(world,"light",name=f"panel_light_{i}",pos=f".10 {y} 2.90",dir="0.25 0 -1",
                          type="spot",diffuse=".58 .61 .62",specular=".04 .04 .04",intensity="201000",
                          cutoff="78",softness=".66",bulbradius=".49",castshadow=str(i < 2).lower())
    # "gi_" lights exist for the rasteriser only (rrl.sim.quality skips them): Filament neither lets
    # glowing lenses light the room nor bounces light off the pale walls, floor and shelves.
    for i,(x,y) in enumerate(rest):
        ET.SubElement(world,"light",name=f"gi_fill_{i}",pos=f"{x} {y} 2.85",dir="0 0 -1",type="spot",
                      diffuse=".42 .43 .43",specular="0 0 0",intensity="112000",cutoff="83",softness=".63",
                      castshadow="false")
    for i,y in enumerate((-1.35,1.35)):
        ET.SubElement(world,"light",name=f"gi_bounce_{i}",pos=f"-1.43 {y} 1.84",type="point",
                      diffuse=".57 .60 .62",intensity="87000",castshadow="false")
    for i,y in enumerate((-.72,.73)):
        ET.SubElement(world,"light",name=f"gi_aisle_{i}",pos=f"-.80 {y} 1.62",dir=".97 0 -.23",
                      type="spot",diffuse=".47 .48 .47",specular="0 0 0",intensity="72000",cutoff="73",
                      softness=".69",castshadow="false")


def camera(world, name, eye, look, fovy):
    eye, look = np.asarray(eye, float), np.asarray(look, float)
    forward = look-eye
    right = np.cross(forward,[0,0,1])
    right /= np.linalg.norm(right)
    up = np.cross(right,forward)
    up /= np.linalg.norm(up)
    ET.SubElement(world,"camera",name=name,pos=numbers(eye),xyaxes=numbers((*right,*up)),fovy=str(fovy))


def overview(world):
    camera(world,"overview",(-.58,-1.46,1.86),(.36,-.16,.87),48)
    # Observer cameras for review only (never given to the subject). tools/panorama renders every
    # camera whose name starts with "review_". review_photo approximates the deployment photo.
    camera(world,"review_photo",(-.80,.72,1.62),(.45,-.05,.95),68)
    camera(world,"review_south",(-.15,-1.95,1.55),(.45,.25,.95),66)
    camera(world,"review_north",(-.20,2.05,1.60),(.45,-.35,.95),66)
    camera(world,"review_shelf",(-1.30,-.22,1.45),(.65,-.22,.95),58)
    camera(world,"review_top",(.05,-.20,2.70),(.12,-.22,.30),84)
