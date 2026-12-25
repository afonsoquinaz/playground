"""
Plays L_Range2 by itself, photographs every claim and measures it.   NOT TESTED in Unreal.

Started by tools/pg2.sh test. Writes Saved/pg2_test/: shots/*.png, report.md, report.json, DONE.

Why it does not reuse auto_test.py's numbers:
  - frame times there came from the Slate tick, which Unreal cuts off at 125 ms; here they come
    from the clock (time.perf_counter);
  - a HighResShot holds the world still while it draws extra frames, so a gun flash that lasts one
    frame fills the whole picture (that is the white ground in the old 02_pie_sprinting.jpg). Here
    the flash is photographed on purpose in one picture and must be gone in all others.
"""
import glob
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
import traceback

import unreal

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import pg2_look  # noqa: E402

SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
OUT = os.path.join(SAVED, "pg2_test")
SHOTS = os.path.join(OUT, "shots")
GS, SL = unreal.GameplayStatics, unreal.SystemLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
P = pg2_look.P
now = time.perf_counter
T0 = now()
R = {"started": time.strftime("%Y-%m-%d %H:%M"), "claims": [], "problems": [], "frame_ms": {}, "facts": {}, "shots": []}
FRAMES = {"bucket": None, "last": None}


def step(m):
    unreal.log(f"[pg2] {m}")
    with open(os.path.join(OUT, "progress.txt"), "a") as f:
        f.write(f"{now() - T0:7.1f}s  {m}\n")


def problem(m):
    R["problems"].append(m.strip().splitlines()[-1])
    step(f"PROBLEM {m}")


def claim(name, ok, detail):
    """ok: True, False or None (could not be measured)."""
    R["claims"].append([name, {True: "PASS", False: "FAIL", None: "NOT MEASURED"}[ok], detail])
    step(f"{R['claims'][-1][1]} {name}: {detail}")


def wait(s):
    end = now() + s
    while now() < end:
        yield


# ------------------------------------------------------------------ pictures
def read_bmp(path):
    with open(path, "rb") as f:
        b = f.read()
    off, = struct.unpack_from("<I", b, 10)
    w, h, _, bits = struct.unpack_from("<iiHH", b, 18)
    n, stride = bits // 8, (w * bits // 8 + 3) // 4 * 4
    rows = []
    for y in range(abs(h)):
        o = off + (y if h < 0 else abs(h) - 1 - y) * stride
        rows.append([(b[o + x * n + 2], b[o + x * n + 1], b[o + x * n]) for x in range(w)])
    return rows                                            # rows[y][x] = (r, g, b), top row first


def pixels(png):
    bmp = os.path.join(OUT, "small.bmp")
    subprocess.run(["sips", "-Z", "960", "-s", "format", "bmp", png, "--out", bmp], check=True, capture_output=True)
    return read_bmp(bmp)


