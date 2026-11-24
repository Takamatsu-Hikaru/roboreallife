"""Path trace the current MuJoCo visual scene with Mitsuba 3 on CPU."""

import mujoco
import numpy as np


_GEOM = mujoco.mjtGeom
_LIGHT = mujoco.mjtLightType
_DEFAULT_RGBA = (0.5, 0.5, 0.5, 1.0)
# Start at Filament's nominal 1/38400 exposure and calibrate linear gain against fast RGB.
_EXPOSURE = 1 / 100000
_EMISSION_SCALE = 0.1


def _rgb(value):
    return {"type": "rgb", "value": np.asarray(value, dtype=float).tolist()}


def _transform(mi, position, rotation, scale=(1, 1, 1)):
    matrix = np.eye(4)
    matrix[:3, :3] = rotation * scale
    matrix[:3, 3] = position
    return mi.ScalarTransform4f(matrix)


def _rgba(model, geom, material):
    color = tuple(map(float, model.geom_rgba[geom]))
    # ModelScene treats MuJoCo's default geom color as inherited from the material.
    if material >= 0 and color == _DEFAULT_RGBA:
        return tuple(map(float, model.mat_rgba[material]))
    return color


def _texture(mi, model, material, role, rgb=None):
    if material < 0:
        return None
    texture = model.mat_texid[material, role]
    if texture < 0 or model.tex_type[texture] != mujoco.mjtTexture.mjTEXTURE_2D:
        return None

    address = model.tex_adr[texture]
    if address < 0:
        texels, colorspace = mujoco.mj_loadTexture(model, int(texture))
    else:
        width, height, channels = model.tex_width[texture], model.tex_height[texture], model.tex_nchannel[texture]
        texels = model.tex_data[address:address + width * height * channels].reshape(height, width, channels)
        colorspace = model.tex_colorspace[texture]
    pixels = texels[:, :, :3] if texels.shape[2] >= 3 else np.repeat(texels[:, :, :1], 3, axis=2)
    linear = pixels.astype(np.float32) / 255
    if rgb is not None:
        if colorspace == mujoco.mjtColorSpace.mjCOLORSPACE_SRGB:
            linear = np.where(linear <= .04045, linear / 12.92, ((linear + .055) / 1.055) ** 2.4)
        linear *= np.asarray(rgb, dtype=np.float32)
    bitmap = mi.Bitmap(np.ascontiguousarray(linear))
    repeat_u, repeat_v = map(float, model.mat_texrepeat[material])
    return {"type": "bitmap", "bitmap": bitmap, "raw": True,
            "to_uv": mi.ScalarTransform3f().scale([repeat_u, repeat_v])}


def _material(mi, model, material, rgba):
    roles = mujoco.mjtTextureRole
    roughness = float(model.mat_roughness[material]) if material >= 0 else -1
    metallic = float(model.mat_metallic[material]) if material >= 0 else -1
    emission = float(model.mat_emission[material]) if material >= 0 else 0
    bsdf = {"type": "principled",
            "base_color": _texture(mi, model, material, roles.mjTEXROLE_RGB, rgba[:3]) or _rgb(rgba[:3]),
            "roughness": _texture(mi, model, material, roles.mjTEXROLE_ROUGHNESS) or
            (roughness if roughness >= 0 else .55),
            "metallic": max(0, metallic)}
    normalmap = _texture(mi, model, material, roles.mjTEXROLE_NORMAL)
    if normalmap is not None:
        bsdf = {"type": "normalmap", "normalmap": normalmap, "bsdf": bsdf}
    if rgba[3] < 1:
        bsdf = {"type": "mask", "opacity": rgba[3], "bsdf": bsdf}
    emitter = None
    if emission > 0:
        # MuJoCo's unitless material glow becomes outgoing linear radiance.
        emitter = {"type": "area", "radiance": _rgb(np.asarray(rgba[:3]) * emission * _EMISSION_SCALE)}
    return mi.load_dict(bsdf), emitter


