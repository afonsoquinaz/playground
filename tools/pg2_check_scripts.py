#!/usr/bin/env python3
"""
Runs the Unreal scripts of the second look WITHOUT Unreal, on a stand-in `unreal` module that only
knows the names printed in Epic's Python API pages for 5.6 (tools/pg2_unreal56_names.json).
It catches wrong names, wrong flow and Python mistakes. It cannot show how anything looks or whether
the engine accepts a value: that still needs the Mac.

    python3 tools/pg2_check_scripts.py
    python3 tools/pg2_check_scripts.py --names <folder with saved API pages>    rebuild the name list
"""
import html
import json
import os
import re
import sys
import tempfile
import time
import types

sys.dont_write_bytecode = True

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES_FILE = os.path.join(REPO, "tools", "pg2_unreal56_names.json")
WRONG = []


def names_from_pages(folder):
    out = {}
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".html"):
            continue
        t = html.unescape(re.sub(r"<[^>]+>", "", open(os.path.join(folder, f), errors="ignore").read()))
        t = t[t.find("class unreal."):]
        bases = re.search(r"Bases:\s*([\w.]+)", t)
        n = set(re.findall(r"^\s*(?:classmethod |static |property )?([A-Za-z_]\w*)(?=\s*[(:=]| \u2192|\u00b6)", t, re.M))
        out[f[:-5]] = {"base": bases.group(1).split(".")[-1] if bases else None, "names": sorted(n)}
    return out


if "--names" in sys.argv:
    data = names_from_pages(sys.argv[-1])
    json.dump(data, open(NAMES_FILE, "w"), separators=(",", ":"))
    print(len(data), "classes")
    sys.exit()

DOC = json.load(open(NAMES_FILE))
LEVEL = {}                                                  # label -> actor in the pretend level
ASSETS = set()


CORE = {"get_name", "get_class", "get_path_name", "get_editor_property", "set_editor_property"}   # every object has these


def known(cls, name):
    if name in CORE:
        return True
    while cls in DOC:
        if name in DOC[cls]["names"]:
            return True
        cls = DOC[cls]["base"]
    return cls is not None and cls not in DOC and cls not in ("_ObjectBase", "Object", "StructBase", "EnumBase", "_WrapperBase", None)


def check(cls, name, how):
    if cls not in DOC:
        return
    if not known(cls, name):
        WRONG.append(f"{cls} has no {how} '{name}' in the 5.6 pages")


class Vec:
    def __init__(self, x=0.0, y=0.0, z=0.0, **k):
        self.x, self.y, self.z = x, y, z


class Thing:
    """Stands for any Unreal object of class `_c`. Unknown behaviour gives back another Thing."""
    def __init__(self, c="?", **k):
        self.__dict__.update(_c=c, _p=dict(k), _label="", _loc=Vec())

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        check(self._c, name, "member")
        return REAL.get(name, lambda s: (lambda *a, **k: Thing("?")))(self)

    def set_editor_property(self, k, v):
        check(self._c, k, "editor property")
        self._p[k] = v

    def get_editor_property(self, k):
        check(self._c, k, "editor property")
        return self._p.get(k, DEFAULT.get(k, lambda: Thing("?"))())


SIZE = {"VaultBlock": (60, 125, 50), "VaultWall": (17.5, 150, 45), "Horizon": (1100000, 1100000, 550000)}


def size_of(t):
    for k, v in SIZE.items():
        if k in t._p.get("name", "") + t._label:
            return Vec(*v)
    return Vec(50, 50, 50)


DEFAULT = {
    "static_materials": lambda: [Thing("StaticMaterial", material_slot_name=n) for n in ("Sky", "HillsNear", "HillsFar")],
    "camera_component": lambda: Thing("CameraComponent"), "settings": lambda: Thing("PostProcessSettings"),
    "nanite_settings": lambda: Thing("MeshNaniteSettings"), "imported_object_paths": lambda: [], "intensity": lambda: 0.0,
    "mesh": lambda: Thing("SkeletalMeshComponent"), "audio_component": lambda: Thing("AudioComponent"),
    "compatible_skeletons": lambda: [], "skeleton": lambda: Thing("Skeleton"),
}
REAL = {
    "get_path_name": lambda s: lambda: "/Game/Characters/UEFN_Mannequin/Meshes/SK_UEFN_Mannequin.SK_UEFN_Mannequin",
    # member name -> function(self) giving the value or the method
    "get_name": lambda s: lambda: s._label or s._c, "get_actor_label": lambda s: lambda: s._label,
    "set_actor_label": lambda s: lambda n: (LEVEL.pop(s._label, None), s.__dict__.update(_label=n), LEVEL.__setitem__(n, s)),
    "static_mesh_component": lambda s: Thing("StaticMeshComponent"),
    "get_component_by_class": lambda s: lambda c: Thing(c.__name__),
    "get_components_by_class": lambda s: lambda c: [Thing("PointLightComponent", name="flash")],
    "get_actor_bounds": lambda s: lambda only: (Vec(500, 370, size_of(s).z), size_of(s)),
    "get_bounds": lambda s: lambda: types.SimpleNamespace(origin=Vec(), box_extent=size_of(s)),
    "get_actor_location": lambda s: lambda: s._loc, "get_world_location": lambda s: lambda: Vec(),
    "get_socket_location": lambda s: lambda b: Vec(len(b), 3, 120), "get_actor_forward_vector": lambda s: lambda: Vec(1, 0, 0),
    "get_actor_right_vector": lambda s: lambda: Vec(0, 1, 0), "is_visible": lambda s: lambda: False,
    "get_control_rotation": lambda s: lambda: types.SimpleNamespace(get_forward_vector=lambda: Vec(1, 0, 0)),
    "actor_has_tag": lambda s: lambda t: True, "get_class": lambda s: lambda: types.SimpleNamespace(get_name=lambda: s._c),
}