def patch(img, x0, y0, x1, y1):
    """Median colour of a part of the picture, in fractions of its size."""
    h, w = len(img), len(img[0])
    px = [img[y][x] for y in range(int(y0 * h), max(int(y1 * h), int(y0 * h) + 1))
          for x in range(int(x0 * w), max(int(x1 * w), int(x0 * w) + 1))]
    return [sorted(p[i] for p in px)[len(px) // 2] for i in range(3)]


def white_share(img):
    return sum(1 for r in img for p in r if min(p) >= 250) / (len(img) * len(img[0]))


def horizon_band(img):
    """(darkest row just above the horizon, sky a little higher). The camera is level: horizon = middle row."""
    def light(y):
        c = patch(img, 0.02, y, 0.15, y + 0.001)
        return 0.21 * c[0] + 0.72 * c[1] + 0.07 * c[2]
    return min(light(0.445 + 0.005 * k) for k in range(11)), light(0.38)


def _pngs():
    return set(glob.glob(os.path.join(SAVED, "Screenshots", "**", "*.png"), recursive=True))


def shot(name):
    """Takes a picture of whatever the player sees. Gives back its path or None."""
    b, FRAMES["bucket"] = FRAMES["bucket"], None
    before = _pngs()
    SL.execute_console_command(ues.get_game_world(), "HighResShot 1920x1080")
    path, end = None, now() + 15
    while now() < end and not path:
        yield
        new = _pngs() - before
        if new:
            size, src = -1, sorted(new)[-1]
            while os.path.getsize(src) != size:            # until the file stops growing
                size = os.path.getsize(src)
                yield from wait(0.4)
            path = os.path.join(SHOTS, f"{len(R['shots']) + 1:02d}_{name}.png")
            shutil.move(src, path)
            R["shots"].append(os.path.basename(path))
    if not path:
        problem(f"picture {name}: no file after 15 s")
    FRAMES["bucket"], FRAMES["last"] = b, None
    return path


# ------------------------------------------------------------------ the running game
class G:
    world = pc = char = mesh = input = light = pistol = None
    actions = {}
    calls = {}


def tagged(name):
    a = GS.get_all_actors_with_tag(G.world, f"PG_PG2Cam_{name}")
    return a[0] if a else None


def look_from(name):
    cam = tagged(name)
    if not cam:
        problem(f"camera {name} missing")
        return False
    G.pc.set_view_target_with_blend(cam, 0.0)
    return True


def look_player():
    G.pc.set_view_target_with_blend(G.char, 0.0)


def bone(name):
    v = G.mesh.get_socket_location(name)
    return v.x, v.y, v.z


def follow(offset, target_bone, fov=40.0):
    """Puts the follow camera at offset (forward, right, up in cm, seen from the body) looking at a bone."""
    cam = tagged("follow")
    if not cam:
        problem("camera follow missing")
        return
    f, r = G.char.get_actor_forward_vector(), G.char.get_actor_right_vector()
    t = bone(target_bone)
    p = [t[i] + (f.x, f.y, f.z)[i] * offset[0] + (r.x, r.y, r.z)[i] * offset[1] for i in range(3)]
    p[2] += offset[2]
    d = [t[i] - p[i] for i in range(3)]
    rot = unreal.Rotator(roll=0.0, pitch=math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))),
                         yaw=math.degrees(math.atan2(d[1], d[0])))
    cam.set_actor_location_and_rotation(unreal.Vector(*p), rot, False, True)
    cam.get_editor_property("camera_component").set_editor_property("field_of_view", float(fov))
    G.pc.set_view_target_with_blend(cam, 0.0)


def find_input():
    for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem):
        if "Default__" not in o.get_path_name():
            G.input = o
    names = {}
    for d in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game", recursive=True):
        if str(d.asset_class_path.asset_name) == "InputAction":
            names[str(d.asset_name).lower()] = str(d.package_name)
    for key in ("move", "jump", "sprint", "crouch", "aim", "fire", "reload"):
        hit = sorted((n for n in names if key in n and "world" not in n), key=len)
        G.actions[key] = unreal.load_asset(names[hit[0]]) if hit else None
    R["facts"]["input_actions"] = {k: (v.get_name() if v else None) for k, v in G.actions.items()}


def press(key, x=1.0, y=0.0):
    if not (G.input and G.actions.get(key)):
        return False
    G.input.inject_input_vector_for_action(G.actions[key], unreal.Vector(x, y, 0.0), [], [])
    return True


def hold(seconds, *moves):
    """Presses the given inputs on every frame for a while."""
    end = now() + seconds
    while now() < end:
        for m in moves:
            press(*m)
        yield


FORWARD = ("move", 0.0, 1.0)


def place(x, y, yaw=0.0, pitch=-6.0):
    z = G.char.get_actor_location().z
    G.char.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), False, True)
    G.pc.set_control_rotation(unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw))


def weapon_functions():
    """The C++ weapon class is only on the Mac, so its functions are looked up by name."""
    objs = [G.char] + list(G.char.get_components_by_class(unreal.ActorComponent))
    objs += [a for a in GS.get_all_actors_of_class(G.world, unreal.Actor) if a.get_class().get_name().startswith("PG")]
    words = {"fire": ("fire", "shoot", "fire_once", "try_fire", "fire_shot", "pg_fire", "test_fire"),
             "reload": ("reload", "start_reload", "try_reload", "pg_reload"), "aim": ("set_aiming", "set_aim")}
    found = {}
    for o in objs:
        for n in dir(type(o)):
            low = n.lower()
            if n.startswith("_") or not any(k in low for k in ("fire", "shoot", "reload", "aim")):
                continue
            found.setdefault(o.get_class().get_name(), []).append(n)
            for key, exact in words.items():
                if low in exact:
                    G.calls.setdefault(key, getattr(o, n))
    R["facts"]["weapon_functions"] = found


