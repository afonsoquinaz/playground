"""
Automated build + play test for L_Range. Started by `tools/pg.sh test`, which launches the editor
with a startup hook (unreal_scripts/startup/init_unreal.py) that runs this file, then collects the results and pushes them to git.

What it does, without anyone touching the keyboard:
  1. runs build_range.py (level, materials, lighting) and waits for shaders to finish
  2. editor screenshots from fixed cameras
  3. presses Play and drives the GASP character through Enhanced Input injection (the same path
     as real key presses): run, stop, sprint, jump, crouch, vault the thin wall, mantle the block
  4. measures, from the same frames: frame times, capsule response time and animation (foot)
     response time to each input, and the result of each traversal
  5. frame-time sweep over render settings suited to the M1 (VSM off, lower scalability, 75 %
     screen percentage), then restores every setting it touched
  6. writes Saved/pg_test/report.json + report.md + shots/*.png and quits the editor

Every step is guarded: an error is recorded in the report and the run still finishes and quits.
"""

import glob
import json
import math
import os
import runpy
import shutil
import sys
import time
import traceback

import unreal

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import pg_common  # noqa: E402
from pg_common import SAVED_DIR, log, warn  # noqa: E402

OUT = os.path.join(SAVED_DIR, "pg_test")
SHOT_DIR = os.path.join(OUT, "shots")
RAW_DIR = os.path.join(OUT, "raw")
SHOT_W, SHOT_H = 1920, 1080
WARMUP_S = float(os.environ.get("PG_WARMUP", "20"))

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
SL = unreal.SystemLibrary
GS = unreal.GameplayStatics

report = {
    "engine": SL.get_engine_version(),
    "started": time.strftime("%Y-%m-%d %H:%M:%S"),
    "steps": [], "errors": [], "shots": [], "frame_times": {}, "response": {},
    "traversal": {}, "perf_sweep": [], "introspection": {}, "trace": [],
}
_t_start = time.perf_counter()
_frame_bucket = None      # name of the frame-time bucket currently being filled
_frames = {}              # bucket -> list of frame times (ms)
_restore_cvars = {}       # cvar -> original value, restored before quitting


def now():
    return time.perf_counter()


def step(msg):
    log(msg)
    report["steps"].append([round(now() - _t_start, 2), msg])
    try:  # written as we go, so a crash still leaves a trail
        with open(os.path.join(OUT, "progress.txt"), "a") as f:
            f.write(f"{now() - _t_start:7.1f}s  {msg}\n")
    except OSError:
        pass


def error(msg):
    warn(msg)
    report["errors"].append(msg)
    step(f"ERROR {msg.splitlines()[0]}")


def wait(seconds):
    end = now() + seconds
    while now() < end:
        yield


# ---------------------------------------------------------------- cvars
def cvar_get(name):
    try:
        f = SL.get_console_variable_float_value(name)
        i = SL.get_console_variable_int_value(name)
        return i if float(i) == f else f
    except Exception:
        return None


def console(cmd, world=None):
    SL.execute_console_command(world or ues.get_game_world() or ues.get_editor_world(), cmd)


def cvar_set(name, value, world=None):
    if name not in _restore_cvars:
        _restore_cvars[name] = cvar_get(name)
    console(f"{name} {value}", world)


def restore_cvars():
    for name, value in _restore_cvars.items():
        if value is not None:
            try:
                console(f"{name} {value}")
            except Exception as exc:
                error(f"could not restore {name}: {exc}")
    _restore_cvars.clear()


# ---------------------------------------------------------------- screenshots
def _pngs():
    return set(glob.glob(os.path.join(SAVED_DIR, "Screenshots", "**", "*.png"), recursive=True)
               + glob.glob(os.path.join(RAW_DIR, "**", "*.png"), recursive=True))


def _collect(before, name):
    new = sorted(_pngs() - before, key=os.path.getmtime)
    if not new:
        return False
    dst = os.path.join(SHOT_DIR, f"{len(report['shots']) + 1:02d}_{name}.png")
    shutil.move(new[-1], dst)
    report["shots"].append(os.path.basename(dst))
    return True


