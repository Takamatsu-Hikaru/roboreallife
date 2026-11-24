"""Retail fixtures built in metres. Materials and designed print graphics are CC0."""

from xml.etree import ElementTree as ET

import numpy as np


def numbers(values):
    return " ".join(f"{value:.7g}" for value in values)


def box(parent, name, pos, half, material, *, collision=False):
    return ET.SubElement(parent, "geom", name=name, type="box", pos=numbers(pos), size=numbers(half),
                         material=material, contype=str(int(collision)), conaffinity=str(int(collision)))


def tube(parent, name, start, end, radius, material):
    ET.SubElement(parent, "geom", name=name, type="cylinder", fromto=numbers((*start, *end)),
                  size=str(radius), material=material, contype="0", conaffinity="0")


def finishes(asset):
    for name, rgb, rough, metal in (
        ("powder", (.77,.80,.78), .54, .16), ("steel", (.56,.63,.62), .32, .71),
        ("caster", (.085,.10,.105), .8, 0), ("worktop", (.85,.87,.83), .49, .08),
        ("graphite", (.085,.097,.101), .38, .22), ("keycap", (.18,.19,.19), .62, 0),
        ("mint", (.14,.36,.31), .57, .05), ("diffuser", (.98,.98,.94), .74, .01),
    ):
        ET.SubElement(asset, "material", name=name, rgba=numbers((*rgb,1)),
                      roughness=str(rough), metallic=str(metal))


def graphic(body, assets, name, pos, width, height, file):
    # A closed, thin slab gives the importer a valid convex hull. The printed face
    # has its own UV indices; viewed from the aisle texture-right is world -Y.
    w, h = width/2, height/2
    vertices = [(x,y,z) for x in (0,.002) for y,z in ((w,-h),(-w,-h),(-w,h),(w,h))]
    faces = "0 1 2 0 2 3 4 7 6 4 6 5 0 4 5 0 5 1 1 5 6 1 6 2 2 6 7 2 7 3 3 7 4 3 4 0"
    ET.SubElement(assets, "mesh", name=name, vertex=numbers(np.ravel(vertices)), face=faces,
                  texcoord="0 1 1 1 1 0 0 0 0 1 1 1 1 0 0 0")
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
    box(body,"cabinet",(.018,0,.419),(.175,.278,.32),"powder",collision=True)
    for i,z in enumerate((.20,.40,.60)):
        box(body,f"drawer_{i}",(-.161,0,z),(.005,.267,.095),"worktop")
        tube(body,f"pull_{i}",(-.177,-.066,z+.055),(-.177,.066,z+.055),.006,"steel")
    box(body,"bench",(.010,0,.752),(.212,.303,.014),"worktop",collision=True)
    box(body,"display_base",(.073,-.032,.776),(.055,.095,.007),"graphite")
    box(body,"display_stem",(.117,-.032,.88),(.013,.018,.100),"steel")
    monitor = ET.SubElement(body,"body",name="terminal_panel",pos=".115 -.032 1.085",
                            quat=".997564 0 .069756 0")
    box(monitor,"panel",(0,0,0),(.012,.207,.135),"graphite",collision=True)
    graphic(monitor,assets,"dispensary_screen",(-.0122,0,.003),.39,.242,"terminal.png")
    box(body,"keyboard",(-.091,-.02,.778),(.048,.159,.006),"graphite")
    for row in range(4):
        for col in range(13):
            box(body,f"key_{row}_{col}",(-.126+row*.021,-.16+col*.023,.786),
                (.008,.009,.003),"keycap")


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


def illumination(world):
    for i,y in enumerate((-1.55,.06,1.67)):
        box(world,f"ceiling_panel_{i}",(.24,y,2.78),(.15,.56,.019),"powder")
        box(world,f"ceiling_panel_{i}_lens",(.24,y,2.758),(.13,.54,.003),"diffuser")
    # Soft ceiling light from the aisle illuminates the front artwork on the packs.
    ET.SubElement(world,"light",name="aisle_key",pos="-.65 -.68 2.65",dir=".70 .19 -.69",
                  type="directional",diffuse=".65 .65 .65",intensity="145000",
                  specular=".16 .16 .15",castshadow="true")
    ET.SubElement(world,"light",name="aisle_fill",pos="-.4 1.2 2.5",dir=".54 -.42 -.73",
                  type="directional",diffuse=".34 .37 .38",intensity="82000",
                  specular=".06 .06 .07",castshadow="false")
    ET.SubElement(world,"light",name="ceiling_panel_light",pos=".24 .06 2.74",dir="0 0 -1",
                  type="spot",intensity="20000",bulbradius=".16",cutoff="76",castshadow="true")


def overview(world):
    eye = np.array([-.58,-1.46,1.86])
    look = np.array([.36,-.16,.87])
    forward = look-eye
    right = np.cross(forward,[0,0,1])
    right /= np.linalg.norm(right)
    up = np.cross(right,forward)
    up /= np.linalg.norm(up)
    ET.SubElement(world,"camera",name="overview",pos=numbers(eye),xyaxes=numbers((*right,*up)),fovy="48")
