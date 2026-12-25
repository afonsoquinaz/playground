"""
Second look of the range: a new level L_Range2 made from a copy of L_Range.   NOT TESTED in Unreal.

Runs inside the editor (tools/pg2.sh look | test). It never changes L_Range, build_range.py or
pg_materials.py: it copies the level, then replaces what makes it look unfinished.

  problem in L_Range                          here
  dark blue band above the horizon            no height fog and no sky atmosphere: a painted dome whose
                                              horizon colour is also the haze colour of the ground
  two pyramids                                two lines of low hills on the whole horizon
  sharp, uniform blocks                       cast blocks with a chipped 2.4 cm edge and rain stains
  flat, bluish light from behind              sun from the left, 35 degrees, as in the reference
  a gun flash changes the whole picture       fixed exposure
  brush swirls that repeat on the ground      new 4 m tile plus a 40 m tone map

Every colour comes from pg2_look_params.json, solved from the reference by tools/pg2_tonemap.py.
"""
import hashlib
import importlib
import json
import math
import os
import shutil
import subprocess
import sys

import unreal

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import pg_materials  # noqa: E402  (only its Graph helper is used)
importlib.reload(pg_materials)
from pg_materials import Graph  # noqa: E402

REPO = os.path.dirname(_here)
SRC = os.path.join(REPO, "assets_src", "range2")
OLD_LEVEL, NEW_LEVEL = "/Game/Playground/Maps/L_Range", "/Game/Playground/Maps/L_Range2"
ART, MATS = "/Game/Playground/Range2", pg_materials.MAT_DIR
TAG = "PG2_Generated"
EXPOSURE_FILE = os.path.join(_here, "pg2_exposure.json")      # written by pg2_look_test.py

eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP, ST = unreal.MaterialProperty, unreal.MaterialSamplerType

P = json.load(open(os.path.join(_here, "pg2_look_params.json")))
if os.path.exists(EXPOSURE_FILE):
    P["exposure_bias"] = json.load(open(EXPOSURE_FILE))["exposure_bias"]
PROBLEMS = []


def log(m):
    unreal.log(f"[pg2] {m}")


def problem(m):
    PROBLEMS.append(m)
    unreal.log_warning(f"[pg2] PROBLEM {m}")


def put(obj, **props):
    for k, v in props.items():
        try:
            obj.set_editor_property(k, v)
        except Exception as exc:
            problem(f"{obj.get_name() if hasattr(obj, 'get_name') else type(obj).__name__}.{k}: {exc}")


# ------------------------------------------------------------------ assets
def file_hash(*paths):
    h = hashlib.sha1()
    for p in paths:
        with open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


def run_import(path, dest, name):
    t = unreal.AssetImportTask()
    put(t, filename=path, destination_path=dest, destination_name=name, replace_existing=True,
        automated=True, save=False)
    tools.import_asset_tasks([t])
    return [str(p) for p in (t.get_editor_property("imported_object_paths") or [])]


