"""
Build the L_Range blockout level (milestone 2) inside the Unreal Editor.

Run in the editor: Tools > Execute Python Script... > pick this file.
Re-running is safe: it deletes the actors it created before and rebuilds them.

Layout (player spawns at the origin looking down +X):
  - concrete ground plane, 20 km so its edge sits beyond the horizon
  - cast-concrete vault block (1.0 m tall, 2.5 m long, 1.2 m deep) ahead-right of spawn
  - paper silhouette targets on wooden 2x4 stands at 7, 15 and 25 m
  - steel plates on posts at 15 and 25 m
  - late-morning sun, sky atmosphere, real-time sky light, height fog for horizon haze
  - low distant "mountain" silhouettes that the fog turns into haze

Materials are flat blockout materials. Megascans/Fab concrete replaces them later.
"""

import unreal

LEVEL_PATH = "/Game/Playground/Maps/L_Range"
MAT_DIR = "/Game/Playground/Materials/Blockout"
TAG = "PG_Generated"

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def _in_play_mode():
    if hasattr(les, "is_in_play_in_editor"):
        return les.is_in_play_in_editor()
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    return ues.get_game_world() is not None


if _in_play_mode():
    # Editor scripting cannot load levels or spawn actors while Play (PIE) is running.
    raise RuntimeError("[build_range] Stop Play first (Esc or the Stop button), then run this script again.")

CUBE = eal.load_asset("/Engine/BasicShapes/Cube")          # 100 uu, centred pivot
PLANE = eal.load_asset("/Engine/BasicShapes/Plane")        # 100x100 uu
CYLINDER = eal.load_asset("/Engine/BasicShapes/Cylinder")  # 100 uu tall, centred pivot
CONE = eal.load_asset("/Engine/BasicShapes/Cone")


# ---------------------------------------------------------------- materials
def blockout_material(name, color, roughness, metallic=0.0):
    path = f"{MAT_DIR}/{name}"
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    mat = asset_tools.create_asset(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    base = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -400, -100)
    base.set_editor_property("constant", unreal.LinearColor(*color, 1.0))
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 100)
    rough.set_editor_property("r", roughness)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
    metal.set_editor_property("r", metallic)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    eal.save_asset(path)
    return mat


M_GROUND = blockout_material("M_Concrete_Ground", (0.30, 0.29, 0.27), 0.85)
M_BLOCK = blockout_material("M_Concrete_Block", (0.42, 0.41, 0.38), 0.80)
M_WOOD = blockout_material("M_Wood_2x4", (0.55, 0.40, 0.22), 0.70)
M_CARD = blockout_material("M_Cardboard", (0.50, 0.38, 0.24), 0.90)
M_PAPER = blockout_material("M_Paper_Target", (0.80, 0.78, 0.72), 0.90)
M_STEEL = blockout_material("M_Steel_Plate", (0.18, 0.18, 0.18), 0.45, metallic=1.0)
M_MOUNTAIN = blockout_material("M_Mountain", (0.20, 0.22, 0.24), 0.95)


# ---------------------------------------------------------------- helpers
def tag(actor, label, folder):
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    return actor


def mesh(asset, label, folder, loc, scale, mat, rot=(0.0, 0.0, 0.0)):
    """Spawn a static mesh actor. loc in cm, scale in BasicShape units (1.0 = 1 m), rot = (pitch, yaw, roll)."""
    a = eas.spawn_actor_from_object(asset, unreal.Vector(*loc), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
    if a is None:
        raise RuntimeError(f"[build_range] could not spawn {label}: check the Output Log for the reason above")
    a.set_actor_scale3d(unreal.Vector(*scale))
    a.static_mesh_component.set_material(0, mat)
    return tag(a, label, folder)


def find_traversable_block_class():
    """GASP only vaults/mantles over actors set up for traversal. Find its level block blueprint."""
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    found = []
    for data in ar.get_assets_by_path("/Game", recursive=True):
        name = str(data.asset_name)
        if "Traversable" in name and str(data.asset_class_path.asset_name) == "Blueprint":
            found.append(str(data.package_name))
    found.sort(key=lambda p: (0 if "LevelBlock" in p else 1, len(p)))
    for pkg in found:
        cls = eal.load_blueprint_class(pkg)
        if cls:
            unreal.log(f"[build_range] vault block uses {pkg}")
            return cls
    unreal.log_warning("[build_range] no traversable blueprint found: the vault block is a plain cube and GASP will not vault it")
    return None


# ---------------------------------------------------------------- level
if eal.does_asset_exist(LEVEL_PATH):
    les.load_level(LEVEL_PATH)
else:
    les.new_level(LEVEL_PATH)

for actor in eas.get_all_level_actors():
    if actor.actor_has_tag(TAG):
        eas.destroy_actor(actor)

# Ground: 20 km so the edge is past the horizon from eye height.
mesh(PLANE, "Ground_Concrete", "Range", (0, 0, 0), (20000.0, 20000.0, 1.0), M_GROUND)

# Player start at the origin, facing +X.
tag(eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 100), unreal.Rotator(0, 0, 0)),
    "PlayerStart", "Range")

