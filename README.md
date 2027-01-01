# ComfyUI-PersonaPalette
[en | [ja](README.ja.md)]

**Version:** 0.2.1
**License:** GPL-3.0

**PersonaPalette is a ComfyUI node set for creating character-voice references from existing audio.**

It adjusts a source voice along five persona axes: `Youth`, `Brightness`, `Energy`, `Softness`, and `Composure`. The result is intended as reference audio for TTS, voice cloning, and reference-based speech synthesis workflows such as Irodori-TTS.

PersonaPalette is not a TTS engine and not a final mastering effect.
It is a preparation step for reference-based TTS: take a source voice, nudge its character impression with DSP, and optionally use Seed-VC V2 to have that voice perform another recording.

Use it when your reference voice is close, but not quite the right character yet.

## Example Workflow

The `examples` directory includes a small PersonaPalette workflow with the source audio and generated result.

![Sample PersonaPalette workflow](examples/sample_workflow.png)

| File | What it is |
| --- | --- |
| [sample_workflow.json](examples/sample_workflow.json) | Importable ComfyUI sample workflow |
| [F2_surprise_regular_33.wav](examples/F2_surprise_regular_33.wav) | Source voice used by the sample workflow |
| [new_reference_voice_00001_.mp3](examples/new_reference_voice_00001_.mp3) | PersonaPalette output generated from the source voice |

The sample connects `LoadAudio` to `PersonaPalette`, then saves both `persona_ref_audio` and the DSP preview as MP3 files. If the imported workflow cannot find the audio file in your ComfyUI input directory, load `examples/F2_surprise_regular_33.wav` manually in the `LoadAudio` node. It uses `Youth = 0.3`, `Brightness = 0.6`, `Energy = 0.6`, and `diffusion_steps = 0`, so it runs without the Seed-VC model files.

