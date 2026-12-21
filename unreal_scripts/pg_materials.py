"""
Real-texture materials for the range (milestone 2, pass 2).

Textures are CC0 scans from Poly Haven (polyhaven.com). They are downloaded on first use into
third_party/polyhaven/ (git-ignored, about 34 MB) and imported to /Game/Playground/Textures.
Every material is rebuilt from scratch on each run, so editing this file and re-running
build_range.py is enough to change the look.

  M_PG_Ground  brushed concrete, world-aligned 2.5 m tiles, far-distance retiling and macro
               variation against visible repeats, sawcut expansion joints every 6 m
  M_PG_Block   cast granular concrete, triplanar so the 1.2 x 2.5 x 1 m block is not stretched
  M_PG_Wood    plywood for the 2x4 stands
  M_PG_Paper   silhouette target print (assets_src/textures/T_Target_Silhouette.jpg)
  M_PG_Steel   painted dark steel
"""

import hashlib
import os
import subprocess

import unreal

from pg_common import DOWNLOAD_DIR, TEXTURE_SRC_DIR, log, warn

MAT_DIR = "/Game/Playground/Materials"
TEX_DIR = "/Game/Playground/Textures"
PH_URL = "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/{id}/{id}_{map}_2k.jpg"

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
ST = unreal.MaterialSamplerType

# Materials are only rebuilt when this file changes: every rebuild gives the material a new
# identity and costs minutes of shader compiling on the M1.
with open(os.path.abspath(__file__), "rb") as _f:
    VERSION = hashlib.sha1(_f.read()).hexdigest()[:12]
_VERSION_TAG = "pg_version"


def up_to_date(name):
    path = f"{MAT_DIR}/{name}"
    if eal.does_asset_exist(path):
        mat = eal.load_asset(path)
        if eal.get_metadata_tag(mat, _VERSION_TAG) == VERSION:
            return mat
    return None


