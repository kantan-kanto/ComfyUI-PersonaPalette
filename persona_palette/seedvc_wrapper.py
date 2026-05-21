from pathlib import Path
from types import SimpleNamespace
import gc
import os
import sys
import tempfile
import threading

import folder_paths
import torch

from .audio_utils import AudioData, save_audio_to_temp_wav


_SEEDVC_EXECUTION_LOCK = threading.RLock()
_SEEDVC_ENV_KEYS = (
    "PERSONAPALETTE_SEEDVC_MODEL_DIR",
    "PERSONAPALETTE_WHISPER_SMALL_PATH",
    "PERSONAPALETTE_HUBERT_LARGE_PATH",
    "PERSONAPALETTE_BIGVGAN_PATH",
    "PERSONAPALETTE_SEEDVC_CONVERT_STYLE",
)


def _empty_torch_device_caches():
    try:
        from comfy import model_management

        model_management.soft_empty_cache()
    except Exception:
        pass

    try:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            if hasattr(torch.cuda, "ipc_collect"):
                torch.cuda.ipc_collect()
        if hasattr(torch, "xpu") and torch.xpu.is_available():
            torch.xpu.empty_cache()
        if hasattr(torch, "mps") and hasattr(torch.mps, "empty_cache"):
            torch.mps.empty_cache()
    except Exception:
        pass


def unload_seedvc_models():
    unloaded = False
    with _SEEDVC_EXECUTION_LOCK:
        module_names = ("inference_v2", "persona_palette.seedvc_runtime.inference_v2")
        for module_name in module_names:
            module = sys.modules.get(module_name)
            if module is None:
                continue
            wrapper = getattr(module, "vc_wrapper_v2", None)
            try:
                if wrapper is not None:
                    del wrapper
                    unloaded = True
            finally:
                module.vc_wrapper_v2 = None

        gc.collect()
        _empty_torch_device_caches()
    return unloaded


