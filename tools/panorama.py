"""Render a scene from several angles for a visual quality review, plus the subject's own cameras.

The scene's overview camera is re-aimed in memory (the scene file is untouched). Each viewpoint is
placed on a ray from the workspace centre and pulled back inside the room if a wall is in the way.

    python -m tools.panorama tasks/store_restock_v0 -o out/panorama/store_restock_v0
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os

from rrl.sim.env import Env
from rrl.sim.render import Renderer

# name: (direction from the workspace centre, distance m)
VIEWS = {
    "rear_right": ((-.6, -.8, .75), 2.1),
    "left_side": ((.1, 1., .55), 2.0),
    "front": ((1., .2, .55), 2.0),
    "top": ((0., 0., 1.), 1.7),
}
SIZE = (1280, 800)


def look_at(eye, target):
    f = target - eye; f /= np.linalg.norm(f)
    hint = np.array([0., 0., 1.]) if abs(f[2]) < .95 else np.array([1., 0., 0.])
    r = np.cross(f, hint); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    q = np.empty(4)
    mujoco.mju_mat2Quat(q, np.column_stack([r, u, -f]).flatten())
    return q


def inside_room(m, d, centre, eye, margin=.15):
    """Walk a ray from the centre to the eye; stop before the first world-fixed geom (walls, ceiling)."""
    direction = eye - centre; length = np.linalg.norm(direction); direction /= length
    start, travelled = centre.copy(), 0.
    gid = np.array([-1], dtype=np.int32)
    while True:
        hit = mujoco.mj_ray(m, d, start, direction, None, 1, -1, gid)
        if hit < 0 or travelled + hit >= length:
            return eye
        if m.geom_bodyid[gid[0]] == 0:
            return centre + direction * max(.3, travelled + hit - margin)
        travelled += hit + 1e-3
        start = centre + direction * travelled


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args()
    env = Env(args.task)
    env.reset(next(iter(env.task.init_states)))
    m, d = env.model, env.data
    args.out.mkdir(parents=True, exist_ok=True)
    for stale in args.out.glob("*.png"):
        stale.unlink()
    subject_cameras = list(env.scene["cameras"])
    env.scene["cameras"]["overview"] = {"width": SIZE[0], "height": SIZE[1]}
    cam = m.camera("overview").id
    free = [m.jnt_bodyid[j] for j in range(m.njnt) if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_FREE]
    objects = np.mean([d.xpos[b] for b in free], axis=0) if free else np.zeros(3)
    base = d.xpos[m.body(env.robot["base_body"]).id]
    centre = np.array([*(.4 * base[:2] + .6 * objects[:2]), .85])
    review = [m.camera(i).name for i in range(m.ncam) if m.camera(i).name.startswith("review_")]
    for name in review:
        env.scene["cameras"][name] = {"width": SIZE[0], "height": SIZE[1]}
    renderer = Renderer(env)
    shots = []
    try:
        shots.append(("overview", renderer.render("overview")))
        # Tight rooms define their own observer cameras; otherwise orbit the workspace centre.
        for name in review:
            shots.append((name.removeprefix("review_"), renderer.render(name)))
        for name, (direction, dist) in ({} if review else VIEWS).items():
            direction = np.asarray(direction) / np.linalg.norm(direction)
            eye = inside_room(m, d, centre, centre + direction * dist)
            m.cam_pos[cam], m.cam_quat[cam], m.cam_fovy[cam] = eye, look_at(eye, centre), 62
            mujoco.mj_kinematics(m, d)
            mujoco.mj_camlight(m, d)  # camera world poses are computed here, not in mj_kinematics
            shots.append((name, renderer.render("overview")))
        for name in subject_cameras:
            shots.append((f"robot_{name}", renderer.render(name)))
    finally:
        renderer.close()
    for name, rgb in shots:
        Image.fromarray(rgb).save(args.out / f"{name}.png")
    # Contact sheet: 3 columns, each tile 640x400, label in the corner.
    tile, cols = (640, 400), 3
    rows = -(-len(shots) // cols)
    sheet = Image.new("RGB", (tile[0] * cols, tile[1] * rows), (20, 20, 20))
    font_path = os.environ.get("RRL_FONT")
    font = ImageFont.truetype(font_path, 22) if font_path else ImageFont.load_default()
    for i, (name, rgb) in enumerate(shots):
        img = Image.fromarray(rgb); img.thumbnail(tile)
        x, y = (i % cols) * tile[0], (i // cols) * tile[1]
        sheet.paste(img, (x + (tile[0] - img.width) // 2, y + (tile[1] - img.height) // 2))
        draw = ImageDraw.Draw(sheet)
        draw.rectangle([x, y, x + 12 * len(name) + 16, y + 32], fill=(0, 0, 0))
        draw.text((x + 8, y + 4), name, fill=(255, 255, 255), font=font)
    sheet.save(args.out / "sheet.jpg", quality=90)
    print("wrote", args.out, [n for n, _ in shots])


if __name__ == "__main__":
    main()