The ComfyUI Registry package does not include the two audio files. If you installed PersonaPalette from the Registry, such as through ComfyUI Manager, download them from the [examples folder on GitHub](https://github.com/kantan-kanto/ComfyUI-PersonaPalette/tree/main/examples).

### Sample Audio Attribution

`examples/F2_surprise_regular_33.wav` is from the [JVNV corpus](https://sites.google.com/site/shinnosuketakamichi/research-topics/jvnv_corpus), "JVNV: A Corpus of Japanese Emotional Speech with Verbal Content and Nonverbal Expressions", by Detai Xin, Junfeng Jiang, Shinnosuke Takamichi, Yuki Saito, Akiko Aizawa, and Hiroshi Saruwatari. The JVNV corpus is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

`examples/new_reference_voice_00001_.mp3` is an adapted sample generated from `F2_surprise_regular_33.wav` with PersonaPalette. It is distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) as an adaptation of the JVNV corpus sample.

## Nodes

The current nodes are:

```text
PersonaPalette
Unload PersonaPalette
Irodori-TTS Ref Connector
```

Use `Unload PersonaPalette` when you want to explicitly release cached PersonaPalette models after a run.

`Irodori-TTS Ref Connector` is for IrodoriTTS. Connect it to the `ref_audio_config` input of a Sampler. It has been tested with the `IrodoriTTS-v2 Sampler` of [kantan-kanto/ComfyUI-DialogueTTS](https://github.com/kantan-kanto/ComfyUI-DialogueTTS). IrodoriTTS-v5 does not need it.

## PersonaPalette

### Inputs

| Input | Type | Default | Notes |
| --- | --- | ---: | --- |
| `audio` | AUDIO | required | Source voice audio. The persona axes shape this voice |
| `acting_audio` | AUDIO | optional | Speech to be performed by the voice of `audio`. Needs `diffusion_steps` of `1` or more |
| `youth` | FLOAT | `0.0` | Younger / more mature voice: pitch and voice character move together |
| `brightness` | FLOAT | `0.0` | Bright / dark: treble and intonation range |
| `energy` | FLOAT | `0.0` | Lively / subdued: intonation range, tempo, pitch, and treble |
| `softness` | FLOAT | `0.0` | Soft, relaxed voice / clearer voice |
| `composure` | FLOAT | `0.0` | Calm and slower / restless and faster: intonation range and tempo |
| `similarity_cfg` | FLOAT | `0.5` | Seed-VC similarity CFG |
| `intelligibility_cfg` | FLOAT | `0.5` | Seed-VC intelligibility CFG |
| `diffusion_steps` | INT | `0` | `0` bypasses Seed-VC. `1` or more runs Seed-VC with that many steps |

You are responsible for checking the rights and terms of use of the recordings used for `audio` and `acting_audio`. Characteristics of the original speaker's voice can remain after processing with the persona axes or Seed-VC.

Persona axes accept `-1.0` to `+1.0`.

For normal use, start with persona axes in the `-0.5` to `+0.5` range. `-1.0` and `+1.0` are the full strength of an axis. Axes can be combined; combined intonation and treble changes are limited to keep the voice natural.

With all axes at `0` and `diffusion_steps = 0`, the output is the source audio mixed to mono.

`similarity_cfg` and `intelligibility_cfg` have no effect while `diffusion_steps` is `0`.

### Outputs

| Output | Type | Notes |
| --- | --- | --- |
| `persona_ref_audio` | AUDIO | Persona reference audio: the DSP result, or the Seed-VC output when `diffusion_steps` is `1` or more |
| `dsp_preview_audio` | AUDIO | DSP-only intermediate audio before Seed-VC |
| `metadata_json` | STRING | Parameters, DSP values, Seed-VC settings, and audio info |

`dsp_preview_audio` is useful for checking how much the persona axes are changing the source before Seed-VC. When `diffusion_steps` is `0`, both audio outputs are the same.

## Unload PersonaPalette

`Unload PersonaPalette` is an optional passthrough output node for freeing cached PersonaPalette model memory after a workflow run.

Set `unload_now=true` and queue the node to unload the cached Seed-VC models. Repeated PersonaPalette runs are faster when the models stay loaded, so use this node only when you need to free VRAM for other work.

Inputs:

| Input | Type | Default | Notes |
| --- | --- | ---: | --- |
| `unload_now` | BOOL | `False` | When true, unloads cached PersonaPalette models |
| `trigger` | `*` | optional | Passthrough input used to control execution order |

Outputs:

| Output | Type | Notes |
| --- | --- | --- |
| `trigger` | `*` | Returns the passthrough input unchanged |

## Irodori-TTS Ref Connector

`Irodori-TTS Ref Connector` converts `persona_ref_audio` into reference config outputs for Irodori-TTS sampler nodes.

It is not used with the Irodori-TTS v5 nodes of [ComfyUI-DialogueTTS](https://github.com/kantan-kanto/ComfyUI-DialogueTTS), which take a file instead of a reference config. Save `persona_ref_audio`, put the file in the ComfyUI `input` directory, and select it as `ref_audio` in `IrodoriTTS-v5 Voice`.

Related Irodori-TTS projects:

- [Aratako/Irodori-TTS-500M](https://huggingface.co/Aratako/Irodori-TTS-500M): Irodori-TTS 500M model.
- [Aratako/Irodori-TTS-500M-v2](https://huggingface.co/Aratako/Irodori-TTS-500M-v2): Irodori-TTS 500M v2 model.
- jupo-ai/comfy_IrodoriTTS: ComfyUI wrapper for Irodori-TTS (currently not public).
- [kantan-kanto/ComfyUI-DialogueTTS](https://github.com/kantan-kanto/ComfyUI-DialogueTTS): ComfyUI custom nodes that use Irodori-TTS v2 and v5 to voice a whole dialogue, with a voice for each character.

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

Leave `diffusion_steps` at `0` and move one axis at a time, starting at `+0.5` or `-0.5`. Then combine axes. These are examples to start from:

| Impression | Youth | Brightness | Energy | Softness | Composure |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bright and lively (sample workflow) | `0.3` | `0.6` | `0.6` | `0` | `0` |
| Young and soft | `0.7` | `0` | `0` | `0.6` | `0` |
| Mature and calm | `-0.8` | `0` | `0` | `0` | `0.6` |

- If the change is too subtle, move the axis closer to `-1.0` or `+1.0`.
- If the voice sounds unnatural, lower the strongest axis first, especially when several axes are combined.
- Use a clean recording of one speaker. Hoarse or noisy parts of the source stay in the result.
- Check the result through your TTS as well: how much of a change carries over depends on the TTS model.

### Making the Voice Perform Another Recording

Connect a well-acted recording to `acting_audio` and set `diffusion_steps` to `30` to `50`. The result has the voice of `audio`, shaped by the persona axes, and the words and timing of `acting_audio`. Seed-VC follows the intonation only roughly. The two recordings do not need to say the same thing.

- Use a clean recording of one speaker for both inputs. About 10 to 20 seconds is a good length for `audio`.
- Seed-VC handles about 30 seconds of both recordings together. PersonaPalette shortens the voice reference to fit, but keeps at least 10 seconds, so acting longer than about 20 seconds is generated in parts and may be less stable.
- The timing comes from `acting_audio`, so tempo changes from `Energy` and `Composure` are not used.
- The overall pitch follows the voice of `audio`.
- Results vary between runs. Start with both CFG values at `0.5`, generate a few times, and keep the best one.

### Using Seed-VC Without `acting_audio`

Without `acting_audio`, Seed-VC works the same way as in `v0.1.1` and earlier, although the results differ because the persona axis processing has changed. This mode was meant to make the DSP result sound more natural by drawing on what Seed-VC has learned from natural speech. At present, however, `dsp_preview_audio`, which does not use Seed-VC, sounds more natural.

To try it, set `diffusion_steps` to about `50` and compare `persona_ref_audio` with `dsp_preview_audio`.

- Seed-VC keeps the timing of the source audio, so tempo changes from `Energy` and `Composure` are lost.
- If Seed-VC changes accent or prosody too much, lower `similarity_cfg`.
- If pronunciation becomes too hard or artificial, try lowering `intelligibility_cfg`.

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

These files are needed only when `diffusion_steps` is `1` or more.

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

- Seed-VC uses an NVIDIA, Apple, or Intel GPU when PyTorch supports it. On CPU it can be slow, especially for longer audio.
- Seed-VC output is commonly `22050 Hz`, so generated WAV files may be smaller than source or DSP preview files recorded at `44100 Hz` or `48000 Hz`.
- `persona_ref_audio` is AUDIO output. Use `Irodori-TTS Ref Connector` if a downstream Irodori-TTS sampler needs a `ref_audio_config`.
- The persona axes are empirical audio-design controls, not strict psychological measurements.
- The effect of the persona axes may change in future versions. See [CHANGELOG.md](CHANGELOG.md) for changes, and note the version you use if you need to keep the same results.

## Third-Party Code

This repository vendors and adapts parts of Seed-VC. See [AUTHORS.md](AUTHORS.md) for third-party attribution and local modification notes.

## Release Notes

See [CHANGELOG.md](CHANGELOG.md) for detailed version history.

### Current Version: v0.2.1

The ComfyUI Registry package no longer includes the sample audio files, tests, and other development-only files. The nodes work the same as in `v0.2.0`.

### v0.2.0

**The same axis values now sound different, including in saved workflows.** All five persona axes use a new DSP that edits the original waveform for a more natural result. Check your axis values after updating, and run `pip install -r requirements.txt` again because this release adds `pyworld` and `scipy`.

Highlights:

- Reworked `Youth`, `Brightness`, `Energy`, `Softness`, and `Composure`.
- Set `diffusion_steps = 0`, the new default, to use PersonaPalette without Seed-VC and its model files. Saved workflows keep their value.
- Connect `acting_audio` to have your shaped voice perform another recording.
- Seed-VC now runs on Intel GPUs (XPU).