def _await_file(before, name, timeout):
    deadline = now() + timeout
    while now() < deadline:
        yield
        if _pngs() - before:
            yield from wait(0.5)          # let the writer finish the file
            return _collect(before, name)
    return False


def shot(name, in_editor=False):
    """HighResShot through the console; in the editor fall back to the automation library."""
    global _frame_bucket
    saved_bucket, _frame_bucket = _frame_bucket, None   # screenshot frames are not representative
    before = _pngs()
    console(f"HighResShot {SHOT_W}x{SHOT_H}")
    done = yield from _await_file(before, name, 5.0 if in_editor else 8.0)
    if not done and in_editor and hasattr(unreal, "AutomationLibrary"):
        try:
            unreal.AutomationLibrary.take_high_res_screenshot(SHOT_W, SHOT_H, os.path.join(RAW_DIR, f"{name}.png"))
            done = yield from _await_file(before, name, 10.0)
        except Exception as exc:
            error(f"automation screenshot failed: {exc}")
    if not done:
        error(f"screenshot {name} produced no file")
    _frame_bucket = saved_bucket


# ---------------------------------------------------------------- frame timing
def on_tick(delta):
    if _frame_bucket:
        _frames.setdefault(_frame_bucket, []).append(delta * 1000.0)


def frame_stats(ms):
    if not ms:
        return None
    s = sorted(ms)
    avg = sum(s) / len(s)
    return {"frames": len(s), "avg_ms": round(avg, 2), "fps": round(1000.0 / avg, 1),
            "p50_ms": round(s[len(s) // 2], 2), "p95_ms": round(s[int(len(s) * 0.95) - 1], 2),
            "max_ms": round(s[-1], 2)}


# ---------------------------------------------------------------- editor part
EDITOR_CAMERAS = [
    # name, location (cm), rotation (pitch, yaw)
    ("editor_reference_framing", (-330.0, -40.0, 175.0), (-6.0, 8.0)),
    ("editor_block_close", (120.0, -40.0, 170.0), (-14.0, 40.0)),
    ("editor_targets", (250.0, 40.0, 150.0), (-2.0, -2.0)),
    ("editor_overview", (-1600.0, -1700.0, 1100.0), (-24.0, 38.0)),
]


def editor_part():
    step("editor screenshots")
    for name, loc, (pitch, yaw) in EDITOR_CAMERAS:
        ues.set_level_viewport_camera_info(unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw))
        yield from wait(3.0)   # Lumen and TSR converge after a camera cut
        yield from shot(name, in_editor=True)


# ---------------------------------------------------------------- play part
class Ctx:
    world = pc = char = cmc = mesh = sub = None
    actions = {}
    input_mode = None
    move_map = (0, 1, 1.0)   # (axis index used for forward, unused, sign); calibrated at start


ctx = Ctx()


def find_input_actions():
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    found = {}
    for data in ar.get_assets_by_path("/Game", recursive=True):
        if str(data.asset_class_path.asset_name) == "InputAction":
            found[str(data.asset_name)] = str(data.package_name)
    report["introspection"]["input_actions"] = found

    def pick(*keys, avoid=()):
        names = sorted(found, key=len)
        for k in keys:
            for n in names:
                low = n.lower()
                if k in low and not any(a in low for a in avoid):
                    return unreal.load_asset(found[n])
        return None

    acts = {
        "move": pick("ia_move", "move", avoid=("world", "camera", "look")),
        "jump": pick("ia_jump", "jump"),
        "sprint": pick("ia_sprint", "sprint"),
        "walk": pick("ia_walk", "walk"),
        "crouch": pick("ia_crouch", "crouch"),
    }
    report["introspection"]["input_actions_used"] = {k: (v.get_path_name() if v else None) for k, v in acts.items()}
    return acts


def input_subsystem(pc):
    """The player's EnhancedInputLocalPlayerSubsystem, or None.

    UE 5.6 does not expose SubsystemBlueprintLibrary to Python (its getters are
    BlueprintInternalUseOnly), so fall back to finding the live instance."""
    lib = getattr(unreal, "SubsystemBlueprintLibrary", None)
    for fn in ("get_local_player_sub_system_from_player_controller",
               "get_local_player_subsystem_from_player_controller", "get_local_player_subsystem"):
        f = getattr(lib, fn, None) if lib else None
        if f:
            try:
                s = f(pc, unreal.EnhancedInputLocalPlayerSubsystem)
                if s:
                    ctx.input_mode = "enhanced_input:" + fn
                    return s
            except Exception:
                pass
    found = []
    try:
        for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem):
            path = o.get_path_name()
            if "Default__" not in path:
                found.append((path, o))
    except Exception as e:
        warn(f"ObjectIterator over EnhancedInputLocalPlayerSubsystem failed: {e!r}")
    report["introspection"]["input_subsystems_found"] = [p for p, _ in found]
    if found:
        ctx.input_mode = "enhanced_input:object_iterator"
        return found[-1][1]
    return None