def act(key, *args):
    f = G.calls.get(key)
    if f:
        try:
            f(*args)
            return True
        except Exception as exc:
            problem(f"{key} call failed: {exc}")
    return press(key)


# ------------------------------------------------------------------ checks
def check_calibrate():
    """Corrects the fixed exposure until sky and ground are as bright as in the reference."""
    look_from("calibrate")
    lin = lambda c: ((c / 255 + 0.055) / 1.055) ** 2.4
    ppv = [a for a in GS.get_all_actors_of_class(G.world, unreal.PostProcessVolume)
           if a.actor_has_tag("PG_PG2_Post")]
    if not ppv:
        claim("brightness matches the reference", None, "PG2_Post is not in the level")
        return
    want, err = P["targets_srgb"], None
    for k in range(5):
        yield from wait(1.5)
        png = yield from shot(f"calibrate_{k + 1}")
        if not png:
            break
        img = pixels(png)
        sky, ground = patch(img, 0.3, 0.22, 0.7, 0.28), patch(img, 0.2, 0.75, 0.8, 0.95)
        e = [math.log2(max(lin(w), 1e-4) / max(lin(m), 1e-4)) for w, m in
             ((want["sky_mid"][1], sky[1]), (want["ground_near"][1], ground[1]))]
        err = sum(e) / 2
        R["facts"][f"calibrate_{k + 1}"] = {"bias": round(P["exposure_bias"], 3), "sky": sky, "ground": ground,
                                            "stops_off": [round(v, 2) for v in e]}
        if abs(err) < 0.05 or k == 4:
            break
        P["exposure_bias"] = max(-8.0, min(8.0, P["exposure_bias"] + err * 0.9))
        s = ppv[0].get_editor_property("settings")
        s.set_editor_property("auto_exposure_bias", P["exposure_bias"])
        ppv[0].set_editor_property("settings", s)
    if err is None:
        claim("brightness matches the reference", None, "no picture")
        return
    claim("brightness matches the reference", abs(err) < 0.15, f"{err:+.2f} stops off, sky {sky}, ground {ground}")
    R["facts"]["exposure_settled"] = abs(err) < 0.5
    if abs(err) < 0.5:                                     # keep only a result that settled
        with open(pg2_look.EXPOSURE_FILE, "w") as f:
            json.dump({"exposure_bias": round(P["exposure_bias"], 3), "measured": R["started"]}, f)
            f.write("\n")


def check_range():
    place(-1500, -900)                                     # out of the pictures: two cameras stand at the start point
    for name in ("reference", "block", "edge", "wall", "ground"):
        if look_from(name):
            yield from wait(1.5)
            yield from shot(f"range_{name}")
    for name in ("horizon", "horizon_left"):
        if not look_from(name):
            continue
        yield from wait(1.5)
        png = yield from shot(f"range_{name}")
        if png:
            band, above = horizon_band(pixels(png))
            claim(f"no dark band at the {name}", band > 0.80 * above,
                  f"darkest line just above the horizon {band:.0f}, sky higher up {above:.0f} (old level 0.58 of it, reference 0.96)")


def light_on(where):
    if not G.light:
        return None
    s = {}
    for k in ("intensity", "attenuation_radius", "intensity_units", "visible"):
        try:
            s[k] = str(G.light.get_editor_property(k))
        except Exception as exc:
            s[k] = f"? {exc}"
    R["facts"][f"muzzle_light_{where}"] = s
    return bool(G.light.is_visible()) and float(G.light.get_editor_property("intensity")) > 0.0


