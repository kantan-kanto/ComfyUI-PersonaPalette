import json

from . import __version__


def _audio_info(audio):
    return {
        "sample_rate": audio.sample_rate,
        "channels": audio.channels,
        "duration_sec": round(audio.duration_sec, 6),
    }


def build_metadata_json(input_audio, dsp_audio, output_audio, axes, dsp_params, seedvc, dsp_strength=1.0):
    metadata = {
        "node": "PersonaPalette",
        "version": __version__,
        "phase": 1,
        "input": _audio_info(input_audio),
        "persona_axes": {key: float(value) for key, value in axes.items()},
        "dsp_strength": float(dsp_strength),
        "dsp": dsp_params.to_dict(),
        "seedvc": seedvc,
        "output": _audio_info(output_audio),
        "dsp_preview": _audio_info(dsp_audio),
    }
    return json.dumps(metadata, ensure_ascii=False, indent=2)