def texture(name, kind):
    src, path = os.path.join(SRC, name + ".jpg"), f"{ART}/{name}"
    stamp = file_hash(src)
    tex = eal.load_asset(path) if eal.does_asset_exist(path) else None
    if tex and eal.get_metadata_tag(tex, "pg2") == stamp:
        return tex
    run_import(src, ART, name)
    tex = eal.load_asset(path)
    if not tex:
        raise RuntimeError(f"[pg2] could not import {src}")
    C, G = unreal.TextureCompressionSettings, unreal.TextureGroup
    if kind == "normal":
        put(tex, compression_settings=C.TC_NORMALMAP, srgb=False, lod_group=G.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif kind == "masks":
        put(tex, compression_settings=C.TC_MASKS, srgb=False, lod_group=G.TEXTUREGROUP_WORLD)
    else:
        put(tex, srgb=True, lod_group=G.TEXTUREGROUP_WORLD)
    eal.set_metadata_tag(tex, "pg2", stamp)
    eal.save_loaded_asset(tex)
    return tex


def static_mesh(name):
    src, dest = os.path.join(SRC, name + ".glb"), f"{ART}/{name}"
    stamp = file_hash(src)

    def find():
        for p in eal.list_assets(dest, recursive=True) if eal.does_directory_exist(dest) else []:
            a = eal.load_asset(p)
            if isinstance(a, unreal.StaticMesh):
                return a
        return None
    m = find()
    if m and eal.get_metadata_tag(m, "pg2") == stamp:
        return m
    run_import(src, dest, name)
    m = find()
    if not m:
        raise RuntimeError(f"[pg2] could not import {src}")
    # An M1 has no Nanite and would draw its simplified stand-in: no chipped edges, perhaps no hills.
    try:
        n = m.get_editor_property("nanite_settings")
        n.set_editor_property("enabled", False)
        unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_nanite_settings(m, n)
        log(f"{name}: {m.get_num_triangles(0)} triangles")
    except Exception as exc:
        problem(f"{name}: could not turn Nanite off ({exc})")
    eal.set_metadata_tag(m, "pg2", stamp)
    eal.save_directory(dest, only_if_is_dirty=False, recursive=True)
    return m


def sounds():
    """Recorded sounds (assets_src/audio/recorded, CC0 and public domain). The weapon code picks them up by name."""
    folder, dest, out = os.path.join(REPO, "assets_src", "audio", "recorded"), f"{ART}/Sounds", {}
    for f in sorted(os.listdir(folder)):
        name = f[:-5]
        if not f.endswith(".flac"):
            continue
        path, stamp = f"{dest}/{name}", file_hash(os.path.join(folder, f))
        wave = eal.load_asset(path) if eal.does_asset_exist(path) else None
        if not wave or eal.get_metadata_tag(wave, "pg2") != stamp:
            run_import(os.path.join(folder, f), dest, name)
            wave = eal.load_asset(path)
            if not wave:                          # macOS can turn it into a WAV by itself
                wav = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), name + ".wav")
                subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", os.path.join(folder, f), wav], check=True)
                run_import(wav, dest, name)
                wave = eal.load_asset(path)
            if not wave:
                problem(f"could not import {f}")
                continue
            put(wave, looping="Loop" in name)
            eal.set_metadata_tag(wave, "pg2", stamp)
            eal.save_loaded_asset(wave)
        out[name] = wave
    return out


def compatible_pistol_poses():
    """Lets the sample's skeleton play Epic's template pistol poses, if tools/pg2_get_pistol_anims.sh copied them."""
    pose = "/Game/Characters/Mannequins/Anims/Pistol/MF_Pistol_Idle_ADS"
    if not eal.does_asset_exist(pose):
        problem("template pistol poses are not in the project: run ./tools/pg2_get_pistol_anims.sh")
        return
    theirs = eal.load_asset(pose).get_editor_property("skeleton")
    ours = [eal.load_asset(p) for p in eal.list_assets("/Game/Characters", recursive=True) if "SK_UEFN_Mannequin" in p]
    ours = [s for s in ours if isinstance(s, unreal.Skeleton)]
    if not ours:
        problem("SK_UEFN_Mannequin not found, the pistol poses cannot be used yet")
    for s in ours:
        if theirs not in list(s.get_editor_property("compatible_skeletons")):
            # The sample's files are not in git: keep the original next to our other saves first.
            rel = s.get_path_name().split(".")[0].replace("/Game/", "", 1) + ".uasset"
            content = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
            keep = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "pg2_originals", rel)
            if not os.path.exists(keep):
                os.makedirs(os.path.dirname(keep), exist_ok=True)
                shutil.copy2(os.path.join(content, rel), keep)
            s.add_compatible_skeleton(theirs)
            eal.save_loaded_asset(s)
            log("pistol poses can now be played on the sample's body")


# ------------------------------------------------------------------ materials
STAMP = file_hash(os.path.abspath(__file__), os.path.join(_here, "pg2_look_params.json"))


def material(name, build):
    path = f"{MATS}/{name}"
    if eal.does_asset_exist(path):
        old = eal.load_asset(path)
        if eal.get_metadata_tag(old, "pg2") == STAMP:
            return old
    g = Graph(name)
    build(g)
    g.finish()
    eal.set_metadata_tag(g.mat, "pg2", STAMP)
    eal.save_loaded_asset(g.mat)
    return g.mat


