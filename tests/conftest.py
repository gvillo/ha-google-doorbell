"""Load aiofoyer modules without importing the Home Assistant package."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOYER = ROOT / "custom_components" / "google_doorbell" / "aiofoyer"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# Minimal package placeholders so relative imports inside aiofoyer work.
package = types.ModuleType("google_doorbell_aiofoyer")
package.__path__ = [str(FOYER)]
sys.modules["google_doorbell_aiofoyer"] = package

auth = _load("google_doorbell_aiofoyer.auth", FOYER / "auth.py")
client = _load("google_doorbell_aiofoyer.client", FOYER / "client.py")