def _direct(action_key, x, y):
    """Fallback when Enhanced Input cannot be reached: drive the pawn directly.
    Skips the input mapping layer, so latency numbers are slightly optimistic."""
    c = ctx.char
    if action_key == "move":
        yaw = math.radians(ctx.pc.get_control_rotation().yaw if ctx.pc else 0.0)
        fwd = unreal.Vector(math.cos(yaw), math.sin(yaw), 0.0)
        right = unreal.Vector(-math.sin(yaw), math.cos(yaw), 0.0)
        c.add_movement_input(fwd * y + right * x, 1.0, False)
        return True
    if action_key == "jump":
        c.jump()
        return True
    if action_key == "crouch":
        if ctx.cmc and ctx.cmc.is_crouching():
            c.un_crouch(False)
        else:
            c.crouch(False)
        return True
    return False   # sprint/walk are gait variables inside the GASP Blueprint


def inject(action_key, x=1.0, y=0.0):
    if not ctx.sub:
        return _direct(action_key, x, y) if ctx.char else False
    act = ctx.actions.get(action_key)
    if not act:
        return False
    vec = unreal.Vector(x, y, 0.0)
    f = getattr(ctx.sub, "inject_input_vector_for_action", None)
    if f:
        f(act, vec, [], [])
    else:
        ctx.sub.call_method("InjectInputVectorForAction", (act, vec, [], []))
    return True


def inject_move_forward(scale=1.0):
    axis, _, sign = ctx.move_map
    v = [0.0, 0.0]
    v[axis] = sign * scale
    return inject("move", v[0], v[1])


def face(yaw=0.0, pitch=-10.0):
    if ctx.pc:
        ctx.pc.set_control_rotation(unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw))


def sample():
    c = ctx.char
    loc, vel = c.get_actor_location(), c.get_velocity()
    s = {"t": now(), "x": loc.x, "y": loc.y, "z": loc.z, "vx": vel.x, "vy": vel.y, "vz": vel.z,
         "speed": (vel.x ** 2 + vel.y ** 2) ** 0.5,
         "falling": bool(ctx.cmc.is_falling()) if ctx.cmc else None, "bones": None}
    if ctx.mesh:
        try:
            s["bones"] = [tuple(getattr(ctx.mesh.get_socket_location(b), a) - getattr(loc, a) for a in "xyz")
                          for b in ("foot_l", "foot_r", "pelvis")]
        except Exception:
            pass
    return s


def trace_add(label, samples, every=6):
    for s in samples[::every]:
        report["trace"].append([label, round(s["t"] - _t_start, 3), round(s["x"]), round(s["y"]), round(s["z"]),
                                round(s["speed"]), round(s["vz"]), s["falling"]])


def onset_ms(samples, t0, pred):
    for i, s in enumerate(samples):
        if s["t"] >= t0 and pred(s):
            return round((s["t"] - t0) * 1000.0), i
    return None, None


def bones_moved(base, cm=3.0):
    def pred(s):
        if not base or not s["bones"]:
            return False
        return any(sum((a - b) ** 2 for a, b in zip(p, q)) ** 0.5 > cm for p, q in zip(s["bones"], base))
    return pred


def teleport(x, y, yaw=0.0):
    z = ctx.char.get_actor_location().z
    ctx.char.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), False, True)
    if ctx.cmc:
        ctx.cmc.stop_movement_immediately()
    face(yaw)


