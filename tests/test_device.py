import importlib.util
from pathlib import Path

import pytest
import torch


CONFIG = Path(__file__).resolve().parents[1] / "persona_palette" / "seedvc_runtime" / "personapalette_config.py"


@pytest.mark.parametrize(
    "available,expected",
    [
        ({"cuda", "mps", "xpu"}, "cuda"),
        ({"mps", "xpu"}, "mps"),
        ({"xpu"}, "xpu"),
        (set(), "cpu"),
    ],
)
def test_seedvc_uses_available_gpu(monkeypatch, available, expected):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: "cuda" in available)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: "mps" in available)
    monkeypatch.setattr(torch.xpu, "is_available", lambda: "xpu" in available)
    spec = importlib.util.spec_from_file_location("personapalette_config_under_test", CONFIG)
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    assert config.select_device().type == expected


def test_seedvc_falls_back_to_cpu_without_xpu_support(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)
    monkeypatch.delattr(torch, "xpu")
    spec = importlib.util.spec_from_file_location("personapalette_config_under_test", CONFIG)
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    assert config.select_device().type == "cpu"