def ground_graph(d, n, macro):
    def build(g):
        xy, depth = g.mask(g.world_pos(), r=True, g=True), g.depth()
        near, far = g.div(xy, 400.0), g.div(xy, 400.0 * 3.73)
        blend = g.remap01(depth, 1200.0, 5000.0)
        col = g.lerp(g.tex(d, near, ST.SAMPLERTYPE_COLOR), g.tex(d, far, ST.SAMPLERTYPE_COLOR), blend)
        m = g.tex(macro, g.div(xy, 4000.0), ST.SAMPLERTYPE_MASKS)
        wide = g.mask(g.tex(macro, g.div(xy, 27100.0), ST.SAMPLERTYPE_MASKS), r=True)
        tone, damp = g.mask(m, r=True), g.mask(m, g=True)
        shade = g.mul(g.add(g.mul(tone, 0.48), 0.76), g.sub(1.0, g.mul(damp, 0.18)))
        shade = g.mul(shade, g.add(g.mul(wide, 0.30), 0.85))
        # Sawn joints every 6 m, offset so that none runs through the spawn point.
        cell = g.div(g.add(xy, 120.0), 600.0)
        dist2 = g.mul(g.abs(g.sub(g.frac(cell), 0.5)), 600.0)
        dist = g.min(g.mask(dist2, r=True), g.mask(dist2, g=True))
        fade = g.sub(1.0, g.remap01(depth, 1500.0, 6000.0))
        joint = g.mul(g.sub(1.0, g.remap01(dist, 0.4, 1.1)), fade)
        grime = g.mul(g.sub(1.0, g.remap01(dist, 1.0, 12.0)), g.mul(fade, 0.5))
        shade = g.mul(shade, g.mul(g.lerp(1.0, 0.38, joint), g.lerp(1.0, 0.86, grime)))
        # Haze: far ground turns into the exact colour of the sky at the horizon.
        x = g.div(g.remap01(depth, 4000.0, 1000000.0), P["ground_haze_m"] * 100.0 / 996000.0)
        haze = g.mul(g.div(x, g.add(x, 1.0)), P["ground_haze_max"])
        g.out(g.mul(g.mul(col, shade), g.sub(1.0, haze)), MP.MP_BASE_COLOR)
        g.out(g.mul(g.vec3(*P["sky_horizon"]), haze), MP.MP_EMISSIVE_COLOR)
        g.out(g.sub(0.92, g.mul(damp, 0.14)), MP.MP_ROUGHNESS)
        g.out(g.const(0.3), MP.MP_SPECULAR)
        flat = g.vec3(0.0, 0.0, 1.0)
        nrm = g.lerp(g.tex(n, near, ST.SAMPLERTYPE_NORMAL), flat, g.mul(blend, 0.8))
        g.out(g.lerp(nrm, flat, joint), MP.MP_NORMAL)
    return build


def cast_graph(d, n):
    def build(g):
        g.out(g.tex(d, None, ST.SAMPLERTYPE_COLOR), MP.MP_BASE_COLOR)
        g.out(g.tex(n, None, ST.SAMPLERTYPE_NORMAL), MP.MP_NORMAL)
        g.out(g.const(0.88), MP.MP_ROUGHNESS)
        g.out(g.const(0.3), MP.MP_SPECULAR)
    return build


def unlit(g):
    put(g.mat, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)


def to_sun():
    p, y = math.radians(P["sun_pitch"]), math.radians(P["sun_yaw"])
    return -math.cos(p) * math.cos(y), -math.cos(p) * math.sin(y), -math.sin(p)


def sky_graph(g):
    unlit(g)
    v = g.mul(g.node(unreal.MaterialExpressionCameraVectorWS), -1.0)      # from the eye to the sky
    z = g.mask(v, b=True)
    c = g.lerp(g.vec3(*P["sky_horizon"]), g.vec3(*P["sky_mid"]), g.remap01(z, 0.0, 0.22))
    c = g.lerp(c, g.vec3(*P["sky_top"]), g.remap01(z, 0.22, 0.55))
    s = to_sun()
    dot = g.sat(g.add(g.add(g.mul(g.mask(v, r=True), s[0]), g.mul(g.mask(v, g=True), s[1])), g.mul(z, s[2])))
    glow = g.mul(g.mul(g.mul(dot, dot), dot), P["sun_glow"])
    g.out(g.lerp(c, g.vec3(*P["sky_sunside"]), glow), MP.MP_EMISSIVE_COLOR)


def flat_graph(rgb):
    def build(g):
        unlit(g)
        g.out(g.vec3(*rgb), MP.MP_EMISSIVE_COLOR)
    return build


# ------------------------------------------------------------------ level
def open_copy():
    """L_Range2 = fresh copy of L_Range. L_Range itself is only read."""
    if not eal.does_asset_exist(OLD_LEVEL):
        raise RuntimeError("[pg2] L_Range is missing: run ./tools/pg.sh open once first")
    les.load_level(OLD_LEVEL)
    if eal.does_asset_exist(NEW_LEVEL) and not eal.delete_asset(NEW_LEVEL):
        raise RuntimeError("[pg2] could not replace the old L_Range2: close it in the editor and run again")
    if not les.new_level_from_template(NEW_LEVEL, OLD_LEVEL):
        raise RuntimeError("[pg2] could not copy L_Range to L_Range2")