def run_frames(seconds, per_frame=None):
    """Advance frame by frame for `seconds`, calling per_frame(elapsed) before each frame. Returns samples."""
    samples = []
    t0 = now()
    while now() - t0 < seconds:
        if per_frame:
            if per_frame(now() - t0) is False:
                break
        yield
        samples.append(sample())
    return samples


def read_cmc():
    out = {}
    if not ctx.cmc:
        return out
    for p in ("max_walk_speed", "max_walk_speed_crouched", "max_acceleration", "braking_deceleration_walking",
              "ground_friction", "braking_friction", "braking_friction_factor", "use_separate_braking_friction",
              "jump_z_velocity", "gravity_scale", "air_control", "orient_rotation_to_movement",
              "use_controller_desired_rotation"):
        try:
            v = ctx.cmc.get_editor_property(p)
            out[p] = round(v, 2) if isinstance(v, float) else v
        except Exception:
            pass
    return out


def introspect_character():
    c = ctx.char
    info = {"class": c.get_class().get_path_name(), "cmc_idle": read_cmc()}
    props = {}
    for p in ("Gait", "WantsToSprint", "WantsToWalk", "WantsToStrafe", "WantsToAim", "WantsToCrouch",
              "CharacterInputState", "MovementMode", "StrafeMode", "UseMotionMatching"):
        try:
            v = c.get_editor_property(p)
            props[p] = str(v)
        except Exception:
            pass
    info["bp_properties_found"] = props
    comps = {}
    for comp in c.get_components_by_class(unreal.ActorComponent):
        comps[comp.get_name()] = comp.get_class().get_name()
    info["components"] = comps
    try:
        size = unreal.WidgetLayoutLibrary.get_viewport_size(ctx.world)
        info["viewport_px"] = [round(size.x), round(size.y)]
    except Exception:
        pass
    report["introspection"]["character"] = info


def find_tagged(tag):
    found = GS.get_all_actors_with_tag(ctx.world, tag)
    return found[0] if found else None


def block_box(tag):
    a = find_tagged(tag)
    if not a:
        return None
    origin, extent = a.get_actor_bounds(True)
    return origin, extent


def calibrate_move():
    """Find which Move axis and sign moves the character forward (+X with control yaw 0)."""
    teleport(-500.0, -1500.0)
    yield from wait(1.0)
    def probe(x, y):
        start = ctx.char.get_actor_location()
        yield from run_frames(0.8, lambda e: inject("move", x, y))
        end = ctx.char.get_actor_location()
        yield from wait(1.2)
        return end.x - start.x, end.y - start.y

    dx, dy = yield from probe(0.0, 1.0)
    if abs(dx) >= abs(dy):
        ctx.move_map = (1, 0, 1.0 if dx >= 0 else -1.0)
    else:
        # This Move action is mapped the other way round: forward is its X component.
        dx2, _ = yield from probe(1.0, 0.0)
        ctx.move_map = (0, 0, 1.0 if dx2 >= 0 else -1.0)
    report["introspection"]["move_calibration"] = {"dx": round(dx), "dy": round(dy), "map": ctx.move_map}
    step(f"move calibration dx={dx:.0f} dy={dy:.0f} -> axis {ctx.move_map}")
    yield from wait(1.5)


def run_and_stop_test():
    global _frame_bucket
    step("run start/stop response")
    teleport(-500.0, -1500.0)
    yield from wait(2.0)
    base = sample()["bones"]
    _frame_bucket = "run"
    t0 = now()
    run = yield from run_frames(2.5, lambda e: inject_move_forward())
    t_rel = now()
    stop = yield from run_frames(2.0)
    _frame_bucket = None
    top = max((s["speed"] for s in run), default=0.0)
    r = {"run_top_speed_cm_s": round(top), "cmc_running": read_cmc()}
    r["capsule_moves_ms"], r["capsule_moves_frame"] = onset_ms(run, t0, lambda s: s["speed"] > 20)
    r["capsule_90pct_speed_ms"], _ = onset_ms(run, t0, lambda s: s["speed"] > 0.9 * top)
    r["feet_move_ms"], r["feet_move_frame"] = onset_ms(run, t0, bones_moved(base))
    r["capsule_stopped_ms"], _ = onset_ms(stop, t_rel, lambda s: s["speed"] < 20)
    r["stop_distance_cm"] = round(((stop[-1]["x"] - run[-1]["x"]) ** 2 + (stop[-1]["y"] - run[-1]["y"]) ** 2) ** 0.5) if stop and run else None
    report["response"]["run"] = r
    trace_add("run", run + stop)

    step("run screenshot")
    teleport(-500.0, -1500.0)
    yield from wait(1.0)
    yield from run_frames(1.4, lambda e: inject_move_forward())
    inject_move_forward()
    yield from shot("pie_running")