def check_character():
    look_player()
    place(-300, 0)
    yield from wait(2.0)
    yield from shot("soldier_player_view")
    for name, off, b, fov in (("soldier_back", (-230, 60, 20), "spine_03", 50), ("soldier_front", (230, 60, 25), "spine_03", 50),
                              ("soldier_head", (-70, 45, 12), "head", 40), ("boots", (-110, 60, 40), "foot_r", 40),
                              ("hand_side", (10, 55, 8), "hand_r", 40), ("hand_front", (55, 18, 6), "hand_r", 40),
                              ("hand_back", (-50, 25, 22), "hand_r", 40)):
        follow(off, b, fov)
        yield from wait(1.0)
        yield from shot(name)
    if G.pistol:
        p = G.pistol.get_world_location()
        d = math.dist((p.x, p.y, p.z), bone("hand_r"))
        claim("pistol is at the hand", d < 15, f"pistol origin {d:.0f} cm from the wrist bone; judge the grip in hand_side, hand_front, hand_back")
    else:
        claim("pistol is at the hand", None, "no PG_Pistol component on the player")


def aim_numbers():
    s, h = bone("upperarm_r"), bone("hand_r")
    f = G.pc.get_control_rotation().get_forward_vector()
    reach = [h[i] - s[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in reach)) or 1.0
    cos = sum(a * b for a, b in zip(reach, (f.x, f.y, f.z))) / n
    return h[2] - s[2], math.degrees(math.acos(max(-1.0, min(1.0, cos)))), math.dist(bone("hand_l"), h)


def check_aim():
    look_player()
    place(-300, 0, pitch=0.0)
    yield from wait(1.5)
    sent = act("aim", True)
    for pitch in (0.0, 20.0, -25.0):
        G.pc.set_control_rotation(unreal.Rotator(roll=0.0, pitch=pitch, yaw=0.0))
        yield from hold(1.2, ("aim",))
        dz, ang, hands = aim_numbers()
        claim(f"arm points where the camera looks ({pitch:+.0f} degrees)", ang < 30,
              f"arm {ang:.0f} degrees off, hand {dz:+.0f} cm from the shoulder, aim input {'sent' if sent else 'NOT FOUND'}")
        if pitch == 0.0:
            claim("both hands on the weapon", hands < 18, f"{hands:.0f} cm between the wrists")
            yield from shot("aim_player_view")
            views = (("aim_side", (5, 130, 5), "hand_r"), ("aim_hands", (15, 50, 6), "hand_r"),
                     ("aim_hands_front", (60, 25, 5), "hand_r"))
        else:
            views = (("aim_up" if pitch > 0 else "aim_down", (0, 170, 0), "spine_03"),)
        for name, off, b in views:
            follow(off, b, 48)
            yield from hold(0.6, ("aim",))
            yield from shot(name)
        look_player()


def check_fire():
    look_player()
    place(-300, 0, pitch=0.0)
    yield from hold(1.0, ("aim",))
    light_on("before")
    sent, lit, end = act("fire"), False, now() + 0.5
    while now() < end and not lit:
        yield
        lit = bool(light_on("firing"))
    if not lit:
        claim("gun flash does not burn the picture", None, f"no flash seen; fire input {'sent' if sent else 'NOT FOUND'}")
    else:
        png = yield from shot("fire_flash")
        if png:
            w = white_share(pixels(png))
            claim("gun flash does not burn the picture", w < 0.02, f"{100 * w:.1f} % of the picture is white, light {R['facts']['muzzle_light_firing']}")
        yield from wait(0.25)
        claim("gun flash goes out", light_on("after") is False, f"0.25 s later: {R['facts'].get('muzzle_light_after')}")
    reloading = act("reload")
    if not reloading:
        claim("reload can be seen", None, "no way found to start a reload; names in report.json, weapon_functions")
    for k in range(3 if reloading else 0):
        yield from wait(0.45)
        follow((20, 90, 5), "hand_r", 50)
        yield from shot(f"reload_{k + 1}")
    look_player()
    if "aim" in G.calls:
        act("aim", False)
    yield from wait(1.5)