# Vault block: 1.2 m deep (X), 2.5 m long (Y), 1.0 m tall.
BLOCK_SCALE = (1.2, 2.5, 1.0)
block_cls = find_traversable_block_class()
if block_cls:
    # GASP level blocks have their pivot on the bottom face, so they sit at z = 0.
    blk = eas.spawn_actor_from_class(block_cls, unreal.Vector(450.0, 250.0, 0.0), unreal.Rotator(0, 0, 0))
    blk.set_actor_scale3d(unreal.Vector(*BLOCK_SCALE))
    tag(blk, "VaultBlock", "Range")
else:
    # Engine cube: centred pivot, so lift it by half its height.
    mesh(CUBE, "VaultBlock", "Range", (450.0, 250.0, 50.0), BLOCK_SCALE, M_BLOCK)


def paper_target(dist_m, y_cm):
    """Silhouette on cardboard backer, held by two 2x4 uprights with feet. Faces the shooter (-X)."""
    x = dist_m * 100.0
    f = f"Range/Targets/Paper_{dist_m}m"
    for side, dy in (("L", -25.0), ("R", 25.0)):
        mesh(CUBE, f"Upright_{side}", f, (x, y_cm + dy, 80.0), (0.038, 0.089, 1.60), M_WOOD)
        mesh(CUBE, f"Foot_{side}", f, (x, y_cm + dy, 4.5), (0.60, 0.038, 0.089), M_WOOD)
    mesh(CUBE, "Backer", f, (x - 3.0, y_cm, 120.0), (0.01, 0.46, 0.76), M_CARD)
    mesh(CUBE, "Paper", f, (x - 3.6, y_cm, 120.0), (0.002, 0.43, 0.72), M_PAPER)


def steel_plate(dist_m, y_cm):
    x = dist_m * 100.0
    f = f"Range/Targets/Steel_{dist_m}m"
    mesh(CUBE, "Post", f, (x, y_cm, 50.0), (0.05, 0.05, 1.0), M_STEEL)
    # Cylinder axis turned to X so the 30 cm disc faces the shooter.
    mesh(CYLINDER, "Plate", f, (x - 4.0, y_cm, 115.0), (0.30, 0.30, 0.012), M_STEEL, rot=(90.0, 0.0, 0.0))


for d, y in ((7, 0.0), (15, -150.0), (25, 100.0)):
    paper_target(d, y)
for d, y in ((15, 250.0), (25, -300.0)):
    steel_plate(d, y)

# Distant low mountains 8-9.5 km out (inside the 10 km ground radius); the height fog
# washes them out to a hazy blue-grey. Tuple: (x m, y m, width m, height m).
for i, (x, y, w, h) in enumerate(((9000, -4000, 4000, 300), (9500, 2500, 5500, 450),
                                  (8800, 9000, 3500, 250), (9200, -11000, 5000, 350))):
    mesh(CONE, f"Mountain_{i}", "Environment/Mountains",
         (x * 100.0, y * 100.0, h * 50.0), (w, w * 0.6, h), M_MOUNTAIN)

# ---------------------------------------------------------------- lighting
sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1000),
                                 unreal.Rotator(roll=0.0, pitch=-42.0, yaw=-35.0))  # late morning, from behind-left
sun_c = sun.get_component_by_class(unreal.DirectionalLightComponent)
sun_c.set_editor_property("atmosphere_sun_light", True)
sun_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
tag(sun, "Sun", "Lighting")

tag(eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)), "SkyAtmosphere", "Lighting")

sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
sky_c = sky.get_component_by_class(unreal.SkyLightComponent)
sky_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
sky_c.set_editor_property("real_time_capture", True)
tag(sky, "SkyLight", "Lighting")

fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
fog_c = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
fog_c.set_editor_property("fog_density", 0.02)
fog_c.set_editor_property("fog_height_falloff", 0.2)
fog_c.set_editor_property("start_distance", 3000.0)
fog_c.set_editor_property("enable_volumetric_fog", False)  # too heavy for the M1
tag(fog, "HeightFog", "Lighting")

# ---------------------------------------------------------------- game mode
# Use the GASP sandbox game mode so Play spawns the motion-matched character here too.
def find_blueprint_class(asset_name):
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in ar.get_assets_by_path("/Game", recursive=True):
        if str(data.asset_name) == asset_name and str(data.asset_class_path.asset_name) == "Blueprint":
            return eal.load_blueprint_class(str(data.package_name))
    return None


gm_cls = find_blueprint_class("GM_Sandbox")
if gm_cls:
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", gm_cls)
    unreal.log("[build_range] game mode override: GM_Sandbox")
else:
    unreal.log_warning("[build_range] GM_Sandbox not found: Play will use the project default game mode")

les.save_current_level()
unreal.log(f"[build_range] {LEVEL_PATH} built and saved")