def _mesh_arrays(model, mesh):
    vert, normal, tex = model.mesh_vertadr[mesh], model.mesh_normaladr[mesh], model.mesh_texcoordadr[mesh]
    face = model.mesh_faceadr[mesh]
    end = face + model.mesh_facenum[mesh]
    # Mitsuba indexes all vertex attributes together. MuJoCo indexes each face
    # corner's position, normal and UV independently, including at UV seams.
    indices = [model.mesh_face[face:end].ravel()]
    normals = model.mesh_facenormal[face:end].ravel()
    has_normals = normal >= 0 and np.all(normals >= 0)
    if has_normals:
        indices.append(normals)
    uv = model.mesh_facetexcoord[face:end].ravel()
    has_uv = tex >= 0 and np.all(uv >= 0)
    if has_uv:
        indices.append(uv)
    corners, faces = np.unique(np.column_stack(indices), axis=0, return_inverse=True)
    vertices = model.mesh_vert[vert + corners[:, 0]]
    normals = model.mesh_normal[normal + corners[:, 1]] if has_normals else None
    # MuJoCo's OBJ decoder already converts V to the bitmap's top-origin convention.
    texcoords = model.mesh_texcoord[tex + corners[:, -1]] if has_uv else None
    return vertices, faces.astype(np.uint32), normals, texcoords


def _ellipsoid_arrays(semi_axes, rings=16, segments=32):
    """UV-sphere mesh scaled to the semi-axes. Mitsuba spheres reject non-uniform scales."""
    theta = np.linspace(0, np.pi, rings + 1)[:, None]
    phi = np.linspace(0, 2 * np.pi, segments + 1)[None, :]
    unit = np.stack([np.sin(theta) * np.cos(phi), np.sin(theta) * np.sin(phi),
                     np.cos(theta) * np.ones_like(phi)], -1).reshape(-1, 3)
    axes = np.asarray(semi_axes, float)
    normals = unit / axes
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    row = segments + 1
    quads = [(r * row + s, (r + 1) * row + s, (r + 1) * row + s + 1, r * row + s + 1)
             for r in range(rings) for s in range(segments)]
    # The pole rows collapse to one point; drop their zero-area triangles (NaN shading frames).
    faces = np.array([tri for i, (a, b, c, d) in enumerate(quads)
                      for tri, keep in (((a, b, c), i < (rings - 1) * segments), ((a, c, d), i >= segments))
                      if keep], dtype=np.uint32)
    return unit * axes, faces, normals, None


def _mesh_shape(mi, name, arrays, bsdf, emitter=None, position=None, rotation=None):
    vertices, faces, normals, uv = arrays
    if position is not None:
        vertices = vertices @ rotation.T + position
        if normals is not None:
            normals = normals @ rotation.T
    props = mi.Properties()
    if emitter is not None:
        props["emitter"] = mi.load_dict(emitter)
    mesh = mi.Mesh(name, len(vertices), faces.size // 3, props,
                   has_vertex_normals=normals is not None, has_vertex_texcoords=uv is not None)
    mesh.set_bsdf(bsdf)
    params = mi.traverse(mesh)
    params["vertex_positions"] = vertices.astype(np.float32, copy=False).ravel()
    params["faces"] = faces.ravel()
    if normals is not None:
        params["vertex_normals"] = normals.astype(np.float32, copy=False).ravel()
    if uv is not None:
        params["vertex_texcoords"] = uv.ravel()
    params.update()
    return mesh