def sprint_test():
    global _frame_bucket
    step("sprint")
    teleport(-500.0, -1500.0)
    yield from wait(2.0)
    _frame_bucket = "sprint"
    t0 = now()
    sp = yield from run_frames(3.0, lambda e: (inject_move_forward(), inject("sprint")))
    _frame_bucket = None
    top = max((s["speed"] for s in sp), default=0.0)
    r = {"sprint_top_speed_cm_s": round(top), "cmc_sprinting": read_cmc(), "sprint_action_found": bool(ctx.actions.get("sprint"))}
    r["capsule_90pct_speed_ms"], _ = onset_ms(sp, t0, lambda s: s["speed"] > 0.9 * top)
    report["response"]["sprint"] = r
    trace_add("sprint", sp)
    inject_move_forward()
    inject("sprint")
    yield from shot("pie_sprinting")
    yield from wait(2.0)


def jump_test():
    step("jump in place")
    teleport(-500.0, -1800.0)
    yield from wait(2.5)
    base = sample()["bones"]
    t0 = now()
    js = yield from run_frames(1.6, lambda e: inject("jump") if e < 0.05 else None)
    r = {}
    r["capsule_leaves_ground_ms"], r["capsule_leaves_ground_frame"] = onset_ms(js, t0, lambda s: s["vz"] > 30 or s["falling"])
    r["body_moves_ms"], _ = onset_ms(js, t0, bones_moved(base, 4.0))
    z0 = js[0]["z"] if js else 0.0
    r["jump_height_cm"] = round(max((s["z"] for s in js), default=z0) - z0)
    report["response"]["jump"] = r
    trace_add("jump", js, every=3)
    yield from wait(1.0)
    inject("jump")
    yield from wait(0.25)
    yield from shot("pie_jump")
    yield from wait(1.5)


def crouch_test():
    step("crouch")
    teleport(-500.0, -1800.0)
    yield from wait(1.5)
    inject("crouch")
    yield from wait(1.5)
    crouched = None
    try:
        crouched = bool(ctx.char.get_editor_property("is_crouched"))
    except Exception:
        pass
    report["response"]["crouch"] = {"crouch_action_found": bool(ctx.actions.get("crouch")), "is_crouched": crouched}
    yield from shot("pie_crouch")
    inject("crouch")   # toggle back up
    yield from wait(1.5)


