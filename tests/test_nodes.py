import json
import sys

import pytest
import torch


@pytest.fixture
def nodes(package):
    return sys.modules["personapalette.nodes"]


def run(nodes, voice, diffusion_steps, softness=-0.5):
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
    ]
    assert inputs[-1].options["default"] == 0
    assert inputs[-1].options["min"] == 0