def by_label():
    return {a.get_actor_label(): a for a in eas.get_all_level_actors()}


def label(a, name, folder="Range2"):
    a.set_actor_label(name)
    a.set_folder_path(folder)
    a.set_editor_property("tags", [unreal.Name(TAG), unreal.Name(f"PG_{name}")])
    return a


def spawn(asset_or_class, name, loc=(0, 0, 0), rot=(0, 0, 0)):
    v, r = unreal.Vector(*loc), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1])
    f = eas.spawn_actor_from_object if isinstance(asset_or_class, unreal.Object) and not isinstance(asset_or_class, unreal.Class) \
        else eas.spawn_actor_from_class
    a = f(asset_or_class, v, r)
    if a is None:
        raise RuntimeError(f"[pg2] could not spawn {name}")
    return label(a, name)


def replace_block(actors, old, mesh, mat):
    """Put the cast mesh exactly over the block that is there; the old invisible block keeps colliding."""
    skin = actors.get(f"{old}_Skin")
    if not skin:
        problem(f"{old}_Skin not found, that block keeps its old look")
        return
    origin, extent = skin.get_actor_bounds(False)
    b = mesh.get_bounds()
    size, want = b.box_extent, extent
    yaw = 0.0
    if (size.x - size.y) * (want.x - want.y) < 0:             # the importer turned the axes
        yaw, size = 90.0, unreal.Vector(size.y, size.x, size.z)
    for axis in "xyz":
        a, w = getattr(size, axis), getattr(want, axis)
        if abs(a - w) > 0.05 * w:
            problem(f"{old}: size on {axis} is {2 * a:.0f} cm, expected {2 * w:.0f} cm")
    a = spawn(mesh, f"PG2_{old}", (origin.x, origin.y, origin.z - extent.z), (0, yaw, 0))
    c = a.static_mesh_component
    c.set_material(0, mat)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    eas.destroy_actor(skin)


def horizon(mesh, mats):
    a = spawn(mesh, "PG2_Horizon")
    c = a.static_mesh_component
    names = [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")]
    for i, (key, mat) in enumerate(mats.items()):
        hit = [k for k, n in enumerate(names) if key.lower() in n.lower()]
        if not hit:
            problem(f"horizon slot {key} not found in {names}, using slot {i}")
        c.set_material(hit[0] if hit else i, mat)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)   # shots must not hit the sky
    put(c, cast_shadow=False, affect_distance_field_lighting=False, affect_dynamic_indirect_lighting=False)
    r = mesh.get_bounds().box_extent
    if not 1.0e6 < max(r.x, r.y) < 1.2e6:
        problem(f"horizon radius is {max(r.x, r.y) / 100:.0f} m, expected 11000 m")


def light_level(actors):
    for name, a in actors.items():
        if name.startswith("Mountain_") or name in ("SkyAtmosphere", "HeightFog"):
            eas.destroy_actor(a)

    sun = actors.get("Sun") or spawn(unreal.DirectionalLight, "Sun")
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=P["sun_pitch"], yaw=P["sun_yaw"]), False)
    c = sun.get_component_by_class(unreal.DirectionalLightComponent)
    c.set_intensity(P["sun_lux"])
    c.set_light_color(unreal.LinearColor(*P["sun_color"], 1.0), True)
    put(c, atmosphere_sun_light=False, light_source_angle=0.55, dynamic_shadow_distance_movable_light=7000.0,
        dynamic_shadow_cascades=3, cascade_distribution_exponent=2.5, contact_shadow_length=0.02)

    sky = actors.get("SkyLight") or spawn(unreal.SkyLight, "SkyLight", (0, 0, 500))
    c = sky.get_component_by_class(unreal.SkyLightComponent)
    k, tint = P["skylight_intensity"], P["skylight_color"]
    # One picture of the dome instead of a new one every frame. Light from below is sunlit concrete;
    # it is divided by the tint because the tint multiplies everything.
    low = [min(v / (k * t), 4.0) for v, t in zip(P["ground_radiance"], tint)]
    put(c, real_time_capture=False, source_type=unreal.SkyLightSourceType.SLS_CAPTURED_SCENE,
        lower_hemisphere_is_black=True, lower_hemisphere_color=unreal.LinearColor(*low, 1.0))
    c.set_intensity(k)
    c.set_light_color(unreal.LinearColor(*tint, 1.0))
    c.recapture_sky()

    ppv = spawn(unreal.PostProcessVolume, "PG2_Post")
    put(ppv, unbound=True, priority=100.0)
    s = ppv.get_editor_property("settings")
    for k, v in dict(
            auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,
            auto_exposure_apply_physical_camera_exposure=False,
            auto_exposure_bias=float(P["exposure_bias"]),
            local_exposure_highlight_contrast_scale=1.0, local_exposure_shadow_contrast_scale=1.0,
            bloom_intensity=0.25, motion_blur_amount=0.25, vignette_intensity=0.15, film_grain_intensity=0.0,
            # The M1 has one sun, one flat floor and a few boxes: Lumen has almost nothing to add.
            dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.NONE,
            reflection_method=unreal.ReflectionMethod.NONE,
            ambient_occlusion_intensity=0.6, ambient_occlusion_radius=60.0).items():
        put(s, **{f"override_{k}": True, k: v})
    ppv.set_editor_property("settings", s)