def check_moves():
    look_player()
    for name, moves in (("run", (FORWARD,)), ("sprint", (FORWARD, ("sprint",)))):
        place(-1500, -900)
        yield from wait(1.0)
        start = G.char.get_actor_location().x
        FRAMES["bucket"], FRAMES["last"] = name, None
        yield from hold(2.5, *moves)
        FRAMES["bucket"] = None
        gone, lit = G.char.get_actor_location().x - start, light_on(name)
        claim(f"{name} moves forward", gone > 600, f"{gone / 100:.1f} m in 2.5 s")
        png = yield from shot(name)
        if png:
            w = white_share(pixels(png))
            claim(f"ground is not burnt out ({name})", w < 0.02, f"{100 * w:.1f} % white, gun light {'ON' if lit else 'off'}")
    place(-300, -900)
    yield from wait(1.0)
    press("crouch")
    yield from wait(1.2)
    yield from shot("crouch")
    press("crouch")
    yield from wait(1.2)
    press("jump")
    yield from wait(0.3)
    yield from shot("jump")
    yield from wait(1.5)
    # The wall is 35 cm deep, its near face at x = 350, its far face at x = 385.
    place(-400, -300)
    yield from wait(1.0)
    jumped, end = None, now() + 5.0
    while now() < end and not (jumped and now() - jumped > 0.35):
        press(*FORWARD)
        yield
        if not jumped and G.char.get_actor_location().x > 180:
            press("jump")
            jumped = now()
    yield from shot("vault")
    yield from hold(1.5, FORWARD)
    x = G.char.get_actor_location().x
    claim("vaults over the wall", x > 385, f"ended {x - 385:+.0f} cm past the wall's far side")


SPEED = (
    ("as built", ()),
    ("+ no distance field shade", (("r.DistanceFieldAO", 0),)),
    ("+ TAA instead of TSR", (("r.AntiAliasingMethod", 2),)),
    ("+ 75 % resolution", (("r.ScreenPercentage", 75),)),
    ("+ shadow quality 2", (("sg.ShadowQuality", 2),)),
)


def check_speed():
    """Each row keeps the changes of the rows above it. Editor numbers: a packaged build is faster."""
    look_player()
    place(-300, 0)
    old = {}
    for name, sets in SPEED:
        for k, v in sets:
            old.setdefault(k, SL.get_console_variable_float_value(k))
            SL.execute_console_command(G.world, f"{k} {v}")
        yield from wait(2.5)
        FRAMES["bucket"], FRAMES["last"] = name, None
        yield from wait(4.0)
        FRAMES["bucket"] = None
    for k, v in old.items():
        SL.execute_console_command(G.world, f"{k} {v:g}")
    size = unreal.WidgetLayoutLibrary.get_viewport_size(G.world)
    R["facts"]["game view in pixels"] = [round(size.x), round(size.y)]