class SeedVCWrapper:
    def __init__(self):
        self.model_dir = self._resolve_model_dir()
        self._validate_model_dir()

    def convert(self, source_audio, target_audio, similarity_cfg, intelligibility_cfg, convert_style, diffusion_steps):
        self._validate_runtime()
        runtime_root = self._runtime_root()
        args = SimpleNamespace(
            ar_checkpoint_path=str(self._v2_file("ar_base.pth")),
            cfm_checkpoint_path=str(self._v2_file("cfm_small.pth")),
            diffusion_steps=int(diffusion_steps),
            length_adjust=1.0,
            compile=False,
            intelligibility_cfg_rate=float(intelligibility_cfg),
            similarity_cfg_rate=float(similarity_cfg),
            top_p=0.9,
            temperature=1.0,
            repetition_penalty=1.0,
            convert_style=bool(convert_style),
            anonymization_only=False,
        )

        with tempfile.TemporaryDirectory(prefix="personapalette_seedvc_") as temp_dir:
            source_path = save_audio_to_temp_wav(
                source_audio,
                prefix="personapalette_seedvc_source",
                directory=temp_dir,
            )
            target_path = save_audio_to_temp_wav(
                target_audio,
                prefix="personapalette_seedvc_target",
                directory=temp_dir,
            )

            with _SEEDVC_EXECUTION_LOCK:
                old_cwd = os.getcwd()
                old_env = {key: os.environ.get(key) for key in _SEEDVC_ENV_KEYS}
                sys.path.insert(0, str(runtime_root))
                try:
                    os.chdir(runtime_root)
                    self._set_local_hf_env()
                    os.environ["PERSONAPALETTE_SEEDVC_CONVERT_STYLE"] = "1" if bool(convert_style) else "0"
                    from inference_v2 import convert_voice_v2

                    converted = convert_voice_v2(source_path, target_path, args)
                finally:
                    os.chdir(old_cwd)
                    try:
                        sys.path.remove(str(runtime_root))
                    except ValueError:
                        pass
                    self._restore_env(old_env)

        if converted is None:
            raise RuntimeError("Seed-VC returned no audio.")
        sample_rate, waveform = converted
        waveform = torch.as_tensor(waveform, dtype=torch.float32).cpu()
        if waveform.dim() == 1:
            waveform = waveform.unsqueeze(0)
        elif waveform.dim() == 2 and waveform.shape[0] > waveform.shape[1]:
            waveform = waveform.transpose(0, 1)
        return AudioData(waveform=waveform.clamp(-1.0, 1.0), sample_rate=int(sample_rate))

    @staticmethod
    def _resolve_model_dir() -> Path:
        models_dir = getattr(folder_paths, "models_dir", None)
        if models_dir:
            return Path(models_dir) / "seedvc"
        return Path(__file__).resolve().parents[3] / "models" / "seedvc"

    @staticmethod
    def _runtime_root() -> Path:
        return Path(__file__).resolve().parent / "seedvc_runtime"

    def _set_local_hf_env(self):
        os.environ.setdefault("PERSONAPALETTE_SEEDVC_MODEL_DIR", str(self.model_dir))
        whisper_dir = self._find_hf_repo_dir("openai/whisper-small")
        hubert_dir = self._find_hf_repo_dir("facebook/hubert-large-ll60k")
        bigvgan_dir = self._find_hf_repo_dir("nvidia/bigvgan_v2_22khz_80band_256x")
        if whisper_dir.is_dir():
            os.environ.setdefault("PERSONAPALETTE_WHISPER_SMALL_PATH", str(whisper_dir))
        if hubert_dir.is_dir():
            os.environ.setdefault("PERSONAPALETTE_HUBERT_LARGE_PATH", str(hubert_dir))
        if bigvgan_dir.is_dir():
            os.environ.setdefault("PERSONAPALETTE_BIGVGAN_PATH", str(bigvgan_dir))

    @staticmethod
    def _restore_env(old_env: dict[str, str | None]):
        for key, value in old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _hf_repo_candidates(self, repo_id: str):
        owner, _, repo = repo_id.partition("/")
        hf_root = self.model_dir / "hf"
        candidates = [
            hf_root / repo_id.replace("/", "--"),
            hf_root / repo,
        ]
        if owner:
            candidates.append(hf_root / owner / repo)
        return candidates

    def _find_hf_repo_dir(self, repo_id: str) -> Path:
        for candidate in self._hf_repo_candidates(repo_id):
            if candidate.is_dir():
                return candidate
        return self._hf_repo_candidates(repo_id)[0]

    def _find_hf_file(self, repo_id: str, relative_path: str) -> Path:
        for candidate in self._hf_repo_candidates(repo_id):
            file_path = candidate / relative_path
            if file_path.is_file():
                return file_path
        return self._hf_repo_candidates(repo_id)[0] / relative_path

    def _v2_file(self, filename: str) -> Path:
        nested = self.model_dir / "v2" / filename
        if nested.is_file():
            return nested
        return self.model_dir / filename

    def _validate_model_dir(self):
        if not self.model_dir.is_dir():
            raise FileNotFoundError(
                "Seed-VC model files were not found. "
                "Please download Seed-VC files from https://huggingface.co/Plachta/Seed-VC/tree/main "
                "and place them under ComfyUI/models/seedvc/."
            )

        v2_files = {
            "ar_base.pth": self.model_dir / "v2" / "ar_base.pth",
            "cfm_small.pth": self.model_dir / "v2" / "cfm_small.pth",
        }
        flat_v2_files = {
            "ar_base.pth": self.model_dir / "ar_base.pth",
            "cfm_small.pth": self.model_dir / "cfm_small.pth",
        }
        has_v2 = all(path.is_file() for path in v2_files.values()) or all(
            path.is_file() for path in flat_v2_files.values()
        )
        if not has_v2:
            missing = ", ".join(v2_files.keys())
            raise FileNotFoundError(
                "Seed-VC V2 checkpoint files were not found. "
                f"PersonaPalette Phase 1 expects {missing} from https://huggingface.co/Plachta/Seed-VC/tree/main/v2. "
                "Place them under ComfyUI/models/seedvc/v2/."
            )

        missing_hf = []
        if not self._find_hf_repo_dir("openai/whisper-small").is_dir():
            missing_hf.append("hf/whisper-small or hf/openai--whisper-small")
        if not self._find_hf_repo_dir("facebook/hubert-large-ll60k").is_dir():
            missing_hf.append("hf/hubert-large-ll60k or hf/facebook--hubert-large-ll60k")
        if not self._find_hf_file("Plachta/ASTRAL-quantization", "bsq32/bsq32_light.pth").is_file():
            missing_hf.append("hf/ASTRAL-quantization/bsq32/bsq32_light.pth")
        if not self._find_hf_file("Plachta/ASTRAL-quantization", "bsq2048/bsq2048_light.pth").is_file():
            missing_hf.append("hf/ASTRAL-quantization/bsq2048/bsq2048_light.pth")
        if not self._find_hf_file("funasr/campplus", "campplus_cn_common.bin").is_file():
            missing_hf.append("hf/campplus/campplus_cn_common.bin")
        bigvgan_dir = self._find_hf_repo_dir("nvidia/bigvgan_v2_22khz_80band_256x")
        if not (bigvgan_dir / "config.json").is_file() or not (bigvgan_dir / "bigvgan_generator.pt").is_file():
            missing_hf.append("hf/bigvgan_v2_22khz_80band_256x/{config.json,bigvgan_generator.pt}")
        if missing_hf:
            raise FileNotFoundError(
                "Seed-VC auxiliary Hugging Face files are missing under ComfyUI/models/seedvc/: "
                + ", ".join(missing_hf)
            )

    @staticmethod
    def _validate_runtime():
        runtime_root = SeedVCWrapper._runtime_root()
        required_paths = [
            runtime_root / "inference_v2.py",
            runtime_root / "configs" / "v2" / "vc_wrapper.yaml",
            runtime_root / "modules" / "v2" / "vc_wrapper.py",
        ]
        missing = [str(path) for path in required_paths if not path.exists()]
        if missing:
            raise RuntimeError("Seed-VC Python runtime files are missing: " + ", ".join(missing))

        missing_packages = []
        for package in (
            "hydra",
            "omegaconf",
            "librosa",
            "soundfile",
            "pydub",
            "transformers",
            "huggingface_hub",
            "munch",
            "torchaudio",
        ):
            try:
                __import__(package)
            except Exception:
                missing_packages.append(package)
        if missing_packages:
            raise RuntimeError(
                "Seed-VC Python dependencies are missing: "
                + ", ".join(missing_packages)
                + ". Install PersonaPalette requirements in the ComfyUI Python environment."
            )
