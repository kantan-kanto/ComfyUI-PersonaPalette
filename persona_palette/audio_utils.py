import math
import re
import wave
from dataclasses import dataclass
from pathlib import Path

import folder_paths
import torch
import torch.nn.functional as F


@dataclass
class AudioData:
    waveform: torch.Tensor
    sample_rate: int

    @property
    def duration_sec(self) -> float:
        return float(self.waveform.shape[-1]) / float(self.sample_rate)

    @property
    def channels(self) -> int:
        return int(self.waveform.shape[-2])

    def to_comfy(self) -> dict:
        waveform = self.waveform
        if waveform.dim() == 2:
            waveform = waveform.unsqueeze(0)
        return {"waveform": waveform, "sample_rate": self.sample_rate}


def normalize_audio(audio) -> AudioData:
    if not isinstance(audio, dict):
        raise ValueError("PersonaPalette expected ComfyUI AUDIO dict input.")
    if "waveform" not in audio or "sample_rate" not in audio:
        raise ValueError("PersonaPalette AUDIO input must contain waveform and sample_rate.")

    waveform = audio["waveform"]
    sample_rate = int(audio["sample_rate"])
    if sample_rate <= 0:
        raise ValueError("PersonaPalette AUDIO sample_rate must be greater than 0.")
    if not torch.is_tensor(waveform):
        waveform = torch.as_tensor(waveform)

    waveform = waveform.detach().to(dtype=torch.float32, device="cpu")
    if waveform.numel() == 0:
        raise ValueError("PersonaPalette AUDIO waveform is empty.")

    if waveform.dim() == 1:
        waveform = waveform.unsqueeze(0)
    elif waveform.dim() == 3:
        waveform = waveform[0]
    elif waveform.dim() != 2:
        raise ValueError(f"PersonaPalette unsupported waveform shape: {tuple(waveform.shape)}")

    if waveform.shape[0] > waveform.shape[1] and waveform.shape[1] <= 8:
        waveform = waveform.transpose(0, 1)

    waveform = torch.nan_to_num(waveform, nan=0.0, posinf=0.0, neginf=0.0)
    peak = waveform.abs().max().item()
    if peak > 1.0:
        waveform = waveform / peak

    audio_data = AudioData(waveform=waveform.clamp(-1.0, 1.0), sample_rate=sample_rate)
    if audio_data.duration_sec < 1.0:
        raise ValueError("PersonaPalette input audio must be at least 1.0 second.")
    return audio_data


def mono(audio: AudioData) -> AudioData:
    waveform = audio.waveform
    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)
    return AudioData(waveform=waveform, sample_rate=audio.sample_rate)


def resample_linear(audio: AudioData, target_sample_rate: int) -> AudioData:
    if audio.sample_rate == target_sample_rate:
        return audio
    if target_sample_rate <= 0:
        raise ValueError("target_sample_rate must be greater than 0.")
    samples = audio.waveform.shape[-1]
    target_samples = max(1, int(round(samples * target_sample_rate / audio.sample_rate)))
    waveform = F.interpolate(
        audio.waveform.unsqueeze(0),
        size=target_samples,
        mode="linear",
        align_corners=False,
    ).squeeze(0)
    return AudioData(waveform=waveform, sample_rate=target_sample_rate)


def time_stretch_linear(audio: AudioData, tempo_ratio: float) -> AudioData:
    if math.isclose(tempo_ratio, 1.0, rel_tol=1e-4, abs_tol=1e-4):
        return audio
    samples = audio.waveform.shape[-1]
    stretched_samples = max(1, int(round(samples / tempo_ratio)))
    waveform = F.interpolate(
        audio.waveform.unsqueeze(0),
        size=stretched_samples,
        mode="linear",
        align_corners=False,
    ).squeeze(0)
    return AudioData(waveform=waveform, sample_rate=audio.sample_rate)


def peak_clip(audio: AudioData, normalize_peak: float = 0.98) -> AudioData:
    waveform = torch.nan_to_num(audio.waveform, nan=0.0, posinf=0.0, neginf=0.0)
    peak = waveform.abs().max().item()
    if peak > normalize_peak and peak > 0:
        waveform = waveform * (normalize_peak / peak)
    return AudioData(waveform=waveform.clamp(-1.0, 1.0), sample_rate=audio.sample_rate)


def save_audio_to_temp_wav(audio: AudioData, prefix: str, directory: str | Path | None = None) -> str:
    if directory is None:
        output_dir = folder_paths.get_output_directory()
        full_output_folder, filename, counter, _subfolder, _ = folder_paths.get_save_image_path(
            f"PersonaPalette/{prefix}",
            output_dir,
        )
        path = Path(full_output_folder) / f"{filename}_{counter:05}_.wav"
    else:
        safe_prefix = re.sub(r"[^A-Za-z0-9_.-]+", "_", prefix).strip("._") or "audio"
        path = Path(directory) / f"{safe_prefix}.wav"

    waveform = mono(peak_clip(audio)).waveform.squeeze(0)
    pcm = (waveform.clamp(-1.0, 1.0) * 32767.0).round().to(torch.int16).numpy()
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(audio.sample_rate)
        wav.writeframes(pcm.tobytes())
    return str(path)
