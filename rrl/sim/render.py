"""Fast RGB observations and calibration for the current articulated camera poses."""

from typing import Protocol

import mujoco
import numpy as np
from PIL import Image


# MuJoCo 4.0.1's Filament post-process dithers every frame. Encode its linear
# RGB8 target with the sRGB transfer function so identical states give identical pixels.
_linear = np.arange(256) / 255.0
_SRGB = np.rint(255 * np.where(_linear <= 0.0031308, 12.92 * _linear,
                               1.055 * _linear**(1 / 2.4) - 0.055)).astype(np.uint8)


class RenderBackend(Protocol):
    def render(self, camera_name: str) -> np.ndarray: ...
    def specs(self) -> dict: ...
    def close(self) -> None: ...


def _mount_camera(model, data, name, scene):
    camera = mujoco.MjvCamera()
    camera.type = mujoco.mjtCamera.mjCAMERA_FIXED
    camera.fixedcamid = model.camera(name).id
    mujoco.mjv_updateCamera(model, data, camera, scene)
    return camera


class _Filament:
    def __init__(self, model):
        from mujoco import mjrf
        from mujoco.rendering.filament.model_scene import ModelScene
        from mujoco.rendering.filament.renderer import Renderer as FilamentRenderer

        config = mjrf.ContextConfig()
        config.graphics_api = mjrf.GraphicsApi.GRAPHICS_API_VULKAN
        self.renderer = FilamentRenderer(mjrf.Context(config))
        self.scene = ModelScene(self.renderer.context, model, self.renderer.scene("world"))
        self.frustum = mujoco.MjvScene(model, maxgeom=1)
        self.buffers = {}

    def render(self, model, data, name, width, height):
        from mujoco.rendering.filament.renderer import View

        target = f"{width}x{height}"
        if target not in self.buffers:
            self.buffers[target] = np.empty((height, width, 3), dtype=np.uint8)
            self.renderer.target(target, self.buffers[target])
        _mount_camera(model, data, name, self.frustum)
        # Classic mono rendering uses the midpoint between the two stereo eyes.
        center = mujoco.mjv_averageCamera(*self.frustum.camera)
        self.scene.update(data)
        self.renderer.render([View(scene="world", target=target, camera=center,
                                   post_processing=False)])
        return _SRGB[self.buffers[target]]


class Renderer:
    """Render mounted cameras using Filament/Vulkan or classic MuJoCo/OSMesa."""

    def __init__(self, env, backend=None):
        if env.scene["render_mode"] != "fast":
            raise ValueError(f"unsupported render mode: {env.scene['render_mode']}")
        self.env = env
        self.cameras = env.scene["cameras"]
        self.backend = backend or env.scene.get("render_backend", "filament")
        if self.backend not in ("filament", "osmesa"):
            raise ValueError(f"unsupported render backend: {self.backend}")
        self.scale = env.scene.get("render_scale", 1)
        if type(self.scale) is not int or self.scale < 1:
            raise ValueError("render_scale must be a positive integer")
        self.filament = None
        self.buffers = {}

    def render(self, camera_name):
        config = self.cameras[camera_name]
        width, height = config["width"], config["height"]
        if self.backend == "filament":
            if self.filament is None:
                self.filament = _Filament(self.env.model)
            rgb = self.filament.render(self.env.model, self.env.data, camera_name,
                                       width * self.scale, height * self.scale)
            if self.scale > 1:
                rgb = np.array(Image.fromarray(rgb).resize((width, height), Image.Resampling.LANCZOS))
            return rgb
        if (width, height) not in self.buffers:
            self.buffers[width, height] = mujoco.Renderer(self.env.model, height=height, width=width)
        renderer = self.buffers[width, height]
        # Classic scene construction consults the prior view while placing headlight geometry.
        camera = _mount_camera(self.env.model, self.env.data, camera_name, renderer.scene)
        renderer.update_scene(self.env.data, camera=camera)
        return renderer.render()

    def specs(self):
        """Pixel centers start at (0,0). Both transforms map from x-right/y-down/z-forward."""
        m, d = self.env.model, self.env.data
        result = {}
        for name, config in self.cameras.items():
            width, height = config["width"], config["height"]
            cam = m.camera(name).id
            body = m.cam_bodyid[cam]
            focal = height / (2 * np.tan(np.deg2rad(m.cam_fovy[cam]) / 2))
            intrinsics = [[focal, 0, (width-1)/2], [0, focal, (height-1)/2], [0, 0, 1]]
            world = np.eye(4)
            world[:3, :3] = d.cam_xmat[cam].reshape(3, 3) @ np.diag([1, -1, -1])
            world[:3, 3] = d.cam_xpos[cam]
            mount = np.eye(4)
            body_from_world = d.xmat[body].reshape(3, 3).T
            mount[:3, :3] = body_from_world @ world[:3, :3]
            mount[:3, 3] = body_from_world @ (world[:3, 3] - d.xpos[body])
            result[name] = dict(width=width, height=height, intrinsics=intrinsics,
                                mount_body=m.body(body).name, camera_to_mount=mount.tolist(),
                                camera_to_world=world.tolist())
        return result

    def close(self):
        self.filament = None
        for renderer in self.buffers.values():
            renderer.close()
        self.buffers.clear()
