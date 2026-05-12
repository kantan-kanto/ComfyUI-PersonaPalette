# ComfyUI-PersonaPalette

ComfyUI-PersonaPalette is a custom node for creating persona reference audio from an existing voice.

It is designed as a reference-audio preparation step, not as a final mastering effect. The node first pushes the input voice along simple persona axes with DSP, then runs Seed-VC V2 to make the result sound more natural as speech.

## Current Status

This project is in Phase 1. The API and persona mappings are still experimental.

The current node is:

```text
PersonaPalette
```

It outputs:

```text
persona_ref_audio
dsp_preview_audio
metadata_json
```

Irodori-TTS ref config generation is intentionally not included in this node anymore. That should be handled by a separate downstream node.

## Inputs

| Input | Type | Default | Notes |
| --- | --- | ---: | --- |
| `audio` | AUDIO | required | Source voice audio |
| `younger` | FLOAT | `0.0` | Younger / lower-settled direction |
| `brighter` | FLOAT | `0.0` | Brighter / darker direction |
| `energetic` | FLOAT | `0.0` | Energetic / low-energy direction |
| `softer` | FLOAT | `0.0` | Softer / harder direction |
| `intellectual` | FLOAT | `0.0` | Clearer, slower, more composed direction |
| `similarity_cfg` | FLOAT | `0.5` | Seed-VC similarity CFG |
| `intelligibility_cfg` | FLOAT | `0.5` | Seed-VC intelligibility CFG |
| `diffusion_steps` | INT | `50` | Seed-VC diffusion steps |

Persona axes accept `-1.0` to `+1.0`.

Internally, `dsp_strength` is fixed to `5.0`. For normal use, start with persona axes in the `-0.5` to `+0.5` range. Values near `-1.0` or `+1.0` are strong exploration settings.

`convert_style` is fixed to `False` in Phase 1 because it tends to alter accent and prosody more aggressively.

## Outputs

| Output | Type | Notes |
| --- | --- | --- |
| `persona_ref_audio` | AUDIO | Seed-VC processed persona reference audio |
| `dsp_preview_audio` | AUDIO | DSP-only intermediate audio before Seed-VC |
| `metadata_json` | STRING | Parameters, DSP values, Seed-VC settings, and audio info |

`dsp_preview_audio` is useful for checking how much the persona axes are changing the source before Seed-VC naturalization.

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
git clone <this repository> ComfyUI-PersonaPalette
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

## Progress Display

Seed-VC V2 may show progress bars with values such as `4000` and `50`.

This is expected:

- `4000` is the AR model maximum token generation loop. It can stop early when EOS is reached.
- `50` is the current `diffusion_steps` value.
- When `convert_style=True`, AR generation and diffusion can repeat per chunk.

Phase 1 fixes `convert_style=False`, so PersonaPalette normally shows Seed-VC tqdm progress bars only and does not show PersonaPalette chunk ETA logs.

## Notes

- Seed-VC output is commonly `22050 Hz`, so generated WAV files may be smaller than source or DSP preview files recorded at `44100 Hz` or `48000 Hz`.
- `persona_ref_audio` is AUDIO output only. If a downstream tool needs a file path or an Irodori ref config, use a separate conversion/reference node.
- The persona axes are empirical audio-design controls, not strict psychological measurements.

## Third-Party Code

This repository vendors and adapts parts of Seed-VC. See [AUTHORS.md](AUTHORS.md) for third-party attribution and local modification notes.