def _add_geometry(mi, scene, model, data):
    materials, meshes, instances = {}, {}, {}
    # Visual geoms: group 2, plus pure decoration in groups 0-1 that never collides (e.g. printed
    # tags built as scene meshes). Collision geoms (group 3, or colliding ones) are never drawn.
    decoration = (model.geom_group < 2) & (model.geom_contype == 0) & (model.geom_conaffinity == 0)
    # Scene-built fixtures whose one box is both the look and the contact (pharmacy cart top,
    # terminal cabinet, bin) carry a material; pure collision proxies do not. The environment's
    # ground plane is excluded: rooms draw their own floor.
    fixture = ((model.geom_group < 2) & (model.geom_matid >= 0)
               & (model.geom_type != _GEOM.mjGEOM_PLANE))
    for geom in np.flatnonzero((model.geom_group == 2) | decoration | fixture):
        material = int(model.geom_matid[geom])
        rgba = _rgba(model, geom, material)
        if rgba[3] <= 0:
            continue
        key = material, rgba
        if key not in materials:
            materials[key] = _material(mi, model, material, rgba)
        bsdf, emitter = materials[key]
        name = f"geom_{geom}"
        position = data.geom_xpos[geom]
        rotation = data.geom_xmat[geom].reshape(3, 3)
        size = model.geom_size[geom]
        kind = model.geom_type[geom]
        if kind == _GEOM.mjGEOM_MESH:
            mesh = int(model.geom_dataid[geom])
            if mesh not in meshes:
                meshes[mesh] = _mesh_arrays(model, mesh)
            # The compiled geom transform already accounts for mesh recentering/rotation.
            if emitter is not None:
                # Area emitters belong to individual meshes and cannot be instanced.
                scene[name] = _mesh_shape(mi, name, meshes[mesh], bsdf, emitter, position, rotation)
                continue
            instance_key = mesh, key
            if instance_key not in instances:
                group = f"mesh_group_{len(instances)}"
                instances[instance_key] = group
                scene[group] = {"type": "shapegroup", "mesh": _mesh_shape(mi, group, meshes[mesh], bsdf)}
            scene[name] = {"type": "instance", "group": {"type": "ref", "id": instances[instance_key]},
                           "to_world": _transform(mi, position, rotation)}
            continue

        surface = {"bsdf": bsdf}
        if emitter is not None:
            surface["emitter"] = emitter
        if kind == _GEOM.mjGEOM_BOX:
            scene[name] = {"type": "cube", "to_world": _transform(mi, position, rotation, size), **surface}
        elif kind == _GEOM.mjGEOM_PLANE:
            plane_size = [v if v > 0 else 2 * model.stat.extent for v in size[:2]]
            scene[name] = {"type": "rectangle",
                           "to_world": _transform(mi, position, rotation, [*plane_size, 1]), **surface}
        elif kind == _GEOM.mjGEOM_CYLINDER:
            radius, half_length = map(float, size[:2])
            axis = rotation[:, 2] * half_length
            scene[name] = {"type": "cylinder", "p0": (position - axis).tolist(),
                           "p1": (position + axis).tolist(), "radius": radius, **surface}
            scene[name + "_top"] = {"type": "disk", **surface,
                                    "to_world": _transform(mi, position + axis, rotation, [radius, radius, 1])}
            scene[name + "_bottom"] = {"type": "disk", **surface,
                                       "to_world": _transform(mi, position - axis, rotation,
                                                              [radius, -radius, -1])}
        elif kind == _GEOM.mjGEOM_SPHERE:
            scene[name] = {"type": "sphere", **surface,
                           "center": position.tolist(), "radius": float(size[0])}
        elif kind == _GEOM.mjGEOM_ELLIPSOID:
            scene[name] = _mesh_shape(mi, name, _ellipsoid_arrays(size), bsdf, emitter, position, rotation)
        elif kind == _GEOM.mjGEOM_CAPSULE:
            radius, half_length = map(float, size[:2])
            axis = rotation[:, 2] * half_length
            scene[name] = {"type": "cylinder", "p0": (position - axis).tolist(),
                           "p1": (position + axis).tolist(), "radius": radius, **surface}
            for end, centre in (("_top", position + axis), ("_bottom", position - axis)):
                scene[name + end] = {"type": "sphere", **surface, "center": centre.tolist(), "radius": radius}
        else:
            raise ValueError(f"unsupported visual geom {model.geom(geom).name or geom}: type {kind}")


