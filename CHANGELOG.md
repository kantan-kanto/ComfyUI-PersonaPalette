# Changelog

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