def traversal_test(tag, label):
    box = block_box(tag)
    if not box:
        error(f"{tag} not found in the Play world")
        return
    (o, e) = box
    face_x, far_x, top_z = o.x - e.x, o.x + e.x, o.z + e.z
    step(f"traversal {label}: face x={face_x:.0f} far x={far_x:.0f} top z={top_z:.0f}")
    teleport(face_x - 700.0, o.y)
    yield from wait(2.0)
    z_ground = ctx.char.get_actor_location().z
    state = {"jumped_at": None}

    def drive(elapsed):
        inject_move_forward()
        loc = ctx.char.get_actor_location()
        if state["jumped_at"] is None and face_x - loc.x < 170.0:
            inject("jump")
            state["jumped_at"] = now()
        if state["jumped_at"] and now() - state["jumped_at"] > 2.2:
            return False
        return None

    ts = yield from run_frames(7.0, drive)
    # After the move, stand still a moment and see where we ended up.
    rest = yield from run_frames(1.2)
    end = rest[-1] if rest else ts[-1]
    peak = max((s["z"] for s in ts), default=z_ground) - z_ground
    if end["x"] > far_x and end["z"] - z_ground < 30:
        outcome = "went over (vault/hurdle)"
    elif end["z"] - z_ground > 0.6 * (top_z - z_ground + 1):
        outcome = "climbed on top (mantle)"
    elif end["x"] < face_x:
        outcome = "did not get over (normal jump or blocked)"
    else:
        outcome = "unclear"
    report["traversal"][label] = {
        "obstacle_height_cm": round(top_z - (o.z - e.z)), "obstacle_depth_cm": round(2 * e.x),
        "jump_pressed_at_distance_cm": round(face_x - next((s["x"] for s in ts if state["jumped_at"] and s["t"] >= state["jumped_at"]), face_x)),
        "capsule_peak_rise_cm": round(peak), "end": [round(end["x"]), round(end["y"]), round(end["z"] - z_ground)],
        "outcome": outcome,
    }
    trace_add(label, ts + rest, every=3)
    step(f"traversal {label}: {outcome}")

    # Screenshot mid-traversal on a second attempt.
    teleport(face_x - 700.0, o.y)
    yield from wait(2.0)
    state["jumped_at"] = None
    yield from run_frames(6.0, lambda el: False if (state["jumped_at"] and now() - state["jumped_at"] > 0.35) else drive(el))
    yield from shot(f"pie_{label}")
    yield from wait(3.0)


PERF_PROFILES = [
    ("as_is", []),
    ("vsm_off", [("r.Shadow.Virtual.Enable", 0)]),
    ("vsm_off_scal_high", [("r.Shadow.Virtual.Enable", 0), ("sg.ShadowQuality", 2), ("sg.GlobalIlluminationQuality", 2),
                           ("sg.ReflectionQuality", 2), ("sg.PostProcessQuality", 2), ("sg.EffectsQuality", 2)]),
    ("vsm_off_scal_high_sp75", [("r.ScreenPercentage", 75)]),   # cumulative with the row above
]


def perf_sweep():
    global _frame_bucket
    step("render settings sweep")
    teleport(0.0, 0.0)
    face(0.0, -8.0)
    report["introspection"]["cvars_before"] = {n: cvar_get(n) for n in (
        "r.Shadow.Virtual.Enable", "r.Nanite", "r.Lumen.DiffuseIndirect.Allow", "r.Lumen.Reflections.Allow",
        "r.DynamicGlobalIlluminationMethod", "r.ReflectionMethod", "r.AntiAliasingMethod", "r.ScreenPercentage",
        "r.VolumetricFog", "sg.ShadowQuality", "sg.GlobalIlluminationQuality", "sg.ReflectionQuality",
        "sg.PostProcessQuality", "sg.EffectsQuality", "sg.ResolutionQuality", "t.MaxFPS")}
    yield from wait(2.0)
    yield from shot("pie_spawn_view")
    for name, cvars in PERF_PROFILES:
        for cv, val in cvars:
            cvar_set(cv, val)
        yield from wait(3.0)
        _frame_bucket = f"perf_{name}"
        yield from wait(4.0)
        _frame_bucket = None
        report["perf_sweep"].append({"profile": name, **(frame_stats(_frames.get(f"perf_{name}")) or {})})
        step(f"perf {name}: {report['perf_sweep'][-1].get('fps')} fps")
    restore_cvars()


