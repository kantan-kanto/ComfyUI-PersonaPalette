# Authors and Third-Party Notices

This project contains original PersonaPalette code and vendored third-party code needed for local ComfyUI integration.

## PersonaPalette

Original integration code in this repository is maintained as part of **ComfyUI-PersonaPalette**.

Project-local code includes:

- `__init__.py`
- `nodes.py`
- `persona_palette/audio_utils.py`
- `persona_palette/dsp.py`
- `persona_palette/metadata.py`
- `persona_palette/seedvc_wrapper.py`

## Vendored Third-Party Code

### Seed-VC

Source:

- https://github.com/Plachtaa/seed-vc
- https://huggingface.co/Plachta/Seed-VC

Vendored local path:

- `persona_palette/seedvc_runtime/`

Vendored files include Seed-VC runtime modules, V2 config, and V2 inference helpers copied from the upstream Seed-VC repository.

License:

- GNU General Public License v3.0
- Local license copy: `persona_palette/seedvc_runtime/LICENSE.seed-vc`

Local modifications:

- `persona_palette/seedvc_runtime/hf_utils.py` was modified to prefer locally placed model files under `ComfyUI/models/seedvc/hf/`.
- `persona_palette/seedvc_runtime/configs/v2/vc_wrapper.yaml` was modified to allow local `openai/whisper-small` and `facebook/hubert-large-ll60k` paths through environment variables.
- `persona_palette/seedvc_runtime/configs/v2/vc_wrapper.yaml` was also modified to allow a local BigVGAN path through `PERSONAPALETTE_BIGVGAN_PATH`.
- `persona_palette/seedvc_runtime/modules/audio.py` was modified to use `torchaudio.functional.melscale_fbanks` with Slaney mel normalization instead of importing `librosa.filters.mel`, which can hang in the target ComfyUI environment.
- `persona_palette/seedvc_runtime/modules/bigvgan/utils.py` was modified to lazily import matplotlib only inside plotting helpers, avoiding heavy imports during inference startup.
- `persona_palette/seedvc_runtime/inference_v2.py` was modified to use float32 on non-CUDA devices and to select Intel GPUs (XPU).
- `persona_palette/seedvc_runtime/modules/v2/vc_wrapper.py` was modified to skip MP3 stream encoding and return placeholder stream bytes, because PersonaPalette only consumes the final audio array.
- `persona_palette/seedvc_runtime/modules/v2/vc_wrapper.py` was modified to disable autocast on CPU, avoiding unsupported CPU autocast warnings.
- `persona_palette/seedvc_runtime/modules/v2/vc_wrapper.py` was modified to print PersonaPalette chunk-level elapsed time and ETA for Seed-VC conversion. Configure it in `persona_palette/seedvc_runtime/config.json`.
- `persona_palette/seedvc_runtime/modules/v2/ar.py` and `persona_palette/seedvc_runtime/modules/v2/cfm.py` were modified to hide tqdm progress bars by default in ComfyUI logs. Configure it in `persona_palette/seedvc_runtime/config.json`.
- `persona_palette/seedvc_runtime/personapalette_config.py` and `persona_palette/seedvc_runtime/config.json` were added as PersonaPalette-local settings files for the vendored Seed-VC runtime.

### Third-Party Components Included Through Seed-VC

The vendored Seed-VC runtime contains code adapted from or referencing additional upstream projects. Notices below are based on headers present in the vendored files.

| Component | Local paths | Notice / license indicated in source headers |
| --- | --- | --- |
| Meta / EnCodec-style modules | `persona_palette/seedvc_runtime/modules/encodec.py`, `persona_palette/seedvc_runtime/modules/v2/model.py`, `persona_palette/seedvc_runtime/modules/v2/dit_model.py`, `persona_palette/seedvc_runtime/modules/diffusion_transformer.py`, `persona_palette/seedvc_runtime/modules/astral_quantization/transformer.py` | Copyright Meta Platforms, Inc. and affiliates; source headers refer to license files in the original source tree |
| 3D-Speaker / CAMPPlus | `persona_palette/seedvc_runtime/modules/campplus/` | Copyright 3D-Speaker; Apache License 2.0 |
| Alibaba HiFi-GAN-related modules | `persona_palette/seedvc_runtime/modules/hifigan/` | Copyright Alibaba Inc.; Apache License 2.0 |
| NVIDIA BigVGAN | `persona_palette/seedvc_runtime/modules/bigvgan/` | Copyright NVIDIA Corporation; MIT License |
| HiFi-GAN adaptations | `persona_palette/seedvc_runtime/modules/bigvgan/` | Adapted from `jik876/hifi-gan`; MIT License |
| alias-free-torch adaptations | `persona_palette/seedvc_runtime/modules/bigvgan/alias_free_activation/` | Adapted from `junjun3518/alias-free-torch`; Apache License 2.0 |
| julius filter code adaptations | `persona_palette/seedvc_runtime/modules/bigvgan/alias_free_activation/torch/filter.py` | Adapted from `adefossez/julius`; MIT License |
| OpenVoice-related modules | `persona_palette/seedvc_runtime/modules/openvoice/` | Source references MyShell OpenVoice and CC-BY-NC-4.0 terms in UI text |

## External Model Files

Model files placed under `ComfyUI/models/seedvc/` are not part of this repository unless explicitly committed later. They should be attributed according to their own upstream model cards and licenses.

Currently expected external model sources include:

- https://huggingface.co/Plachta/Seed-VC
- https://huggingface.co/openai/whisper-small
- https://huggingface.co/facebook/hubert-large-ll60k
- https://huggingface.co/Plachta/ASTRAL-quantization
- https://huggingface.co/funasr/campplus

## Python Dependencies

Dependencies installed through `requirements.txt` are not vendored in this repository. Their authorship and licenses are governed by their respective upstream packages.