def make_module(tmp, game):
    u = types.ModuleType("unreal")

    def cls(name):
        class C(Thing):
            def __init__(self, *a, **k):
                Thing.__init__(self, name, **k)
        C.__name__ = name
        return C
    cache = {}

    def module_getattr(name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name in cache:
            return cache[name]
        d = DOC.get(name)
        if d and d["base"] == "EnumBase":
            c = type(name, (), {k: f"{name}.{k}" for k in d["names"]})
        else:
            c = cls(name)
            if d:
                meta = type("M", (type,), {"__getattr__": lambda k, n: static(name, n)})
                c = meta(name, (c,), {})
        cache[name] = c
        return c

    def static(c, n):
        if n.startswith("__"):
            raise AttributeError(n)
        check(c, n, "function")
        return STATIC.get((c, n), lambda *a, **k: Thing("?"))
    u.__getattr__ = module_getattr
    u.log = lambda m: None
    u.log_warning = lambda m: print("   warning:", m)
    u.Vector, u.Object, u.Class = Vec, Thing, type("Class", (), {})
    u.ObjectIterator = lambda c: []
    u.LinearColor = lambda *a, **k: a
    u.Name = str
    u.load_asset = lambda p: Thing("InputAction")
    subs = {"EditorActorSubsystem": dict(
                get_all_level_actors=lambda: list(LEVEL.values()), destroy_actor=lambda a: LEVEL.pop(a._label, None),
                spawn_actor_from_class=lambda c, v, r: actor(c.__name__, v), spawn_actor_from_object=lambda o, v, r: actor("StaticMeshActor", v)),
            "LevelEditorSubsystem": dict(load_level=lambda p: True, save_current_level=lambda: True,
                new_level_from_template=lambda n, o: bool(ASSETS.add(n)) or True,
                editor_request_begin_play=lambda: game.update(on=True), editor_request_end_play=lambda: game.update(on=False)),
            "StaticMeshEditorSubsystem": dict(set_nanite_settings=lambda m, n: None),
            "UnrealEditorSubsystem": dict(get_game_world=lambda: Thing("World") if game["on"] else None)}

    def actor(c, v):
        a = Thing(c)
        a._loc.x, a._loc.y, a._loc.z = v.x, v.y, v.z
        return a

    def subsystem(c):
        for n in subs[c.__name__]:
            check(c.__name__, n, "function")
        return types.SimpleNamespace(**subs[c.__name__])
    u.get_editor_subsystem = subsystem
    ticks = []
    u.register_slate_post_tick_callback = lambda f: ticks.append(f) or 1
    u.unregister_slate_post_tick_callback = lambda h: ticks.clear()

    def imported(tasks):
        for t in tasks:
            p = t._p
            assert os.path.exists(p["filename"]), p["filename"]
            ASSETS.add(f"{p['destination_path']}/{p['destination_name']}")

    def load(p):
        kind = "StaticMesh" if "/SM_" in p else "SoundWave" if "/S_" in p else "Skeleton" if "/SK_" in p else "AnimSequence" if "/MF_" in p else "Texture2D" if "/T_" in p else "Material"
        if p not in ASSETS:
            return None
        t = cache_get(kind)(name=p.split("/")[-1])
        return t
    cache_get = module_getattr
    metas = {}

    def expression(mat, c, *a):
        return Thing(c.__name__)
    pc, char = Thing("PlayerController"), Thing("Character")
    STATIC = {
        ("EditorAssetLibrary", "does_asset_exist"): lambda p: p in ASSETS, ("EditorAssetLibrary", "load_asset"): load,
        ("EditorAssetLibrary", "does_directory_exist"): lambda p: any(a.startswith(p + "/") for a in ASSETS),
        ("EditorAssetLibrary", "list_assets"): lambda p, recursive=True: [a for a in ASSETS if a.startswith(p + "/")],
        ("EditorAssetLibrary", "get_metadata_tag"): lambda a, t: metas.get((a._p.get("name"), t), ""),
        ("EditorAssetLibrary", "set_metadata_tag"): lambda a, t, v: metas.update({(a._p.get("name"), t): v}),
        ("EditorAssetLibrary", "delete_asset"): lambda p: ASSETS.discard(p) or True,
        ("AssetToolsHelpers", "get_asset_tools"): lambda: types.SimpleNamespace(
            import_asset_tasks=imported,
            create_asset=lambda n, d, c, f: ASSETS.add(f"{d}/{n}") or cache_get("Material")(name=n)),
        ("MaterialEditingLibrary", "create_material_expression"): expression,
        ("MaterialEditingLibrary", "connect_material_expressions"): lambda *a: True,
        ("MaterialEditingLibrary", "connect_material_property"): lambda *a: True,
        ("Paths", "convert_relative_path_to_full"): lambda p: p, ("Paths", "project_saved_dir"): lambda: tmp,
        ("Paths", "project_dir"): lambda: tmp, ("Paths", "project_content_dir"): lambda: tmp,
        ("GameplayStatics", "get_player_character"): lambda w, i: char, ("GameplayStatics", "get_player_controller"): lambda w, i: pc,
        ("GameplayStatics", "get_all_actors_with_tag"): lambda w, t: [a for n, a in LEVEL.items() if f"PG_{n}" == str(t)],
        ("GameplayStatics", "get_all_actors_of_class"): lambda w, c: [a for a in LEVEL.values() if a._c == c.__name__],
        ("AssetRegistryHelpers", "get_asset_registry"): lambda: types.SimpleNamespace(get_assets_by_path=lambda p, recursive=True: []),
        ("WidgetLayoutLibrary", "get_viewport_size"): lambda w: Vec(1600, 900),
        ("SystemLibrary", "get_console_variable_float_value"): lambda n: 1.0, ("SystemLibrary", "get_engine_version"): lambda: "stand-in",
        ("SystemLibrary", "execute_console_command"): lambda w, c: (
            os.makedirs(tmp + "/Screenshots", exist_ok=True),
            open(f"{tmp}/Screenshots/{time.time_ns()}.png", "w").write(c)) if c.startswith("HighResShot") else None,
        ("SystemLibrary", "quit_editor"): lambda: game.update(quit=True),
    }
    return u, ticks


def main():
    tmp = tempfile.mkdtemp()
    game = {"on": False, "quit": False}
    u, ticks = make_module(tmp, game)
    sys.modules["unreal"] = u
    sys.path.insert(0, os.path.join(REPO, "unreal_scripts"))
    # Every wait in the test runs on a clock that is 200 times too fast.
    real = time.perf_counter
    time.perf_counter = lambda: real() * 200
    os.environ["PG2_WARMUP"] = "1"
    ASSETS.update(("/Game/Playground/Maps/L_Range", "/Game/Characters/UEFN_Mannequin/Meshes/SK_UEFN_Mannequin",
                   "/Game/Characters/Mannequins/Anims/Pistol/MF_Pistol_Idle_ADS"))
    for n in ("Ground_Concrete", "VaultBlock_Skin", "VaultWall_Skin", "Mountain_0", "SkyAtmosphere", "HeightFog", "Sun", "SkyLight"):
        a = Thing("StaticMeshActor")
        a._label = n
        LEVEL[n] = a
    folder = os.path.join(tmp, "Characters/UEFN_Mannequin/Meshes")
    os.makedirs(folder)
    open(os.path.join(folder, "SK_UEFN_Mannequin.uasset"), "w").write("original")
    import pg2_look
    pg2_look.EXPOSURE_FILE = os.path.join(tmp, "exposure.json")
    import pg2_look_test as test
    sky, ground = pg2_look.P["targets_srgb"]["sky_mid"], pg2_look.P["targets_srgb"]["ground_near"]
    test.pixels = lambda png: [[tuple(sky if y < 54 else ground)] * 40 for y in range(108)]
    test.main()
    assert not [n for n in LEVEL if n.startswith("Mountain") or n in ("SkyAtmosphere", "HeightFog") or n.endswith("_Skin")], LEVEL.keys()
    print("level:", ", ".join(sorted(LEVEL)))
    end = time.time() + 50
    while not game["quit"] and time.time() < end:
        for f in list(ticks):
            f(0.0)
    print(open(os.path.join(tmp, "pg2_test", "report.md")).read())
    for w in sorted(set(WRONG)):
        print("WRONG NAME:", w)
    for p in test.R["problems"]:
        print("PROBLEM:", p)
    bad = bool(WRONG) or bool(test.R["problems"]) or not game["quit"] or not os.path.exists(os.path.join(tmp, "pg2_test", "DONE"))
    print("RESULT:", "FAILED" if bad else "names and flow are fine; the look itself is NOT TESTED")
    return bad


if __name__ == "__main__":
    sys.exit(main())
