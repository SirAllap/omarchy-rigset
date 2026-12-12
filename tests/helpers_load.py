"""Load a helper script by path without running it or touching a device."""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile

# Helpers (common.STATE_DIR) take the state root from XDG_STATE_HOME when they are imported. Point it at a scratch folder with the plugin's
# state dir already in it, so no test reads or writes the real ~/.local/state (it may not exist, or be read-only, on a CI or sandbox host).
if not os.environ.get("RIGSET_TEST_STATE"):
    os.environ["RIGSET_TEST_STATE"] = tempfile.mkdtemp(prefix="rigset-state.")
    os.environ["XDG_STATE_HOME"] = os.environ["RIGSET_TEST_STATE"]
    os.makedirs(os.path.join(os.environ["XDG_STATE_HOME"], "io.github.sirallap.rigset"), exist_ok=True)

HELPERS = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "helpers")
_cache = {}


def load(name):
    if name in _cache:
        return _cache[name]
    if HELPERS not in sys.path:
        sys.path.insert(0, HELPERS)
    path = os.path.join(HELPERS, name)
    mod_name = "helper_" + name.replace("-", "_").replace(".", "_")
    loader = importlib.machinery.SourceFileLoader(mod_name, path)
    spec = importlib.util.spec_from_loader(mod_name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    _cache[name] = mod
    return mod
