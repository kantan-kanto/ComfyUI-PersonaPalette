from comfy_api.latest import io

from .persona_palette.audio_utils import normalize_audio
from .persona_palette.dsp import apply_persona_dsp, build_dsp_params
from .persona_palette.metadata import build_metadata_json
from .persona_palette.seedvc_wrapper import SeedVCWrapper


CATEGORY = "PersonaPalette"
DSP_STRENGTH = 5.0
CONVERT_STYLE = False


class PersonaPalette(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="PersonaPalette",
            display_name="PersonaPalette",
            category=CATEGORY,
            inputs=[
                io.Audio.Input("audio", display_name="audio"),
                io.Float.Input("younger", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("brighter", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("energetic", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("softer", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("intellectual", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("similarity_cfg", default=0.5, min=0.0, max=1.0, step=0.05),
                io.Float.Input("intelligibility_cfg", default=0.5, min=0.0, max=1.0, step=0.05),
                io.Int.Input("diffusion_steps", default=50, min=1, max=200, step=1),
            ],
            outputs=[
                io.Audio.Output(display_name="persona_ref_audio"),
                io.Audio.Output(display_name="dsp_preview_audio"),
                io.String.Output(display_name="metadata_json"),
            ],
        )

    @classmethod
    def execute(
        cls,
        audio,
        younger,
        brighter,
        energetic,
        softer,
        intellectual,
        similarity_cfg,
        intelligibility_cfg,
        diffusion_steps,
    ):
        input_audio = normalize_audio(audio)
        axes = {
            "younger": younger,
            "brighter": brighter,
            "energetic": energetic,
            "softer": softer,
            "intellectual": intellectual,
        }
        dsp_params = build_dsp_params(axes, strength=DSP_STRENGTH)
        dsp_audio = apply_persona_dsp(input_audio, dsp_params)

        seedvc = SeedVCWrapper()
        persona_audio = seedvc.convert(
            source_audio=input_audio,
            target_audio=dsp_audio,
            similarity_cfg=similarity_cfg,
            intelligibility_cfg=intelligibility_cfg,
            convert_style=CONVERT_STYLE,
            diffusion_steps=diffusion_steps,
        )

        metadata_json = build_metadata_json(
            input_audio=input_audio,
            dsp_audio=dsp_audio,
            output_audio=persona_audio,
            axes=axes,
            dsp_params=dsp_params,
            seedvc={
                "model_dir": str(seedvc.model_dir),
                "similarity_cfg": similarity_cfg,
                "intelligibility_cfg": intelligibility_cfg,
                "diffusion_steps": diffusion_steps,
                "convert_style": CONVERT_STYLE,
            },
            dsp_strength=DSP_STRENGTH,
        )

        return io.NodeOutput(persona_audio.to_comfy(), dsp_audio.to_comfy(), metadata_json)


NODE_CLASS_MAPPINGS = {
    "PersonaPalette": PersonaPalette,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PersonaPalette": "PersonaPalette",
}
