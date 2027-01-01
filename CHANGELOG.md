# Changelog

## v0.2.1

### Changed

- The ComfyUI Registry package no longer includes the sample audio files, tests, and other development-only files. They are still available from the GitHub repository. The nodes work the same as in `v0.2.0`.

## v0.2.0

### Changed

- **The same axis values now sound different, including in saved workflows.** All five persona axes use a new DSP that edits the original waveform instead of applying strong EQ and resampling. `1.0` is now the full strength of an axis.
  - `Youth` moves pitch and voice character together without changing the length.
  - `Brightness`, `Energy`, and `Composure` now change the intonation range. `Energy` and `Composure` change the tempo without changing the pitch.
  - `Softness` relaxes the voice toward `+1` and makes it clearer toward `-1`, replacing the strong high-frequency cut and boost.
- With all axes at `0`, the DSP leaves the audio unchanged apart from mixing it to mono. Otherwise the result keeps the loudness of the source, lowered only when needed to avoid clipping.
- `diffusion_steps` now defaults to `0` in newly added nodes. Saved workflows keep their value and still use Seed-VC.
- The sample workflow and its generated audio use the new DSP with `diffusion_steps = 0`, so the sample runs without the Seed-VC model files.
- `metadata_json` reports the correct PersonaPalette version, lists the new DSP values, no longer has `dsp_strength`, and shows whether Seed-VC was bypassed.

### Added

- Added the optional `acting_audio` input to `PersonaPalette`. The voice of `audio`, shaped by the persona axes, performs `acting_audio`, keeping its words and timing. It uses Seed-VC, so `diffusion_steps` must be `1` or more.
- `diffusion_steps = 0` bypasses Seed-VC: `persona_ref_audio` is then the same as `dsp_preview_audio`, and the Seed-VC model files are not needed.
- Seed-VC now runs on Intel GPUs (XPU) when PyTorch supports them, instead of on the CPU.
- New dependencies: `pyworld` (`pyworld-prebuilt` on Linux, macOS, and Python 3.14 or later) and `scipy`. Run `pip install -r requirements.txt` again after updating.

## v0.1.1

### Fixed

- Replaced Seed-VC environment-variable based runtime configuration with explicit local model path injection for ComfyUI Registry compatibility.
- Removed environment variable reads and writes from the bundled Seed-VC runtime paths flagged by Registry scanning.
- Preserved local Seed-VC model loading, BigVGAN `huggingface_hub` compatibility, and CUDA/FP16 CFM dtype handling.

## v0.1.0

### Added

- Added `Unload PersonaPalette`, an optional passthrough output node that unloads cached PersonaPalette / Seed-VC models and clears device cache when `unload_now=true`.
- Added console logging for `Unload PersonaPalette` so users can tell whether cached models were unloaded or only device cache cleanup was performed.
- Documented the `Unload PersonaPalette` node in `README.md`.

### Fixed

- Fixed BigVGAN loading with newer `huggingface_hub` versions by making the bundled BigVGAN loader compatible with changed Hub mixin and download arguments.
- Fixed a CUDA/FP16 dtype mismatch in Seed-VC CFM inference by forcing CFM inference inputs to `float32`.
- Removed an unused `PERSONAPALETTE_SEEDVC_CONVERT_STYLE` environment-variable flag. `convert_style` continues to flow through the existing runtime arguments.

### Notes

- `Unload PersonaPalette` is disabled by default. Keeping models loaded makes repeated PersonaPalette runs faster; use the unload node only when you need to free VRAM for other work.
- The CUDA dtype fix was confirmed by a CUDA user who reported the original issue. Local validation covered syntax and schema checks, but CUDA hardware was not available in the maintainer environment.
