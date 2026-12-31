from comfy_api.latest import io

from .persona_palette.audio_utils import normalize_audio, save_audio_to_temp_wav, trim_start
from .persona_palette.dsp import apply_persona_dsp, build_dsp_params
from .persona_palette.metadata import build_metadata_json
from .persona_palette.seedvc_wrapper import SeedVCWrapper, unload_seedvc_models, voice_reference_seconds


CATEGORY = "PersonaPalette"
CONVERT_STYLE = False
IO_ANY = io.Custom("*")
IO_IRODORI_REF_CONFIG = io.Custom("IRODORI_REF_CONFIG")
IO_IRODORI_V2_REF_CONFIG = io.Custom("IRODORI_V2_REF_CONFIG")


class PersonaPalette(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="PersonaPalette",
            display_name="PersonaPalette",
            category=CATEGORY,
            inputs=[
                io.Audio.Input("audio", display_name="audio"),
                io.Float.Input("youth", display_name="Youth", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("brightness", display_name="Brightness", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("energy", display_name="Energy", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("softness", display_name="Softness", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("composure", display_name="Composure", default=0.0, min=-1.0, max=1.0, step=0.05),
                io.Float.Input("similarity_cfg", default=0.5, min=0.0, max=1.0, step=0.05),
                io.Float.Input("intelligibility_cfg", default=0.5, min=0.0, max=1.0, step=0.05),
                io.Int.Input(
                    "diffusion_steps",
                    default=0,
                    min=0,
                    max=200,
                    step=1,
                    tooltip="0 bypasses Seed-VC and outputs the DSP result. 1 or more runs Seed-VC with that many steps.",
                ),
                io.Audio.Input(
                    "acting_audio",
                    display_name="acting_audio",
                    optional=True,
                    tooltip="Speech to be performed by the voice of audio, keeping its words and timing. Needs diffusion_steps of 1 or more.",
                ),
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
        youth,
        brightness,
        energy,
        softness,
        composure,
        similarity_cfg,
        intelligibility_cfg,
        diffusion_steps,
        acting_audio=None,
    ):
        if acting_audio is not None and diffusion_steps == 0:
            raise ValueError(
                "PersonaPalette needs Seed-VC to use acting_audio. "
                "Set diffusion_steps to 1 or more (30 to 50 is a good start), or disconnect acting_audio."
            )
        input_audio = normalize_audio(audio)
        acting = normalize_audio(acting_audio) if acting_audio is not None else None
        axes = {
            "youth": youth,
            "brightness": brightness,
            "energy": energy,
            "softness": softness,
            "composure": composure,
        }
        dsp_params = build_dsp_params(axes)
        dsp_audio = apply_persona_dsp(input_audio, dsp_params)

        if diffusion_steps == 0:
            persona_audio = dsp_audio
            seedvc_info = {"bypassed": True, "diffusion_steps": 0}
        else:
            seedvc = SeedVCWrapper()
            voice_reference = dsp_audio
            if acting is not None:
                voice_reference = trim_start(dsp_audio, voice_reference_seconds(acting.duration_sec))
            persona_audio = seedvc.convert(
                source_audio=input_audio if acting is None else acting,
                target_audio=voice_reference,
                similarity_cfg=similarity_cfg,
                intelligibility_cfg=intelligibility_cfg,
                convert_style=CONVERT_STYLE,
                diffusion_steps=diffusion_steps,
            )
            seedvc_info = {
                "bypassed": False,
                "model_dir": str(seedvc.model_dir),
                "similarity_cfg": similarity_cfg,
                "intelligibility_cfg": intelligibility_cfg,
                "diffusion_steps": diffusion_steps,
                "convert_style": CONVERT_STYLE,
                "voice_reference_sec": round(voice_reference.duration_sec, 3),
            }

        metadata_json = build_metadata_json(
            input_audio=input_audio,
            dsp_audio=dsp_audio,
            output_audio=persona_audio,
            axes=axes,
            dsp_params=dsp_params,
            seedvc=seedvc_info,
            acting_audio=acting,
        )

        return io.NodeOutput(persona_audio.to_comfy(), dsp_audio.to_comfy(), metadata_json)


class IrodoriTTSRefConnector(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="IrodoriTTSRefConnector",
            display_name="Irodori-TTS Ref Connector",
            category=CATEGORY,
            inputs=[
                io.Audio.Input("persona_ref_audio", display_name="persona_ref_audio"),
                io.Boolean.Input("normalize_ref_audio", default=False),
                io.Float.Input("max_ref_seconds", default=30.0, min=1.0, max=120.0, step=1.0),
            ],
            outputs=[
                IO_IRODORI_REF_CONFIG.Output(display_name="irodori_ref_config"),
                IO_IRODORI_V2_REF_CONFIG.Output(display_name="irodori_v2_ref_config"),
            ],
        )

    @classmethod
    def execute(cls, persona_ref_audio, normalize_ref_audio, max_ref_seconds):
        audio = normalize_audio(persona_ref_audio)
        ref_wav = save_audio_to_temp_wav(audio, prefix="irodori_ref")
        ref_config = {
            "ref_wav": ref_wav,
            "ref_normalize_db": -16.0 if normalize_ref_audio else None,
            "ref_ensure_max": normalize_ref_audio,
            "max_ref_seconds": max_ref_seconds,
        }
        return io.NodeOutput(ref_config, ref_config)


class UnloadPersonaPalette(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="UnloadPersonaPalette",
            display_name="Unload PersonaPalette",
            category=CATEGORY,
            is_output_node=True,
            inputs=[
                io.Boolean.Input(
                    "unload_now",
                    default=False,
                    tooltip="Toggle true and queue this node to unload the cached PersonaPalette models.",
                ),
                IO_ANY.Input("trigger", optional=True),
            ],
            outputs=[
                IO_ANY.Output("trigger"),
            ],
        )

    @classmethod
    def execute(cls, unload_now, trigger=None):
        if bool(unload_now):
            unloaded = unload_seedvc_models()
            if unloaded:
                print("[PersonaPalette] Unloaded cached models and cleared device cache.")
            else:
                print("[PersonaPalette] No cached models were loaded; cleared device cache.")
        return io.NodeOutput(trigger)


NODE_CLASS_MAPPINGS = {
    "PersonaPalette": PersonaPalette,
    "IrodoriTTSRefConnector": IrodoriTTSRefConnector,
    "UnloadPersonaPalette": UnloadPersonaPalette,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PersonaPalette": "PersonaPalette",
    "IrodoriTTSRefConnector": "Irodori-TTS Ref Connector",
    "UnloadPersonaPalette": "Unload PersonaPalette",
}
