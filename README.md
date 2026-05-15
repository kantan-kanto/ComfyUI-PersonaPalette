# ComfyUI-PersonaPalette
[en | [ja](README.ja.md)]

**PersonaPalette is a ComfyUI node set for creating character-voice references from existing audio.**

It adjusts a source voice along five persona axes: `Youth`, `Brightness`, `Energy`, `Softness`, and `Composure`. The result is intended as reference audio for TTS, voice cloning, and reference-based speech synthesis workflows such as Irodori-TTS.

PersonaPalette is not a TTS engine and not a final mastering effect.
It is a preparation step for reference-based TTS: take a source voice, nudge its character impression with DSP, then naturalize the result with Seed-VC V2.

Use it when your reference voice is close, but not quite the right character yet.

## Current Status

This project is in Phase 1. The API and persona mappings are still experimental.

The current nodes are:

```text
PersonaPalette
Irodori-TTS Ref Connector
```

Use `Irodori-TTS Ref Connector` when you want to connect `persona_ref_audio` to an IrodoriTTS Sampler or IrodoriTTS-v2 Sampler `ref_audio_config` input.

## PersonaPalette

### Inputs

| Input | Type | Default | Notes |
| --- | --- | ---: | --- |
| `audio` | AUDIO | required | Source voice audio |
| `youth` | FLOAT | `0.0` | Youthful / settled direction |
| `brightness` | FLOAT | `0.0` | Bright / dark direction |
| `energy` | FLOAT | `0.0` | High-energy / low-energy direction |
| `softness` | FLOAT | `0.0` | Soft / hard direction |
| `composure` | FLOAT | `0.0` | Clear, slow, composed direction |
| `similarity_cfg` | FLOAT | `0.5` | Seed-VC similarity CFG |
| `intelligibility_cfg` | FLOAT | `0.5` | Seed-VC intelligibility CFG |
| `diffusion_steps` | INT | `50` | Seed-VC diffusion steps |

Persona axes accept `-1.0` to `+1.0`.

For normal use, start with persona axes in the `-0.5` to `+0.5` range. Values near `-1.0` or `+1.0` are strong exploration settings.

### Outputs

| Output | Type | Notes |
| --- | --- | --- |
| `persona_ref_audio` | AUDIO | Seed-VC processed persona reference audio |
| `dsp_preview_audio` | AUDIO | DSP-only intermediate audio before Seed-VC |
| `metadata_json` | STRING | Parameters, DSP values, Seed-VC settings, and audio info |

`dsp_preview_audio` is useful for checking how much the persona axes are changing the source before Seed-VC naturalization.

## Irodori-TTS Ref Connector

`Irodori-TTS Ref Connector` converts `persona_ref_audio` into reference config outputs for Irodori-TTS sampler nodes.

Related Irodori-TTS projects:

- [Aratako/Irodori-TTS-500M](https://huggingface.co/Aratako/Irodori-TTS-500M): Irodori-TTS 500M model.
- [Aratako/Irodori-TTS-500M-v2](https://huggingface.co/Aratako/Irodori-TTS-500M-v2): Irodori-TTS 500M v2 model.
- [jupo-ai/comfy_IrodoriTTS](https://github.com/jupo-ai/comfy_IrodoriTTS): ComfyUI wrapper for Irodori-TTS.
- [kantan-kanto/ComfyUI_IrodoriTTS-v2_Wrapper](https://github.com/kantan-kanto/ComfyUI_IrodoriTTS-v2_Wrapper): ComfyUI wrapper for Irodori-TTS v2.

Inputs:

| Input | Type | Default | Notes |
| --- | --- | ---: | --- |
| `persona_ref_audio` | AUDIO | required | Connect from PersonaPalette `persona_ref_audio` |
| `normalize_ref_audio` | BOOL | `False` | When enabled, sets `ref_normalize_db` to `-16.0` |
| `max_ref_seconds` | FLOAT | `30.0` | Maximum reference length passed to Irodori-TTS |

Outputs:

| Output | Type | Notes |
| --- | --- | --- |
| `irodori_ref_config` | `IRODORI_REF_CONFIG` | For IrodoriTTS Sampler |
| `irodori_v2_ref_config` | `IRODORI_V2_REF_CONFIG` | For IrodoriTTS-v2 Sampler |

## Recommended Starting Settings

```text
similarity_cfg = 0.5
intelligibility_cfg = 0.5
diffusion_steps = 50
persona axes = -0.5 to +0.5
```

Use `dsp_preview_audio` and `persona_ref_audio` together:

- If DSP changes are too subtle, increase the persona axis value.
- If Seed-VC changes accent or prosody too much, lower `similarity_cfg`.
- If pronunciation becomes too hard or artificial, try lowering `intelligibility_cfg`.
- CPU execution can be slow, especially for longer audio.

## Installation

Clone this repository into your ComfyUI `custom_nodes` directory:

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/kantan-kanto/ComfyUI-PersonaPalette
```

Install Python dependencies in the same Python environment used by ComfyUI:

```bash
pip install -r ComfyUI-PersonaPalette/requirements.txt
```

Restart ComfyUI after installation.

## Seed-VC Model Files

PersonaPalette does not auto-download Seed-VC models. Download the files manually and place them under:

```text
ComfyUI/models/seedvc/
```

Required files:

| Place under | Download from | Required file(s) |
| --- | --- | --- |
| `ComfyUI/models/seedvc/v2/` | [Plachta/Seed-VC v2](https://huggingface.co/Plachta/Seed-VC/tree/main/v2) | `ar_base.pth`, `cfm_small.pth` |
| `ComfyUI/models/seedvc/hf/whisper-small/` | [openai/whisper-small](https://huggingface.co/openai/whisper-small) | Entire repository contents |
| `ComfyUI/models/seedvc/hf/hubert-large-ll60k/` | [facebook/hubert-large-ll60k](https://huggingface.co/facebook/hubert-large-ll60k) | Entire repository contents |
| `ComfyUI/models/seedvc/hf/ASTRAL-quantization/` | [Plachta/ASTRAL-quantization](https://huggingface.co/Plachta/ASTRAL-quantization) | `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth` |
| `ComfyUI/models/seedvc/hf/campplus/` | [funasr/campplus](https://huggingface.co/funasr/campplus) | `campplus_cn_common.bin` |
| `ComfyUI/models/seedvc/hf/bigvgan_v2_22khz_80band_256x/` | [nvidia/bigvgan_v2_22khz_80band_256x](https://huggingface.co/nvidia/bigvgan_v2_22khz_80band_256x) | `config.json`, `bigvgan_generator.pt` |

If you use `git clone` for the Hugging Face repositories, keep the cloned folder names as shown above. PersonaPalette also accepts common git-clone style names such as `whisper-small`, `hubert-large-ll60k`, `ASTRAL-quantization`, `campplus`, and `bigvgan_v2_22khz_80band_256x`.

## Notes

- Seed-VC output is commonly `22050 Hz`, so generated WAV files may be smaller than source or DSP preview files recorded at `44100 Hz` or `48000 Hz`.
- `persona_ref_audio` is AUDIO output. Use `Irodori-TTS Ref Connector` if a downstream Irodori-TTS sampler needs a `ref_audio_config`.
- The persona axes are empirical audio-design controls, not strict psychological measurements.

## Third-Party Code

This repository vendors and adapts parts of Seed-VC. See [AUTHORS.md](AUTHORS.md) for third-party attribution and local modification notes.
