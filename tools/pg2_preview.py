"""
Previews the new range art in Blender with the same colours and the same haze formula that
unreal_scripts/pg2_look.py gives Unreal. It is NOT an Unreal picture: it checks shapes, textures
and the balance of light, not the engine.

    blender -b --python tools/pg2_preview.py -- <out folder>
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
import pg2_tonemap as tm  # noqa: E402

SRC = os.path.join(REPO, "assets_src", "range2")
OUT = sys.argv[sys.argv.index("--") + 1]
P = json.load(open(os.path.join(REPO, "unreal_scripts", "pg2_look_params.json")))
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def tex(nt, name, scale=None, data=False):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(SRC, name + ".jpg"), check_existing=True)
    if data:
        t.image.colorspace_settings.name = "Non-Color"
    if scale:
        g, m = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorMath")
        m.operation = "SCALE"
        m.inputs["Scale"].default_value = 1 / scale
        nt.links.new(g.outputs["Position"], m.inputs[0])
        nt.links.new(m.outputs[0], t.inputs[0])
    return t


def surface(name, d, n, scale=None, haze=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.88
    b.inputs["Specular IOR Level"].default_value = 0.3
    col = tex(nt, d, scale).outputs[0]
    nm, sep, comb, inv = (nt.nodes.new(x) for x in ("ShaderNodeNormalMap", "ShaderNodeSeparateColor", "ShaderNodeCombineColor", "ShaderNodeMath"))
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1
    nt.links.new(tex(nt, n, scale, True).outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], inv.inputs[1])       # DirectX -> OpenGL green
    for a, c in ((sep.outputs[0], 0), (inv.outputs[0], 1), (sep.outputs[2], 2)):
        nt.links.new(a, comb.inputs[c])
    nt.links.new(comb.outputs[0], nm.inputs["Color"])
    if not scale:
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    nt.links.new(col, b.inputs["Base Color"])
    return m


def emit(name, c):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = (*c, 1)
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def glb(name):
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, name + ".glb"))
    return [o for o in bpy.context.selected_objects if o.type == "MESH"][0]


# Unreal (x forward, y right) -> Blender (x forward, y left): mirror y of positions.
block = glb("SM_PG2_VaultBlock")
block.location = (5.1, -3.75, 0)
block.data.materials.clear()
block.data.materials.append(surface("block", "T_PG2_VaultBlock_D", "T_PG2_VaultBlock_N"))
wall = glb("SM_PG2_VaultWall")
wall.location = (3.675, 3.0, 0)
wall.data.materials.clear()
wall.data.materials.append(surface("wall", "T_PG2_VaultWall_D", "T_PG2_VaultWall_N"))
hills = glb("SM_PG2_Horizon")
hor, rid = np.array(P["sky_horizon"]), np.array(P["ridge"])
for slot, m in enumerate((emit("dome", hor), emit("near", rid), emit("far", rid * 0.45 + hor * 0.55))):
    names = [x.name.split(".")[0] for x in hills.data.materials]
    hills.data.materials[names.index(("Sky", "HillsNear", "HillsFar")[slot])] = m
hills.visible_shadow = hills.visible_diffuse = False
bpy.ops.mesh.primitive_plane_add(size=20000)
gm = surface("ground", "T_PG2_Ground_D", "T_PG2_Ground_N", 4.0)
bpy.context.object.data.materials.append(gm)


def ground_extras(nt):
    """Joints every 6 m and the 40 m tone map, as in the Unreal material."""
    def math_(op, a, b=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"], sep.inputs[0])
    d = [math_("ABSOLUTE", math_("SUBTRACT", math_("FLOORED_MODULO", math_("ADD", sep.outputs[i], 0.8 + i), 6.0), 3.0)) for i in (0, 1)]
    line = math_("LESS_THAN", math_("MINIMUM", *d), 0.006)
    ms = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex(nt, "T_PG2_Macro", 40.0, True).outputs[0], ms.inputs[0])
    f = math_("MULTIPLY", math_("ADD", 0.76, math_("MULTIPLY", ms.outputs[0], 0.48)), math_("SUBTRACT", 1.0, math_("MULTIPLY", ms.outputs[1], 0.18)))
    f = math_("MULTIPLY", f, math_("SUBTRACT", 1.0, math_("MULTIPLY", line, 0.65)))
    b = nt.nodes["Principled BSDF"]
    src = b.inputs["Base Color"].links[0].from_socket
    v = nt.nodes.new("ShaderNodeVectorMath")
    v.operation = "SCALE"
    nt.links.new(src, v.inputs[0])
    nt.links.new(f, v.inputs["Scale"])
    nt.links.new(v.outputs[0], b.inputs["Base Color"])


ground_extras(gm.node_tree)

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = P["sun_lux"]
sun.data.color = P["sun_color"]
sun.data.angle = math.radians(0.6)
p, y = math.radians(P["sun_pitch"]), math.radians(-P["sun_yaw"])
sun.rotation_euler = Vector((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p))).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)
w = bpy.data.worlds.new("w")
w.use_nodes = True
k = P["skylight_intensity"]
w.node_tree.nodes["Background"].inputs[0].default_value = (*(np.array(P["sky_mid"]) * k * np.array(P["skylight_color"])), 1)
sc.world = w

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.clip_end = 30000
cam.data.angle = math.radians(75)
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.samples = 24
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 1120, 630
sc.render.image_settings.file_format = "OPEN_EXR"

for name, loc, pitch, yaw in (("reference_framing", (-3.3, 0.4, 1.75), -4, 8), ("block_close", (2.4, -1.9, 1.5), -14, 30),
                              ("edge_close", (3.7, -2.0, 1.35), -22, 32), ("horizon", (0, 0, 1.7), 0, 20)):
    cam.location = loc
    a, b = math.radians(pitch), math.radians(-yaw)
    cam.rotation_euler = Vector((math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a))).to_track_quat("-Z", "Y").to_euler()
    f = os.path.join(OUT, name + ".exr")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(f)
    W, H = im.size
    px = np.empty(W * H * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(H, W, 4)[..., :3].astype(float)
    # Sky gradient and ground haze, the same formulas as the Unreal materials.
    fwd, right = cam.matrix_world.to_3x3() @ Vector((0, 0, -1)), cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
    t = math.tan(cam.data.angle / 2)
    xx, yy = np.meshgrid((np.arange(W) + .5) / W * 2 - 1, ((np.arange(H) + .5) / H * 2 - 1) * H / W)
    d = np.array(fwd) + (xx[..., None] * np.array(right) + yy[..., None] * np.array(up)) * t
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    e = np.maximum(d[..., 2:], 0)
    mid, top, ss = (np.array(P[q]) for q in ("sky_mid", "sky_top", "sky_sunside"))
    sky = hor + (mid - hor) * np.clip(e / 0.22, 0, 1)
    sky = sky + (top - mid) * np.clip((e - 0.22) / 0.33, 0, 1)
    to_sun = -np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
    glow = np.clip(d @ to_sun, 0, 1)[..., None] ** 3 * P.get("sun_glow", 0.45)
    sky = sky + (ss - sky) * glow
    dome = np.abs(px - hor).max(-1) < 2e-3 * hor.max()
    dist = np.where(d[..., 2] < -1e-5, cam.location.z / np.maximum(-d[..., 2], 1e-5), 0)
    hz = P.get("ground_haze_max", 0.22) * (1 - np.exp(-np.maximum(dist - 40, 0) / P.get("ground_haze_m", 900)))
    hz = np.where(dist > 25, hz, 0)[..., None]
    px = np.where(dome[..., None], sky, px * (1 - hz) + hor * hz)
    out = tm.lin_to_srgb(tm.film(px))
    res = bpy.data.images.new("o", W, H)
    res.colorspace_settings.name = "Non-Color"
    res.pixels.foreach_set(np.concatenate([out, np.ones((H, W, 1))], -1).astype(np.float32).ravel())
    sc.view_settings.view_transform = "Raw"
    sc.render.image_settings.file_format = "PNG"
    res.save_render(os.path.join(OUT, name + ".png"), scene=sc)
    sc.render.image_settings.file_format = "OPEN_EXR"
    os.remove(f)