def play_part():
    global _frame_bucket
    step("start Play")
    les.editor_request_begin_play()
    deadline = now() + 90.0
    while now() < deadline:
        yield
        w = ues.get_game_world()
        if w and GS.get_player_character(w, 0):
            break
    ctx.world = ues.get_game_world()
    ctx.char = GS.get_player_character(ctx.world, 0) if ctx.world else None
    if not ctx.char:
        detail = []
        try:
            w = ctx.world
            detail.append(f"game world: {w.get_name() if w else None}")
            if w:
                pc = GS.get_player_controller(w, 0)
                pawn = GS.get_player_pawn(w, 0)
                gm = GS.get_game_mode(w)
                detail.append(f"game mode: {gm.get_class().get_name() if gm else None}")
                detail.append(f"controller: {pc.get_class().get_name() if pc else None}")
                detail.append(f"pawn: {pawn.get_class().get_name() if pawn else None}")
        except Exception as exc:
            detail.append(f"introspection failed: {exc}")
        error("Play started but no player character spawned (" + ", ".join(detail) + ")")
        return
    ctx.pc = GS.get_player_controller(ctx.world, 0)
    try:
        ctx.cmc = ctx.char.get_editor_property("character_movement")
    except Exception:
        ctx.cmc = None
    try:
        ctx.mesh = ctx.char.get_editor_property("mesh")
    except Exception:
        ctx.mesh = None
    ctx.sub = input_subsystem(ctx.pc)
    ctx.actions = find_input_actions()
    if not ctx.sub:
        ctx.input_mode = "direct_pawn_calls"
        warn("Enhanced Input subsystem not reachable: driving the pawn directly (no sprint)")
    report["introspection"]["input_mode"] = ctx.input_mode
    step(f"input mode: {ctx.input_mode}")
    introspect_character()
    face(0.0)
    yield from wait(4.0)
    _frame_bucket = "idle"
    yield from wait(4.0)
    _frame_bucket = None

    for name, gen in (("calibrate", calibrate_move), ("run", run_and_stop_test), ("sprint", sprint_test),
                      ("jump", jump_test), ("crouch", crouch_test),
                      ("vault_wall", lambda: traversal_test("PG_VaultWall", "vault_wall")),
                      ("mantle_block", lambda: traversal_test("PG_VaultBlock", "mantle_block")),
                      ("perf", perf_sweep)):
        try:
            yield from gen()
        except Exception:
            tb = traceback.format_exc()
            error(f"play step {name} failed: {tb.strip().splitlines()[-1]}\n{tb}")
            _frame_bucket = None


# ---------------------------------------------------------------- driver
_perf_settings = None


def _in_pie():
    if hasattr(les, "is_in_play_in_editor"):
        return les.is_in_play_in_editor()
    return ues.get_game_world() is not None