# ---------------------------------------------------------------- textures
def _download(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    log(f"downloading {url}")
    # The system curl uses the macOS keychain for TLS; the editor's bundled Python may not.
    subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", tmp, url], check=True)
    os.replace(tmp, dest)


def import_texture(src_file, asset_name, kind):
    """kind: 'color' (sRGB), 'normal' (DirectX normal map) or 'masks' (linear packed channels)."""
    path = f"{TEX_DIR}/{asset_name}"
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", src_file)
    task.set_editor_property("destination_path", TEX_DIR)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    asset_tools.import_asset_tasks([task])
    imported = list(task.get_editor_property("imported_object_paths") or [])
    tex = eal.load_asset(path) or (eal.load_asset(imported[0]) if imported else None)
    if tex is None:
        raise RuntimeError(f"[pg] texture import failed: {src_file}")
    if kind == "normal":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif kind == "masks":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    else:
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    eal.save_loaded_asset(tex)
    log(f"imported {tex.get_path_name()}")
    return tex


def polyhaven_set(ph_id, short):
    """Download (once) and import diffuse, DirectX normal and ARM (AO/rough/metal) for a Poly Haven texture."""
    out = {}
    for ph_map, suffix, kind in (("diff", "D", "color"), ("nor_dx", "N", "normal"), ("arm", "ARM", "masks")):
        name = f"T_{short}_{suffix}"
        if not eal.does_asset_exist(f"{TEX_DIR}/{name}"):
            src = os.path.join(DOWNLOAD_DIR, ph_id, f"{name}.jpg")
            if not os.path.exists(src):
                _download(PH_URL.format(id=ph_id, map=ph_map), src)
            import_texture(src, name, kind)
        out[suffix] = eal.load_asset(f"{TEX_DIR}/{name}")
    return out


# ---------------------------------------------------------------- graph builder
class Graph:
    """Small helper over MaterialEditingLibrary. Inputs may be expressions or plain floats."""

    def __init__(self, name):
        path = f"{MAT_DIR}/{name}"
        if eal.does_asset_exist(path):
            self.mat = eal.load_asset(path)
            mel.delete_all_material_expressions(self.mat)
        else:
            self.mat = asset_tools.create_asset(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
        self.path = path
        self._n = 0

    def node(self, cls, **props):
        col, row = divmod(self._n, 14)
        self._n += 1
        e = mel.create_material_expression(self.mat, cls, -2400 + col * 260, -900 + row * 130)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def link(self, src, dst, dst_input="", src_output=""):
        if not mel.connect_material_expressions(src, src_output, dst, dst_input):
            warn(f"{self.path}: could not connect {src.get_class().get_name()}.{src_output!r} -> "
                 f"{dst.get_class().get_name()}.{dst_input!r}")

    def _bin(self, cls, a, b):
        e = self.node(cls)
        for pin, v, const in (("A", a, "const_a"), ("B", b, "const_b")):
            if isinstance(v, (int, float)):
                e.set_editor_property(const, float(v))
            else:
                self.link(v, e, pin)
        return e

    def add(self, a, b): return self._bin(unreal.MaterialExpressionAdd, a, b)
    def sub(self, a, b): return self._bin(unreal.MaterialExpressionSubtract, a, b)
    def mul(self, a, b): return self._bin(unreal.MaterialExpressionMultiply, a, b)
    def div(self, a, b): return self._bin(unreal.MaterialExpressionDivide, a, b)
    def min(self, a, b): return self._bin(unreal.MaterialExpressionMin, a, b)

    def one(self, cls, a):
        e = self.node(cls)
        self.link(a, e, "")
        return e

    def sat(self, a): return self.one(unreal.MaterialExpressionSaturate, a)
    def abs(self, a): return self.one(unreal.MaterialExpressionAbs, a)
    def frac(self, a): return self.one(unreal.MaterialExpressionFrac, a)

    def remap01(self, a, lo, hi):
        """saturate((a - lo) / (hi - lo))"""
        return self.sat(self.div(self.sub(a, lo), hi - lo))

    def lerp(self, a, b, alpha):
        e = self.node(unreal.MaterialExpressionLinearInterpolate)
        for pin, v, const in (("A", a, "const_a"), ("B", b, "const_b"), ("Alpha", alpha, "const_alpha")):
            if isinstance(v, (int, float)):
                e.set_editor_property(const, float(v))
            else:
                self.link(v, e, pin)
        return e

    def const(self, v): return self.node(unreal.MaterialExpressionConstant, r=float(v))

    def vec3(self, r, g, b):
        return self.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(r, g, b, 1.0))

    def mask(self, a, r=False, g=False, b=False, al=False):
        e = self.node(unreal.MaterialExpressionComponentMask, r=r, g=g, b=b, a=al)
        self.link(a, e, "")
        return e

    def world_pos(self): return self.node(unreal.MaterialExpressionWorldPosition)
    def depth(self): return self.node(unreal.MaterialExpressionPixelDepth)

    def desat(self, a, fraction):
        e = self.node(unreal.MaterialExpressionDesaturation)
        self.link(a, e, "")
        self.link(self.const(fraction), e, "Fraction")
        return e

    def tex(self, texture, uv, sampler):
        e = self.node(unreal.MaterialExpressionTextureSample, texture=texture, sampler_type=sampler)
        if uv is not None:
            self.link(uv, e, "UVs")
        return e

    def out(self, expr, prop, src_output=""):
        if not mel.connect_material_property(expr, src_output, prop):
            warn(f"{self.path}: could not connect to {prop}")

    def finish(self):
        if hasattr(mel, "layout_material_expressions"):
            mel.layout_material_expressions(self.mat)
        mel.recompile_material(self.mat)
        eal.set_metadata_tag(self.mat, _VERSION_TAG, VERSION)
        eal.save_loaded_asset(self.mat)
        log(f"material {self.path} rebuilt ({self._n} nodes)")
        return self.mat


# ---------------------------------------------------------------- materials
def ground_material(t):
    if up_to_date("M_PG_Ground"):
        return up_to_date("M_PG_Ground")
    g = Graph("M_PG_Ground")
    xy = g.mask(g.world_pos(), r=True, g=True)
    depth = g.depth()

    # Near tiling = real scan size (2.5 m). Far tiling is 4.37x larger and fades in from 15 to
    # 60 m so the repeat pattern does not show on the huge pad.
    uv_near = g.div(xy, 250.0)
    uv_far = g.div(xy, 250.0 * 4.37)
    far = g.remap01(depth, 1500.0, 6000.0)
    col = g.lerp(g.tex(t["D"], uv_near, ST.SAMPLERTYPE_COLOR), g.tex(t["D"], uv_far, ST.SAMPLERTYPE_COLOR), far)
    arm = g.lerp(g.tex(t["ARM"], uv_near, ST.SAMPLERTYPE_MASKS), g.tex(t["ARM"], uv_far, ST.SAMPLERTYPE_MASKS), far)
    nrm_near = g.tex(t["N"], uv_near, ST.SAMPLERTYPE_NORMAL)
    nrm = g.lerp(nrm_near, g.vec3(0.0, 0.0, 1.0), g.mul(far, 0.6))

    # Macro variation: the scan's own luminance sampled at ~41 m breaks up large-scale repeats.
    macro = g.mask(g.tex(t["D"], g.div(xy, 4100.0), ST.SAMPLERTYPE_COLOR), r=True)
    macro_f = g.lerp(0.82, 1.12, g.remap01(macro, 0.25, 0.6))

    # The scan is warm brown; the reference pad is a light, slightly cool grey, so take
    # nearly all of the colour out and keep only the scan's luminance detail.
    base = g.mul(g.mul(g.desat(col, 0.9), macro_f), g.vec3(1.12, 1.15, 1.20))

    # Sawcut expansion joints on a 6 m grid: distance (cm) to the nearest joint line.
    cell = g.div(xy, 600.0)
    dist2 = g.mul(g.abs(g.sub(g.frac(g.add(cell, 0.5)), 0.5)), 600.0)
    dist = g.min(g.mask(dist2, r=True), g.mask(dist2, g=True))
    fade = g.sub(1.0, g.remap01(depth, 1200.0, 5000.0))  # fade before the thin lines alias
    joint = g.mul(g.sub(1.0, g.remap01(dist, 0.5, 1.4)), fade)
    grime = g.mul(g.sub(1.0, g.remap01(dist, 1.0, 14.0)), g.mul(fade, 0.6))
    base = g.mul(g.mul(base, g.lerp(1.0, 0.55, joint)), g.lerp(1.0, 0.86, grime))

    g.out(base, MP.MP_BASE_COLOR)
    g.out(g.lerp(g.mask(arm, g=True), 1.0, joint), MP.MP_ROUGHNESS)
    g.out(g.mask(arm, r=True), MP.MP_AMBIENT_OCCLUSION)
    g.out(g.lerp(nrm, g.vec3(0.0, 0.0, 1.0), joint), MP.MP_NORMAL)
    return g.finish()


def block_material(t):
    """Triplanar (world-aligned) cast concrete: no stretching whatever the block's scale."""
    if up_to_date("M_PG_Block"):
        return up_to_date("M_PG_Block")
    g = Graph("M_PG_Block")
    wp = g.div(g.world_pos(), 240.0)
    uv_x = g.mask(wp, g=True, b=True)   # faces pointing along X
    uv_y = g.mask(wp, r=True, b=True)   # faces pointing along Y
    uv_z = g.mask(wp, r=True, g=True)   # top / bottom
    n = g.abs(g.node(unreal.MaterialExpressionVertexNormalWS))
    nx, ny, nz = g.mask(n, r=True), g.mask(n, g=True), g.mask(n, b=True)
    total = g.add(g.add(nx, ny), nz)

    def tri(texture, sampler, out_mask=None):
        parts = []
        for uv, w in ((uv_x, nx), (uv_y, ny), (uv_z, nz)):
            s = g.tex(texture, uv, sampler)
            parts.append(g.mul(g.mask(s, **out_mask) if out_mask else s, w))
        return g.div(g.add(g.add(parts[0], parts[1]), parts[2]), total)

    col = tri(t["D"], ST.SAMPLERTYPE_COLOR)
    rough = tri(t["ARM"], ST.SAMPLERTYPE_MASKS, {"g": True})
    nrm = tri(t["N"], ST.SAMPLERTYPE_NORMAL)
    g.out(g.mul(g.desat(col, 0.85), g.vec3(1.08, 1.10, 1.14)), MP.MP_BASE_COLOR)
    g.out(rough, MP.MP_ROUGHNESS)
    g.out(nrm, MP.MP_NORMAL)
    return g.finish()


def wood_material(t):
    if up_to_date("M_PG_Wood"):
        return up_to_date("M_PG_Wood")
    g = Graph("M_PG_Wood")
    uv = g.mul(g.node(unreal.MaterialExpressionTextureCoordinate), 0.6)
    g.out(g.mul(g.tex(t["D"], uv, ST.SAMPLERTYPE_COLOR), g.vec3(1.05, 0.95, 0.80)), MP.MP_BASE_COLOR)
    g.out(g.mask(g.tex(t["ARM"], uv, ST.SAMPLERTYPE_MASKS), g=True), MP.MP_ROUGHNESS)
    g.out(g.tex(t["N"], uv, ST.SAMPLERTYPE_NORMAL), MP.MP_NORMAL)
    return g.finish()


def paper_material():
    tex = import_texture(os.path.join(TEXTURE_SRC_DIR, "T_Target_Silhouette.jpg"), "T_Target_Silhouette", "color")
    if up_to_date("M_PG_Paper"):
        return up_to_date("M_PG_Paper")
    g = Graph("M_PG_Paper")
    # Object-space position maps the print onto the shooter-facing (-X) side of the engine cube,
    # independent of where the target stands: u runs with +Y (right), v runs down from the top.
    if hasattr(unreal, "MaterialExpressionLocalPosition"):
        lp = g.node(unreal.MaterialExpressionLocalPosition)
        u = g.div(g.add(g.mask(lp, g=True), 50.0), 100.0)
        v = g.div(g.sub(50.0, g.mask(lp, b=True)), 100.0)
        uv = g.node(unreal.MaterialExpressionAppendVector)
        g.link(u, uv, "A")
        g.link(v, uv, "B")
    else:
        uv = None
    g.out(g.tex(tex, uv, ST.SAMPLERTYPE_COLOR), MP.MP_BASE_COLOR)
    g.out(g.const(0.92), MP.MP_ROUGHNESS)
    return g.finish()


def steel_material():
    if up_to_date("M_PG_Steel"):
        return up_to_date("M_PG_Steel")
    g = Graph("M_PG_Steel")
    g.out(g.vec3(0.035, 0.036, 0.038), MP.MP_BASE_COLOR)   # flat dark paint over steel
    g.out(g.const(0.55), MP.MP_ROUGHNESS)
    g.out(g.const(0.2), MP.MP_METALLIC)
    return g.finish()


def build_all():
    """Returns a dict of materials. Falls back to None entries if textures cannot be fetched."""
    mats = {"ground": None, "block": None, "wood": None, "paper": None, "steel": None}
    try:
        mats["ground"] = ground_material(polyhaven_set("brushed_concrete", "BrushedConcrete"))
        mats["block"] = block_material(polyhaven_set("granular_concrete", "GranularConcrete"))
        mats["wood"] = wood_material(polyhaven_set("plywood", "Plywood"))
    except Exception as exc:  # no network, curl missing, import error...
        warn(f"real-texture materials failed, keeping blockout materials: {exc}")
    try:
        mats["paper"] = paper_material()
    except Exception as exc:
        warn(f"paper target material failed: {exc}")
    mats["steel"] = steel_material()
    return mats
