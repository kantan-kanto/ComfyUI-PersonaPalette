import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pytest
import torch


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_RATE = 24000


class _Socket:
    """Stands in for every comfy_api input/output type and records its options."""

    def __init__(self, *args, **options):
        self.id = args[0] if args else None
        self.options = options

    @classmethod
    def Input(cls, *args, **options):
        return cls(*args, **options)

    @classmethod
    def Output(cls, *args, **options):
        return cls(*args, **options)


def _stub_comfyui_modules():
    io = types.SimpleNamespace(
        ComfyNode=object,
        Audio=_Socket,
        Float=_Socket,
        Int=_Socket,
        String=_Socket,
        Boolean=_Socket,
        Custom=lambda _name: _Socket,
        Schema=lambda **fields: types.SimpleNamespace(**fields),
        NodeOutput=lambda *values: values,
    )
    comfy_api = types.ModuleType("comfy_api")
    latest = types.ModuleType("comfy_api.latest")
    latest.io = io
    latest.ComfyExtension = object
    comfy_api.latest = latest
    folder_paths = types.ModuleType("folder_paths")
    folder_paths.models_dir = ""
    sys.modules.update(
        {"comfy_api": comfy_api, "comfy_api.latest": latest, "folder_paths": folder_paths}
    )


@pytest.fixture(scope="session")
def package():
    """The repository's ComfyUI package, imported as `personapalette`."""
    _stub_comfyui_modules()
    spec = importlib.util.spec_from_file_location(
        "personapalette", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["personapalette"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def voice():
    """Two seconds of a voice-like tone: pitch gliding around 220 Hz, three resonances."""
    time = np.arange(2 * SAMPLE_RATE) / SAMPLE_RATE
    f0 = 220.0 * 2.0 ** (0.25 * np.sin(2 * np.pi * 0.8 * time))
    phase = 2 * np.pi * np.cumsum(f0) / SAMPLE_RATE
    wave = np.zeros_like(time)
    for harmonic in range(1, 40):
        freq = harmonic * f0
        level = sum(np.exp(-(((freq - center) / 250.0) ** 2)) for center in (600, 1500, 2800))
        wave += np.where(freq < 10000, (level + 0.02) / harmonic**0.5, 0.0) * np.sin(harmonic * phase)
    wave *= 0.3 / np.abs(wave).max()
    return {"waveform": torch.from_numpy(wave.astype(np.float32))[None, None], "sample_rate": SAMPLE_RATE}