def finish():
    try:
        restore_cvars()
    except Exception:
        pass
    if _in_pie():
        les.editor_request_end_play()
    if _perf_settings is not None:
        try:
            _perf_settings.set_editor_property("throttle_cpu_when_not_foreground", _perf_throttle_before)
        except Exception:
            pass
    report["frame_times"] = {k: frame_stats(v) for k, v in _frames.items() if not k.startswith("perf_")}
    report["duration_s"] = round(now() - _t_start, 1)
    with open(os.path.join(OUT, "report.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    with open(os.path.join(OUT, "report.md"), "w") as f:
        f.write(markdown_report())
    with open(os.path.join(OUT, "DONE"), "w") as f:
        f.write("ok\n")
    log(f"auto test finished in {report['duration_s']} s, {len(report['errors'])} error(s)")


def markdown_report():
    L = [f"# Playground auto test — {report['started']}", "", f"UE {report['engine']} · {report['duration_s']} s", ""]
    if report["errors"]:
        L += ["## Errors", ""] + [f"- {e.splitlines()[0]}" for e in report["errors"]] + [""]
    L += ["## Frame times", "", "| phase | fps | avg ms | p95 ms | max ms |", "|---|---|---|---|---|"]
    for k, v in report["frame_times"].items():
        if v:
            L.append(f"| {k} | {v['fps']} | {v['avg_ms']} | {v['p95_ms']} | {v['max_ms']} |")
    L += ["", "## Render settings sweep (standing at spawn)", "", "| profile | fps | avg ms | p95 ms |", "|---|---|---|---|"]
    for p in report["perf_sweep"]:
        L.append(f"| {p['profile']} | {p.get('fps')} | {p.get('avg_ms')} | {p.get('p95_ms')} |")
    L += ["", "## Response to input", ""]
    for k, v in report["response"].items():
        L.append(f"- **{k}**: " + ", ".join(f"{a}={b}" for a, b in v.items() if not a.startswith("cmc_")))
    L += ["", "## Traversal", ""]
    for k, v in report["traversal"].items():
        L.append(f"- **{k}**: {v['outcome']} (height {v['obstacle_height_cm']} cm, depth {v['obstacle_depth_cm']} cm, "
                 f"jump pressed {v['jump_pressed_at_distance_cm']} cm before it, rise {v['capsule_peak_rise_cm']} cm)")
    L += ["", "## Screenshots", ""] + [f"- {s}" for s in report["shots"]] + [""]
    return "\n".join(L)


def main():
    step(f"warm-up {WARMUP_S:.0f} s")
    yield from wait(WARMUP_S)
    for name, gen in (("editor", editor_part), ("play", play_part)):
        try:
            yield from gen()
        except Exception:
            tb = traceback.format_exc()
            last = tb.strip().splitlines()[-1]
            error(f"{name} part failed: {last}\n{tb}")
    if _in_pie():
        les.editor_request_end_play()
        yield from wait(3.0)


_gen = None
_tick_handle = None
_quit_at = None


def _tick(delta):
    global _gen, _quit_at
    try:
        on_tick(delta)
        if _quit_at is not None:
            if now() >= _quit_at:
                unreal.unregister_slate_post_tick_callback(_tick_handle)
                SL.quit_editor()
            return
        if _gen is not None:
            try:
                next(_gen)
            except StopIteration:
                _gen = None
                finish()
                _quit_at = now() + 2.0
    except Exception:
        error(f"tick failed:\n{traceback.format_exc()}")
        _gen = None
        try:
            finish()
        finally:
            _quit_at = now() + 2.0


def start():
    global _gen, _tick_handle, _perf_settings, _perf_throttle_before
    os.makedirs(SHOT_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)
    # Keep full speed if the editor window loses focus during the run.
    # (the editor drops to 3 fps in the background otherwise: screenshots time out, Play crawls)
    _perf_settings = None
    problems = []
    for getter in (lambda: unreal.get_default_object(unreal.EditorPerformanceSettings),
                   lambda: unreal.EditorPerformanceSettings.get_default_object()):
        try:
            cdo = getter()
            _perf_throttle_before = cdo.get_editor_property("throttle_cpu_when_not_foreground")
            cdo.set_editor_property("throttle_cpu_when_not_foreground", False)
            _perf_settings = cdo
            break
        except Exception as exc:
            problems.append(f"{type(exc).__name__}: {exc}")
    if _perf_settings is not None:
        log(f"background throttling off (was {_perf_throttle_before})")
    else:
        log(f"background throttling: Python could not reach the setting ({'; '.join(problems)}); relying on pg.sh -ini")
    step(f"auto_test started (UE {report['engine']})")
    try:
        step("build L_Range")
        runpy.run_path(os.path.join(_here, "build_range.py"), run_name="__main__")
        step("build done")
        if hasattr(unreal, "AutomationLibrary") and hasattr(unreal.AutomationLibrary, "finish_loading_before_screenshot"):
            step("waiting for shader compilation and streaming")
            unreal.AutomationLibrary.finish_loading_before_screenshot()
            step("shaders ready")
    except Exception:
        error(f"build failed:\n{traceback.format_exc()}")
    _gen = main()
    _tick_handle = unreal.register_slate_post_tick_callback(_tick)


_perf_throttle_before = True

# The startup hook may run this while the editor is still settling (startup map loading, asset
# registry scanning). Building/saving a level at that moment can take the editor down, so wait
# for a few seconds of normal ticking with the asset registry idle before starting.
BOOT_MIN_S = float(os.environ.get("PG_BOOT_WAIT", "15"))
_boot_t0 = now()
_boot_handle = None


def _boot_tick(delta):
    global _boot_handle
    try:
        if now() - _boot_t0 < BOOT_MIN_S:
            return
        try:
            if unreal.AssetRegistryHelpers.get_asset_registry().is_loading_assets():
                return
        except Exception:
            pass
        unreal.unregister_slate_post_tick_callback(_boot_handle)
        _boot_handle = None
        step(f"editor ready after {now() - _boot_t0:.0f} s")
        start()
    except Exception:
        error(f"boot failed:\n{traceback.format_exc()}")
        try:
            finish()
        finally:
            SL.quit_editor()


shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
step("auto_test.py loaded, waiting for the editor to finish starting")
_boot_handle = unreal.register_slate_post_tick_callback(_boot_tick)
