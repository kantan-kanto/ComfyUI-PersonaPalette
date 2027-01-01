import json
import re
import sys
from pathlib import Path

import pytest
import torch


@pytest.fixture
def nodes(package):
    return sys.modules["personapalette.nodes"]


def run(nodes, voice, diffusion_steps, softness=-0.5, **optional):
    return nodes.PersonaPalette.execute(
        audio=voice,
        youth=0.0,
        brightness=0.0,
        energy=0.0,
        softness=softness,
        composure=0.0,
        similarity_cfg=0.5,
        intelligibility_cfg=0.5,
        diffusion_steps=diffusion_steps,
        **optional,
    )


def test_zero_diffusion_steps_outputs_dsp_audio_without_seedvc(nodes, voice, monkeypatch):
    def unexpected():
        raise AssertionError("Seed-VC must not be used")

    monkeypatch.setattr(nodes, "SeedVCWrapper", unexpected)
    persona, preview, metadata = run(nodes, voice, 0)
    assert torch.equal(persona["waveform"], preview["waveform"])
    assert persona["sample_rate"] == voice["sample_rate"]
    assert not torch.equal(persona["waveform"], voice["waveform"])
    assert json.loads(metadata)["seedvc"] == {"bypassed": True, "diffusion_steps": 0}


def test_positive_diffusion_steps_runs_seedvc_on_dsp_audio(nodes, voice, monkeypatch):
    calls = []

    class FakeSeedVC:
        model_dir = "models/seedvc"

        def convert(self, **kwargs):
            calls.append(kwargs)
            return kwargs["source_audio"]

    monkeypatch.setattr(nodes, "SeedVCWrapper", FakeSeedVC)
    persona, preview, metadata = run(nodes, voice, 1)
    assert calls[0]["diffusion_steps"] == 1
    assert torch.equal(calls[0]["source_audio"].waveform, voice["waveform"][0])
    assert torch.equal(calls[0]["target_audio"].waveform, preview["waveform"][0])
    assert torch.equal(persona["waveform"], voice["waveform"])
    assert json.loads(metadata)["seedvc"]["bypassed"] is False


def test_saved_workflow_inputs_keep_their_order(nodes):
    inputs = nodes.PersonaPalette.define_schema().inputs
    assert [item.id for item in inputs] == [
        "audio",
        "youth",
        "brightness",
        "energy",
        "softness",
        "composure",
        "similarity_cfg",
        "intelligibility_cfg",
        "diffusion_steps",
        "acting_audio",
    ]
    steps, acting = inputs[-2:]
    assert steps.options["default"] == 0
    assert steps.options["min"] == 0
    assert acting.options["optional"] is True


def test_acting_audio_is_performed_by_the_shaped_voice(nodes, voice, monkeypatch):
    calls = []

    class FakeSeedVC:
        model_dir = "models/seedvc"

        def convert(self, **kwargs):
            calls.append(kwargs)
            return kwargs["source_audio"]

    monkeypatch.setattr(nodes, "SeedVCWrapper", FakeSeedVC)
    rate = voice["sample_rate"]
    long_voice = {"waveform": voice["waveform"].repeat(1, 1, 15), "sample_rate": rate}
    acting = {"waveform": voice["waveform"].flip(-1).repeat(1, 1, 6), "sample_rate": rate}
    persona, preview, metadata = run(nodes, long_voice, 1, acting_audio=acting)

    assert torch.equal(calls[0]["source_audio"].waveform, acting["waveform"][0])
    reference = calls[0]["target_audio"]
    assert reference.duration_sec == pytest.approx(17.5)
    assert torch.equal(reference.waveform, preview["waveform"][0][:, : reference.waveform.shape[-1]])
    assert preview["waveform"].shape[-1] == long_voice["waveform"].shape[-1]
    assert persona["waveform"].shape[-1] == acting["waveform"].shape[-1]
    info = json.loads(metadata)
    assert info["acting"]["duration_sec"] == 12.0
    assert info["seedvc"]["voice_reference_sec"] == 17.5


def test_acting_audio_without_seedvc_steps_explains_the_fix(nodes, voice):
    with pytest.raises(ValueError, match="diffusion_steps"):
        run(nodes, voice, 0, acting_audio=voice)


@pytest.mark.parametrize("acting,reference", [(2, 25), (12, 17.5), (18.32, 11.18), (40, 10)])
def test_voice_reference_length_adapts_to_acting(nodes, acting, reference):
    assert nodes.voice_reference_seconds(acting) == pytest.approx(reference)


def test_metadata_version_matches_pyproject(nodes, voice):
    pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    version = re.search(r'^version = "(.+)"$', pyproject, re.MULTILINE).group(1)
    assert json.loads(run(nodes, voice, 0)[2])["version"] == version
