from dataclasses import dataclass, asdict

import torch
import torch.nn.functional as F
import torchaudio.functional as AF

from .audio_utils import AudioData, mono, peak_clip, time_stretch_linear


@dataclass
class DspParams:
    pitch_shift_semitones: float = 0.0
    formant_shift_ratio: float = 0.0
    high_shelf_6k_db: float = 0.0
    presence_3k_db: float = 0.0
    spectral_tilt_db_per_oct: float = 0.0
    tempo_ratio: float = 1.0
    loudness_gain_db: float = 0.0
    compressor_ratio: float = 1.0
    compressor_threshold_dbfs: float = -18.0
    compressor_mix: float = 0.0
    transient_emphasis: float = 0.0
    attack_smoothing: float = 0.0
    air_band_10k_db: float = 0.0
    breath_noise_blend: float = 0.0
    denoise_amount: float = 0.0
    f0_deviation_scale: float = 1.0
    tail_deemphasis_db: float = 0.0
    tail_shorten_ratio: float = 1.0

    def to_dict(self) -> dict:
        return asdict(self)


def build_dsp_params(axes: dict, strength: float = 1.0) -> DspParams:
    strength = max(0.0, float(strength))
    younger = float(axes.get("younger", 0.0)) * strength
    younger_positive = max(0.0, younger) * 0.4
    younger_negative = min(0.0, younger)
    younger = younger_positive + younger_negative
    brighter = float(axes.get("brighter", 0.0)) * strength
    energetic = float(axes.get("energetic", 0.0)) * strength
    energetic_positive = max(0.0, energetic) * 0.5
    energetic_negative = min(0.0, energetic)
    softer = float(axes.get("softer", 0.0)) * strength
    intellectual = float(axes.get("intellectual", 0.0)) * strength
    intellectual_positive = max(0.0, intellectual)
    intellectual_tempo = (
        -0.015 - intellectual_positive * 0.015
        if intellectual > 0.0
        else -intellectual * 0.02
    )
    intellectual_transient = (
        0.05 + intellectual_positive * 0.10
        if intellectual > 0.0
        else intellectual * 0.10
    )

    params = DspParams(
        pitch_shift_semitones=younger * 1.0,
        formant_shift_ratio=younger * 0.01,
        high_shelf_6k_db=brighter * 0.8 + softer * -2.0,
        presence_3k_db=brighter * 0.3 + softer * -1.0 + intellectual * 1.5,
        spectral_tilt_db_per_oct=softer * -1.2,
        tempo_ratio=1.0 + energetic_positive * 0.025 + energetic_negative * 0.01 + intellectual_tempo,
        loudness_gain_db=energetic_positive * 1.0 + energetic_negative * 0.6,
        compressor_ratio=1.0 + energetic_positive * 1.0,
        compressor_threshold_dbfs=-18.0,
        compressor_mix=max(0.0, energetic_positive * 0.35),
        transient_emphasis=energetic_positive * 0.12 + energetic_negative * 0.05 + brighter * 0.05 + intellectual_transient,
        attack_smoothing=max(0.0, -brighter * 0.03),
        air_band_10k_db=0.0,
        breath_noise_blend=0.0,
        denoise_amount=max(0.0, (intellectual - 0.3) * 0.08),
        f0_deviation_scale=1.0 - intellectual * 0.10,
        tail_deemphasis_db=energetic_positive * 1.0 + energetic_negative * 4.0,
        tail_shorten_ratio=1.0 - min(0.12, intellectual_positive * 0.03),
    )

    return params


def apply_persona_dsp(audio: AudioData, params: DspParams) -> AudioData:
    result = mono(audio)
    result = _denoise(result, params.denoise_amount)
    result = _pitch_formant_shift_approx(result, params.pitch_shift_semitones, params.formant_shift_ratio)
    result = time_stretch_linear(result, params.tempo_ratio)
    result = _shorten_segment_tails(result, params.tail_shorten_ratio)
    result = _fft_tone(result, params)
    result = _transient_process(result, params.transient_emphasis, params.attack_smoothing)
    result = _compress(result, params.compressor_threshold_dbfs, params.compressor_ratio, params.compressor_mix)
    result = _breath_noise(result, params.breath_noise_blend)
    result = _gain(result, params.loudness_gain_db)
    result = _tail_deemphasis(result, params.tail_deemphasis_db)
    return peak_clip(result)


