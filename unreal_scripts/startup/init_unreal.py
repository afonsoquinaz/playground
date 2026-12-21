"""
Startup hook used by tools/pg.sh.

pg.sh launches the editor with UE_PYTHONPATH pointing at this folder, and the editor runs every
init_unreal.py it finds on its Python path at startup. Without PG_RUN_SCRIPT set this does nothing,
so a normal editor launch is unaffected.

Why not -ExecutePythonScript: that flag quits the editor as soon as the script returns
(Cmd: QUIT_EDITOR), and our scripts return right away after registering a tick callback.

The script named in PG_RUN_SCRIPT runs once the editor has been ticking for PG_START_DELAY seconds
with the asset registry idle (startup map loading done), in the editor's own Python interpreter.
"""
import builtins
import os
import time
import traceback

import unreal

_script = os.environ.get("PG_RUN_SCRIPT", "").strip()
_delay = float(os.environ.get("PG_START_DELAY", "5"))

if _script and not getattr(builtins, "_pg_startup_started", False):
    builtins._pg_startup_started = True
    _t0 = time.time()
    _state = {"handle": None}

    def _pg_startup_tick(delta):
        if time.time() - _t0 < _delay:
            return
        try:
            if unreal.AssetRegistryHelpers.get_asset_registry().is_loading_assets():
                return
        except Exception:
            pass
        unreal.unregister_slate_post_tick_callback(_state["handle"])
        unreal.log(f"[pg] startup hook: running {_script} after {time.time() - _t0:.0f} s")
        # keep the script's globals alive for the callbacks it registers
        g = {"__name__": "__main__", "__file__": _script}
        builtins._pg_startup_globals = g
        try:
            with open(_script) as f:
                code = compile(f.read(), _script, "exec")
            exec(code, g)
        except Exception:
            unreal.log_error(f"[pg] startup hook: {_script} failed:\n{traceback.format_exc()}")

    unreal.log(f"[pg] startup hook: will run {_script} once the editor is idle")
    _state["handle"] = unreal.register_slate_post_tick_callback(_pg_startup_tick)