# ------------------------------------------------------------------ running it
def stats(ms):
    s = sorted(ms)
    return {"frames": len(s), "median_ms": round(s[len(s) // 2], 1), "worst_5_percent_ms": round(s[int(len(s) * 0.95)], 1),
            "fps": round(1000 / (sum(s) / len(s)), 1)}


def write_report():
    R["frame_ms"] = {k: stats(v) for k, v in R["frame_ms"].items() if len(v) > 5}
    with open(os.path.join(OUT, "report.json"), "w") as f:
        json.dump(R, f, indent=1, default=str)
    n = [sum(1 for c in R["claims"] if c[1] == k) for k in ("PASS", "FAIL", "NOT MEASURED")]
    lines = [f"# Range look test {R['started']}", "",
             f"RESULT: {n[0]} passed, {n[1]} failed, {n[2]} not measured, {len(R['shots'])} pictures, {len(R['problems'])} problems", "", f"Unreal {SL.get_engine_version()}, played inside the editor.", "",
             "| claim | result | measured |", "|---|---|---|"] + [f"| {a} | **{b}** | {c} |" for a, b, c in R["claims"]]
    lines += ["", "| moment | fps | median ms | slowest 5 % ms |", "|---|---|---|---|"]
    lines += [f"| {k} | {v['fps']} | {v['median_ms']} | {v['worst_5_percent_ms']} |" for k, v in R["frame_ms"].items()]
    lines += ["", "## Problems", ""] + ([f"- {p}" for p in R["problems"]] or ["none"])
    lines += ["", "## Pictures", ""] + [f"- {s}" for s in R["shots"]] + [""]
    with open(os.path.join(OUT, "report.md"), "w") as f:
        f.write("\n".join(lines))


def editor_actor(label):
    found = [a for a in pg2_look.eas.get_all_level_actors() if a.get_actor_label() == label]
    return found[0] if found else None


def whole():
    yield from play()
    if ues.get_game_world():
        les.editor_request_end_play()
        end = now() + 30
        while ues.get_game_world() and now() < end:
            yield
        yield from wait(2.0)
    # The brightness was corrected in the running copy only: put it into the level that is played and packaged.
    ppv = editor_actor("PG2_Post")
    if R["facts"].get("exposure_settled") and ppv and not ues.get_game_world():
        s = ppv.get_editor_property("settings")
        s.set_editor_property("auto_exposure_bias", P["exposure_bias"])
        ppv.set_editor_property("settings", s)
        les.save_current_level()
        step(f"brightness {P['exposure_bias']:+.2f} saved in L_Range2")


def play():
    # Unfinished materials are drawn as grey squares and would spoil both the pictures and the brightness.
    step("waiting for shaders (minutes the first time)")
    yield
    try:
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        step("shaders ready")
    except Exception as exc:
        problem(f"could not wait for shaders: {exc}")
    sky = editor_actor("SkyLight")
    if sky:
        sky.get_component_by_class(unreal.SkyLightComponent).recapture_sky()
    yield from wait(float(os.environ.get("PG2_WARMUP", "20")))
    step("start Play")
    les.editor_request_begin_play()
    end = now() + 90
    while now() < end:
        yield
        G.world = ues.get_game_world()
        if G.world and GS.get_player_character(G.world, 0):
            break
    G.char = GS.get_player_character(G.world, 0) if G.world else None
    if not G.char:
        problem("Play started but there is no player character")
        return
    G.pc, G.mesh = GS.get_player_controller(G.world, 0), G.char.get_editor_property("mesh")
    yield from wait(4.0)                                   # the weapon is put on the player just after the start
    for c in G.char.get_components_by_class(unreal.ActorComponent):
        if c.get_name() == "PG_MuzzleFlash":
            G.light = c
        elif c.get_name() == "PG_Pistol":
            G.pistol = c
        elif c.get_name() == "PG_Body":                    # the aiming body of mac_join, once it is wired in
            G.mesh = c
    R["facts"]["player"] = {c.get_name(): c.get_class().get_name() for c in G.char.get_components_by_class(unreal.SceneComponent)}
    for f in (find_input, weapon_functions):
        try:
            f()
        except Exception:
            problem(f"{f.__name__}: {traceback.format_exc()}")
    for f in (check_calibrate, check_range, check_moves, check_character, check_aim, check_fire, check_speed):
        step(f.__name__)
        try:
            yield from f()
        except Exception:
            problem(f"{f.__name__}: {traceback.format_exc()}")
            FRAMES["bucket"] = None


STATE = {"gen": None, "handle": None, "quit": None}


def finish():
    if STATE["quit"]:
        return
    STATE["quit"] = now() + 4
    if ues.get_game_world():
        les.editor_request_end_play()
    write_report()
    with open(os.path.join(OUT, "DONE"), "w") as f:
        f.write("ok\n")


def tick(_delta):
    t = now()
    if FRAMES["bucket"]:
        if FRAMES["last"] is not None:
            R["frame_ms"].setdefault(FRAMES["bucket"], []).append((t - FRAMES["last"]) * 1000)
        FRAMES["last"] = t
    if STATE["quit"]:
        if t > STATE["quit"]:
            unreal.unregister_slate_post_tick_callback(STATE["handle"])
            SL.quit_editor()
        return
    try:
        next(STATE["gen"])
    except StopIteration:
        finish()
    except Exception:
        problem(traceback.format_exc())
        finish()


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(SHOTS)
    step("build L_Range2")
    try:
        for p in pg2_look.main():
            problem(p)
        STATE["gen"] = whole()
    except Exception:
        problem(traceback.format_exc())
        STATE["gen"] = iter(())
    STATE["handle"] = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