def _denoise(audio: AudioData, amount: float) -> AudioData:
    if amount <= 0:
        return audio
    kernel = max(3, int(audio.sample_rate * 0.001) | 1)
    smoothed = F.avg_pool1d(audio.waveform.unsqueeze(0), kernel_size=kernel, stride=1, padding=kernel // 2).squeeze(0)
    waveform = audio.waveform * (1.0 - amount) + smoothed * amount
    return AudioData(waveform=waveform, sample_rate=audio.sample_rate)


def _pitch_formant_shift_approx(audio: AudioData, semitones: float, formant_ratio: float) -> AudioData:
    if abs(semitones) < 1e-4 and abs(formant_ratio) < 1e-4:
        return audio
    samples = audio.waveform.shape[-1]

    pitched = audio.waveform
    if abs(semitones) >= 1e-4:
        pitched = AF.pitch_shift(pitched, sample_rate=audio.sample_rate, n_steps=semitones)
        if pitched.shape[-1] < samples:
            pitched = F.pad(pitched, (0, samples - pitched.shape[-1]))
        elif pitched.shape[-1] > samples:
            pitched = pitched[:, :samples]

    if abs(formant_ratio) > 1e-4:
        pitched = _formant_shift_envelope(pitched, audio.sample_rate, formant_ratio)
    return AudioData(waveform=pitched, sample_rate=audio.sample_rate)


def _formant_shift_envelope(waveform: torch.Tensor, sample_rate: int, formant_ratio: float) -> torch.Tensor:
    samples = waveform.shape[-1]
    if samples < 32:
        return waveform

    shift = max(0.70, min(1.30, 1.0 + float(formant_ratio)))
    target_window = max(512, int(round(sample_rate * 0.046)))
    n_fft = min(4096, 2 ** int((target_window - 1).bit_length()))
    if samples < n_fft:
        n_fft = 2 ** int(max(5, samples - 1).bit_length())
    hop_length = max(1, n_fft // 4)
    win_length = n_fft
    window = torch.hann_window(win_length, dtype=waveform.dtype, device=waveform.device)

    stft = torch.stft(
        waveform,
        n_fft=n_fft,
        hop_length=hop_length,
        win_length=win_length,
        window=window,
        center=True,
        return_complex=True,
    )

    magnitude = stft.abs().clamp_min(1e-7)
    log_magnitude = torch.log(magnitude)
    envelope = _smooth_frequency_envelope(log_magnitude, sample_rate, n_fft).exp().clamp_min(1e-7)

    bins = envelope.shape[-2]
    source_positions = torch.arange(bins, dtype=waveform.dtype, device=waveform.device) / shift
    shifted_envelope = _sample_frequency_envelope(envelope, source_positions)
    formant_gain = (shifted_envelope / envelope).clamp(0.5, 2.0)
    formant_gain = 1.0 + (formant_gain - 1.0) * 0.35

    shifted = stft * formant_gain
    return torch.istft(
        shifted,
        n_fft=n_fft,
        hop_length=hop_length,
        win_length=win_length,
        window=window,
        center=True,
        length=samples,
    )


def _smooth_frequency_envelope(log_magnitude: torch.Tensor, sample_rate: int, n_fft: int) -> torch.Tensor:
    bins = log_magnitude.shape[-2]
    hz_per_bin = sample_rate / n_fft
    kernel = int(round(700.0 / max(hz_per_bin, 1.0))) | 1
    kernel = max(9, min(kernel, bins if bins % 2 == 1 else bins - 1))
    if kernel < 3:
        return log_magnitude

    flattened = log_magnitude.movedim(-2, -1).reshape(-1, 1, bins)
    smoothed = F.avg_pool1d(flattened, kernel_size=kernel, stride=1, padding=kernel // 2)
    return smoothed.reshape(*log_magnitude.movedim(-2, -1).shape).movedim(-1, -2)


def _sample_frequency_envelope(envelope: torch.Tensor, positions: torch.Tensor) -> torch.Tensor:
    max_index = envelope.shape[-2] - 1
    positions = positions.clamp(0.0, float(max_index))
    lower = positions.floor().to(dtype=torch.long)
    upper = torch.clamp(lower + 1, max=max_index)
    weight = (positions - lower.to(dtype=positions.dtype)).view(1, -1, 1)

    lower_values = envelope.index_select(-2, lower)
    upper_values = envelope.index_select(-2, upper)
    return lower_values * (1.0 - weight) + upper_values * weight


def _fft_tone(audio: AudioData, params: DspParams) -> AudioData:
    waveform = audio.waveform
    samples = waveform.shape[-1]
    freqs = torch.fft.rfftfreq(samples, d=1.0 / audio.sample_rate)
    response_db = torch.zeros_like(freqs)

    response_db += torch.clamp((freqs - 6000.0) / 4000.0, 0.0, 1.0) * params.high_shelf_6k_db
    response_db += torch.exp(-0.5 * ((freqs - 3000.0) / 1000.0) ** 2) * params.presence_3k_db
    response_db += torch.exp(-0.5 * ((freqs - 10000.0) / 2500.0) ** 2) * params.air_band_10k_db

    safe_freqs = torch.clamp(freqs, min=125.0)
    octaves = torch.log2(safe_freqs / 1000.0)
    response_db += octaves * params.spectral_tilt_db_per_oct

    gain = torch.pow(10.0, response_db / 20.0)
    spectrum = torch.fft.rfft(waveform, dim=-1)
    processed = torch.fft.irfft(spectrum * gain, n=samples, dim=-1)
    return AudioData(waveform=processed, sample_rate=audio.sample_rate)


def _transient_process(audio: AudioData, emphasis: float, smoothing: float) -> AudioData:
    if abs(emphasis) < 1e-4 and smoothing <= 0:
        return audio
    kernel = max(3, int(audio.sample_rate * 0.003) | 1)
    smooth = F.avg_pool1d(audio.waveform.unsqueeze(0), kernel_size=kernel, stride=1, padding=kernel // 2).squeeze(0)
    transient = audio.waveform - smooth
    waveform = smooth * smoothing + audio.waveform * (1.0 - smoothing)
    waveform = waveform + transient * emphasis
    return AudioData(waveform=waveform, sample_rate=audio.sample_rate)


def _compress(audio: AudioData, threshold_dbfs: float, ratio: float, mix: float) -> AudioData:
    if mix <= 0 or ratio <= 1.0:
        return audio
    eps = 1e-7
    abs_wave = audio.waveform.abs().clamp_min(eps)
    db = 20.0 * torch.log10(abs_wave)
    over = torch.clamp(db - threshold_dbfs, min=0.0)
    gain_reduction_db = over * (1.0 - 1.0 / ratio)
    gain = torch.pow(10.0, -gain_reduction_db / 20.0)
    compressed = audio.waveform * gain
    waveform = audio.waveform * (1.0 - mix) + compressed * mix
    return AudioData(waveform=waveform, sample_rate=audio.sample_rate)


def _breath_noise(audio: AudioData, blend: float) -> AudioData:
    if blend <= 0:
        return audio
    noise = torch.randn_like(audio.waveform) * audio.waveform.abs().mean().clamp_min(0.005)
    noise_audio = AudioData(waveform=noise, sample_rate=audio.sample_rate)
    airy = _fft_tone(noise_audio, DspParams(high_shelf_6k_db=6.0, air_band_10k_db=4.0))
    return AudioData(waveform=audio.waveform + airy.waveform * blend, sample_rate=audio.sample_rate)


def _gain(audio: AudioData, db: float) -> AudioData:
    if abs(db) < 1e-4:
        return audio
    return AudioData(waveform=audio.waveform * (10.0 ** (db / 20.0)), sample_rate=audio.sample_rate)


def _tail_deemphasis(audio: AudioData, db: float, tail_ratio: float = 0.50) -> AudioData:
    if abs(db) < 1e-4:
        return audio
    samples = audio.waveform.shape[-1]
    segments = _detect_voice_segments(audio.waveform, audio.sample_rate)
    if not segments:
        segments = [(0, samples)]

    waveform = audio.waveform.clone()
    for segment_start, segment_end in segments:
        segment_samples = segment_end - segment_start
        if segment_samples <= 0:
            continue
        tail_samples = max(1, int(round(segment_samples * tail_ratio)))
        tail_start = max(segment_start, segment_end - tail_samples)
        tail_len = segment_end - tail_start

        curve = torch.linspace(0.0, 1.0, tail_len, dtype=audio.waveform.dtype, device=audio.waveform.device)
        curve = curve * curve * (3.0 - 2.0 * curve)
        gain_db = curve * db
        gain = torch.pow(10.0, gain_db / 20.0).unsqueeze(0)

        waveform[..., tail_start:segment_end] = waveform[..., tail_start:segment_end] * gain
    return AudioData(waveform=waveform, sample_rate=audio.sample_rate)


def _shorten_segment_tails(audio: AudioData, shorten_ratio: float, tail_ratio: float = 0.30) -> AudioData:
    if shorten_ratio >= 0.999:
        return audio
    shorten_ratio = max(0.75, min(1.0, float(shorten_ratio)))
    samples = audio.waveform.shape[-1]
    segments = _detect_voice_segments(audio.waveform, audio.sample_rate)
    if not segments:
        segments = [(0, samples)]

    pieces = []
    cursor = 0
    for segment_start, segment_end in segments:
        segment_start = max(cursor, segment_start)
        segment_end = max(segment_start, segment_end)
        segment_samples = segment_end - segment_start
        if segment_samples <= 0:
            continue

        tail_samples = max(1, int(round(segment_samples * tail_ratio)))
        tail_start = max(segment_start, segment_end - tail_samples)
        if tail_start > cursor:
            pieces.append(audio.waveform[..., cursor:tail_start])

        tail = audio.waveform[..., tail_start:segment_end]
        if tail.shape[-1] >= 4:
            target_tail_samples = max(1, int(round(tail.shape[-1] * shorten_ratio)))
            tail = F.interpolate(
                tail.unsqueeze(0),
                size=target_tail_samples,
                mode="linear",
                align_corners=False,
            ).squeeze(0)
        pieces.append(tail)
        cursor = segment_end

    if cursor < samples:
        pieces.append(audio.waveform[..., cursor:])
    if not pieces:
        return audio
    return AudioData(waveform=torch.cat(pieces, dim=-1), sample_rate=audio.sample_rate)


def _detect_voice_segments(waveform: torch.Tensor, sample_rate: int) -> list[tuple[int, int]]:
    mono_wave = waveform.mean(dim=0, keepdim=True)
    frame_size = max(1, int(round(sample_rate * 0.02)))
    hop_size = max(1, int(round(sample_rate * 0.01)))
    if mono_wave.shape[-1] < frame_size:
        return [(0, mono_wave.shape[-1])]

    frames = mono_wave.unfold(-1, frame_size, hop_size)
    rms = torch.sqrt(torch.mean(frames.pow(2), dim=-1) + 1e-9).squeeze(0)
    peak = rms.max().item()
    if peak <= 1e-5:
        return []

    threshold = max(peak * 0.08, 0.003)
    voiced = rms > threshold
    min_gap_frames = max(1, int(round(0.12 / 0.01)))
    min_segment_frames = max(1, int(round(0.18 / 0.01)))

    segments = []
    start_frame = None
    last_voiced_frame = None
    for index, is_voiced in enumerate(voiced.tolist()):
        if is_voiced:
            if start_frame is None:
                start_frame = index
            last_voiced_frame = index
        elif start_frame is not None and last_voiced_frame is not None:
            if index - last_voiced_frame > min_gap_frames:
                if last_voiced_frame - start_frame + 1 >= min_segment_frames:
                    segments.append((start_frame * hop_size, min(mono_wave.shape[-1], last_voiced_frame * hop_size + frame_size)))
                start_frame = None
                last_voiced_frame = None

    if start_frame is not None and last_voiced_frame is not None:
        if last_voiced_frame - start_frame + 1 >= min_segment_frames:
            segments.append((start_frame * hop_size, min(mono_wave.shape[-1], last_voiced_frame * hop_size + frame_size)))

    return segments