CAMERAS = {   # fixed views for the pictures: location cm, (pitch, yaw), field of view
    "reference": ((-330, -40, 175), (-4, 8), 75),
    "block": ((240, 190, 150), (-14, 30), 75),
    "edge": ((370, 200, 135), (-22, 32), 75),
    "wall": ((120, -300, 140), (-15, 0), 75),
    "horizon": ((0, 0, 170), (0, 20), 75),
    "horizon_left": ((0, 0, 170), (0, -80), 75),
    "ground": ((-150, 60, 120), (-35, 20), 75),
    "calibrate": ((-3000, 0, 170), (0, 180), 75),
    "follow": ((-400, 0, 200), (0, 0), 50),
}


def main():
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if ues.get_game_world() is not None:
        raise RuntimeError("[pg2] stop Play first (Esc), then run this again")
    tex = lambda n, k: texture(n, k)
    m_ground = material("M_PG2_Ground", ground_graph(tex("T_PG2_Ground_D", "color"), tex("T_PG2_Ground_N", "normal"),
                                                     tex("T_PG2_Macro", "masks")))
    m_block, m_wall = (material(f"M_PG2_{n}", cast_graph(tex(f"T_PG2_{n}_D", "color"), tex(f"T_PG2_{n}_N", "normal")))
                       for n in ("VaultBlock", "VaultWall"))
    hor, rid = P["sky_horizon"], P["ridge"]
    m_sky = material("M_PG2_Sky", sky_graph)
    m_near = material("M_PG2_HillsNear", flat_graph(rid))
    m_far = material("M_PG2_HillsFar", flat_graph([0.45 * r + 0.55 * h for r, h in zip(rid, hor)]))
    meshes = {n: static_mesh(f"SM_PG2_{n}") for n in ("VaultBlock", "VaultWall", "Horizon")}

    waves = {}
    for f in (lambda: waves.update(sounds()), compatible_pistol_poses):
        try:                                      # neither may stop the range from being built
            f()
        except Exception as exc:
            problem(f"sounds or poses: {exc}")

    open_copy()
    actors = by_label()
    ground = actors.get("Ground_Concrete")
    if ground:
        ground.static_mesh_component.set_material(0, m_ground)
    else:
        problem("Ground_Concrete not found, the ground keeps its old look")
    replace_block(actors, "VaultBlock", meshes["VaultBlock"], m_block)
    replace_block(actors, "VaultWall", meshes["VaultWall"], m_wall)
    horizon(meshes["Horizon"], {"Sky": m_sky, "HillsNear": m_near, "HillsFar": m_far})
    light_level(actors)
    for name, (loc, (pitch, yaw), fov) in CAMERAS.items():
        cam = spawn(unreal.CameraActor, f"PG2Cam_{name}", loc, (pitch, yaw, 0))
        put(cam.get_editor_property("camera_component"), field_of_view=float(fov), constrain_aspect_ratio=False)
    wind = waves.get("S_Wind_Field_Loop")
    if wind:
        a = spawn(unreal.AmbientSound, "PG2_Wind")
        c = a.get_editor_property("audio_component")
        c.set_sound(wind)
        put(c, volume_multiplier=0.35, allow_spatialization=False, auto_activate=True)
    les.save_current_level()
    log(f"{NEW_LEVEL} built, {len(PROBLEMS)} problem(s)")
    return PROBLEMS


if __name__ == "__main__":
    main()