def _add_lights(mi, scene, model, data):
    physical = np.any(model.light_intensity > 0)
    for i, kind in enumerate(model.light_type):
        # "gi_" lights stand in for indirect light in the rasteriser; path tracing computes it.
        if not model.light_active[i] or model.light(i).name.startswith("gi_"):
            continue
        intensity = model.light_intensity[i] if physical else 80000 / model.nlight
        rgb = model.light_diffuse[i] * (float(intensity) * _EXPOSURE)
        if not rgb.any():
            continue
        name = f"light_{i}"
        position, direction = data.light_xpos[i], data.light_xdir[i]
        if kind == _LIGHT.mjLIGHT_DIRECTIONAL:
            scene[name] = {"type": "directional", "direction": direction.tolist(), "irradiance": _rgb(rgb)}
        elif kind == _LIGHT.mjLIGHT_POINT:
            scene[name] = {"type": "point", "position": position.tolist(), "intensity": _rgb(rgb)}
        elif kind == _LIGHT.mjLIGHT_SPOT:
            cutoff = min(89.9, max(.01, float(model.light_cutoff[i])))
            beam = cutoff * (1 - float(model.light_softness[i]))
            up = np.eye(3)[np.argmin(np.abs(direction))]
            pose = mi.ScalarTransform4f().look_at(origin=position.tolist(),
                                                  target=(position + direction).tolist(), up=up.tolist())
            scene[name] = {"type": "spot", "to_world": pose, "cutoff_angle": cutoff,
                           "beam_width": min(cutoff - .001, max(0, beam)), "intensity": _rgb(rgb)}
        else:
            raise ValueError(f"unsupported light {model.light(i).name or i}: type {kind}")
    if not physical:
        # Diffuse approximation to Filament's fallback IBL for legacy MJCF.
        scene["ambient"] = {"type": "constant", "radiance": _rgb([5000 * _EXPOSURE] * 3)}


def _sensor(mi, env, camera, width, height, spp):
    model, data = env.model, env.data
    cam = model.camera(camera).id
    config = env.scene["cameras"].get(camera, {})
    native_width, native_height = model.cam_resolution[cam]
    if min(native_width, native_height) <= 1:
        native_width, native_height = 960, 640
    width = int(width if width is not None else config.get("width", native_width))
    height = int(height if height is not None else config.get("height", native_height))
    if min(width, height, spp) < 1:
        raise ValueError("camera width, height and samples per pixel must be positive")
    origin, rotation = data.cam_xpos[cam], data.cam_xmat[cam].reshape(3, 3)
    pose = mi.ScalarTransform4f().look_at(origin=origin.tolist(),
                                         target=(origin - rotation[:, 2]).tolist(),
                                         up=rotation[:, 1].tolist())
    return {"type": "perspective", "to_world": pose, "fov_axis": "y", "fov": float(model.cam_fovy[cam]),
            "near_clip": float(model.vis.map.znear * model.stat.extent),
            "far_clip": float(model.vis.map.zfar * model.stat.extent),
            "film": {"type": "hdrfilm", "width": width, "height": height,
                     "rfilter": {"type": "box"}},
            "sampler": {"type": "independent", "sample_count": spp}}


def render_quality(env, camera, *, spp=64, width=None, height=None):
    """Return an H×W×3 uint8 sRGB image of a named camera at the current simulation state."""
    import mitsuba as mi

    if mi.variant() not in ("scalar_rgb", "llvm_ad_rgb"):
        mi.set_variant("scalar_rgb")
    scene = {"type": "scene", "integrator": {"type": "volpath", "max_depth": 12},
             "sensor": _sensor(mi, env, camera, width, height, spp)}
    _add_geometry(mi, scene, env.model, env.data)
    _add_lights(mi, scene, env.model, env.data)
    image = mi.render(mi.load_dict(scene))
    rgb = np.array(mi.Bitmap(image).convert(mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, True))
    return despeckle(rgb)


def despeckle(rgb, threshold=60):
    """Replace isolated sample-noise pixels (dark specks and fireflies) by their 3x3 median.

    A pixel is replaced only when its luminance differs from the median of its neighbourhood by
    more than `threshold` (0-255); textures and edges vary smoothly over 3x3 and are kept."""
    img = rgb.astype(np.int16)
    padded = np.pad(img, ((1, 1), (1, 1), (0, 0)), mode="edge")
    h, w = img.shape[:2]
    stack = np.stack([padded[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3)])
    median = np.median(stack, axis=0)
    luminance = lambda a: a @ np.array([.299, .587, .114])
    outlier = np.abs(luminance(img) - luminance(median)) > threshold
    out = img.copy()
    out[outlier] = median[outlier]
    return out.astype(np.uint8)
