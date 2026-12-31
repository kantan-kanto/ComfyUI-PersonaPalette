"""Persona DSP: edits the source waveform directly instead of re-synthesizing it.

Pitch, intonation and tempo move whole pitch periods of the original waveform
(PSOLA), Youth resamples it, and tone changes are filters. With every axis at
0 the waveform is returned unchanged.
"""

import math
from dataclasses import asdict, dataclass
from fractions import Fraction

import numpy as np
import torch
import torchaudio.functional as AF

from .audio_utils import AudioData, mono, peak_clip

F0_MIN_HZ = 80.0
F0_MAX_HZ = 900.0
FRAME_SEC = 0.005
MAX_INTONATION_DEVIATION = 0.7  # natural-log F0, about one octave
_EPS = 1e-6


@dataclass
class DspParams:
    voice_scale: float = 1.0
    pitch_shift_semitones: float = 0.0
    intonation_scale: float = 1.0
    tempo_ratio: float = 1.0
    spectral_tilt_db_per_oct: float = 0.0
    relaxed_voice_db: float = 0.0
    breath_noise: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    def needs_period_edit(self) -> bool:
        return any(
            abs(value) > _EPS
            for value in (
                self.voice_scale - 1.0,
                self.pitch_shift_semitones,
                self.intonation_scale - 1.0,
                self.tempo_ratio - 1.0,
            )
        )

    def needs_tone_edit(self) -> bool:
        return any(
            abs(value) > _EPS
            for value in (self.spectral_tilt_db_per_oct, self.relaxed_voice_db, self.breath_noise)
        )


@dataclass
class PitchTrack:
    voiced: np.ndarray
    log_f0: np.ndarray  # smoothed, interpolated through unvoiced frames
    deviation: np.ndarray  # distance from the speaker's mean, clipped
    hop: float  # samples per frame

    def frame(self, sample: float) -> int:
        return min(len(self.voiced) - 1, max(0, int(round(sample / self.hop))))


def build_dsp_params(axes: dict) -> DspParams:
    values = {
        name: max(-1.0, min(1.0, float(axes.get(name, 0.0))))
        for name in ("youth", "brightness", "energy", "softness", "composure")
    }
    youth, brightness, energy, softness, composure = values.values()

    def ratio(value: float, plus: float, minus: float) -> float:
        return (plus if value >= 0 else minus) ** abs(value)

    return DspParams(
        voice_scale=1.08**youth,
        pitch_shift_semitones=energy * 0.7,
        intonation_scale=max(
            0.6,
            min(1.5, ratio(brightness, 1.15, 0.87) * ratio(energy, 1.25, 0.8) * ratio(composure, 0.8, 1.2)),
        ),
        tempo_ratio=ratio(energy, 1.06, 0.97) * ratio(composure, 0.94, 1.10),
        spectral_tilt_db_per_oct=max(
            -2.0,
            min(2.0, brightness + energy * (0.8 if energy >= 0 else 1.0) + max(0.0, -softness)),
        ),
        relaxed_voice_db=max(0.0, softness) * 7.0,
        breath_noise=max(0.0, -energy) * 0.2,
    )


def apply_persona_dsp(audio: AudioData, params: DspParams) -> AudioData:
    source = mono(audio)
    period_edit = params.needs_period_edit()
    if not period_edit and not params.needs_tone_edit():
        return source

    sample_rate = source.sample_rate
    samples = source.waveform[0].numpy().astype(np.float64)
    track = None
    if period_edit or params.relaxed_voice_db > _EPS:
        track = _track_pitch(samples, sample_rate)

    result = samples
    if period_edit:
        result = _edit_periods(samples, sample_rate, track, params)
    if params.needs_tone_edit():
        result = _edit_tone(result, sample_rate, track, params)
    result = _match_loudness(result, samples, sample_rate)
    waveform = torch.from_numpy(result.astype(np.float32)).unsqueeze(0)
    return peak_clip(AudioData(waveform=waveform, sample_rate=sample_rate))


def _detect_f0(samples: np.ndarray, sample_rate: int) -> np.ndarray:
    """F0 in Hz every FRAME_SEC, 0 where unvoiced."""
    try:
        import pyworld
    except ImportError as exc:
        raise RuntimeError(
            "PersonaPalette needs the pyworld package. "
            "Install PersonaPalette requirements in the ComfyUI Python environment."
        ) from exc

    f0, _ = pyworld.harvest(
        np.ascontiguousarray(samples),
        sample_rate,
        f0_floor=F0_MIN_HZ,
        f0_ceil=F0_MAX_HZ,
        frame_period=FRAME_SEC * 1000.0,
    )
    return f0


def _track_pitch(samples: np.ndarray, sample_rate: int) -> PitchTrack:
    from scipy.ndimage import gaussian_filter1d, median_filter

    f0 = _detect_f0(samples, sample_rate)
    for index in np.flatnonzero(f0 > 0):
        window = f0[max(0, index - 60) : index + 61]
        distance = 12.0 * math.log2(f0[index] / np.median(window[window > 0]))
        if distance < -7.0 and abs(distance + 12.0) < 5.0:
            f0[index] *= 2.0  # one octave too low

    voiced = f0 > 0
    if not voiced.any():
        zeros = np.zeros(len(f0))
        return PitchTrack(voiced, zeros + math.log(200.0), zeros, sample_rate * FRAME_SEC)
    frames = np.arange(len(f0))
    log_f0 = np.interp(frames, frames[voiced], np.log(f0[voiced]))
    log_f0 = gaussian_filter1d(median_filter(log_f0, 9), 8)
    deviation = np.clip(
        log_f0 - np.log(f0[voiced]).mean(), -MAX_INTONATION_DEVIATION, MAX_INTONATION_DEVIATION
    )
    return PitchTrack(voiced, log_f0, deviation, sample_rate * FRAME_SEC)


def _find_period_marks(samples: np.ndarray, sample_rate: int, track: PitchTrack) -> np.ndarray:
    """Period boundaries: waveform-similarity tracking when voiced, fixed steps otherwise."""
    total = len(samples)
    step = max(1, int(track.hop))
    marks = [0]
    while marks[-1] < total - 1:
        mark = marks[-1]
        frame = track.frame(mark)
        if not track.voiced[frame]:
            marks.append(mark + step)
            continue
        period = sample_rate / math.exp(track.log_f0[frame])
        half = int(period / 2)
        low, high = int(period * 0.85), int(period * 1.15) + 1
        if mark < half or mark + high + half >= total:
            marks.append(mark + int(period))
            continue
        current = samples[mark - half : mark + half]
        candidates = np.lib.stride_tricks.sliding_window_view(
            samples[mark + low - half : mark + high + half], 2 * half
        )
        energy = np.sqrt((candidates**2).sum(axis=1) * (current @ current)) + 1e-9
        marks.append(mark + low + int(np.argmax((candidates @ current) / energy)))
    return np.asarray(marks)


def _edit_periods(
    samples: np.ndarray, sample_rate: int, track: PitchTrack, params: DspParams
) -> np.ndarray:
    # Youth: resampling moves pitch and formants together; the length it
    # changes is given back by the tempo of the period edit.
    scale = Fraction(params.voice_scale).limit_denominator(1000)
    marks = _find_period_marks(samples, sample_rate, track)
    result = _psola(
        samples,
        track,
        marks,
        params.pitch_shift_semitones,
        params.intonation_scale,
        params.tempo_ratio / float(scale),
    )
    if scale != 1:
        from scipy.signal import resample_poly

        result = resample_poly(result, scale.denominator, scale.numerator)
    return result


def _psola(
    samples: np.ndarray,
    track: PitchTrack,
    marks: np.ndarray,
    semitones: float,
    intonation: float,
    tempo: float,
) -> np.ndarray:
    length = int(len(samples) / tempo)
    margin = int(np.diff(marks).max()) + 1
    # Run past the end on silence so that the last real period is complete.
    samples = np.pad(samples, (0, 2 * margin))
    marks = np.concatenate((marks, marks[-1] + margin * np.arange(1, 5)))
    output = np.zeros(length + 3 * margin)
    weight = np.zeros(length + 3 * margin)
    pitch = semitones * math.log(2.0) / 12.0
    position = 0.0
    while position < length + margin:
        source = position * tempo
        index = int(np.clip(np.searchsorted(marks, source), 1, len(marks) - 2))
        if abs(marks[index - 1] - source) < abs(marks[index] - source):
            index -= 1
        mark = marks[index]
        left = mark - marks[index - 1] if index else 0
        right = marks[index + 1] - mark
        window = np.concatenate(
            (
                0.5 - 0.5 * np.cos(np.pi * np.arange(left) / max(left, 1)),
                0.5 + 0.5 * np.cos(np.pi * np.arange(right) / right),
            )
        )
        grain = samples[mark - left : mark + right]
        window = window[: len(grain)]
        start = int(round(position)) - left
        skip = max(0, -start)
        stop = min(start + len(grain), len(output))
        count = stop - start
        output[start + skip : stop] += (grain * window)[skip:count]
        weight[start + skip : stop] += window[skip:count]

        frame = track.frame(mark)
        if track.voiced[frame]:
            position += right / math.exp((intonation - 1.0) * track.deviation[frame] + pitch)
        else:
            position += right
    return (output / np.maximum(weight, 0.5))[:length]


def _edit_tone(
    samples: np.ndarray, sample_rate: int, track: PitchTrack | None, params: DspParams
) -> np.ndarray:
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import istft, stft

    n_fft = 2 ** round(math.log2(sample_rate * 0.043))
    options = {"fs": sample_rate, "nperseg": n_fft, "noverlap": n_fft * 3 // 4}
    freqs, times, spectrum = stft(samples, **options)
    gain_db = (
        params.spectral_tilt_db_per_oct * np.log2(np.clip(freqs, 200.0, 10000.0) / 1000.0)
    )[:, None] * np.ones((1, len(times)))
    if params.relaxed_voice_db > _EPS:
        gain_db += params.relaxed_voice_db * _relaxed_voice_curve(freqs, times, track, params)
    gain = 10.0 ** (gain_db / 20.0)
    edited = spectrum * gain

    if params.breath_noise > _EPS:
        # Spectral envelope from the low part of the cepstrum.
        cepstrum = np.fft.irfft(np.log(np.abs(spectrum) + 1e-7), axis=0)
        keep = int(sample_rate * 0.0013)
        cepstrum[keep : -keep + 1] = 0.0
        envelope = np.exp(gaussian_filter1d(np.fft.rfft(cepstrum, axis=0).real, 1.5, axis=1))
        noise = stft(np.random.default_rng(0).standard_normal(len(samples)), **options)[2]
        noise /= np.abs(noise).mean()
        high = np.clip((freqs - 1500.0) / 3500.0, 0.0, 1.0)[:, None]
        edited = edited + noise * envelope * gain * params.breath_noise * high

    return istft(edited, **options)[1][: len(samples)]


def _relaxed_voice_curve(
    freqs: np.ndarray, times: np.ndarray, track: PitchTrack, params: DspParams
) -> np.ndarray:
    """+1 at the lowest harmonic and about -0.6 at harmonics 2-5, following the pitch."""
    from scipy.ndimage import gaussian_filter1d

    frames = np.arange(len(track.voiced))
    source_frames = times * params.tempo_ratio / FRAME_SEC
    log_f0 = (
        track.log_f0
        + (params.intonation_scale - 1.0) * track.deviation
        + params.pitch_shift_semitones * math.log(2.0) / 12.0
        + math.log(params.voice_scale)
    )
    f0 = np.exp(np.interp(source_frames, frames, log_f0))
    voiced = np.interp(source_frames, frames, gaussian_filter1d(track.voiced.astype(float), 3))
    octaves = np.log2(np.maximum(freqs[:, None], 1.0) / f0[None])
    lowest = 1.0 / (1.0 + np.exp((octaves - 0.5) * 12.0))
    next_harmonics = (1.0 - lowest) / (1.0 + np.exp((octaves - 2.5) * 5.0))
    return (lowest - 0.6 * next_harmonics) * voiced


def _match_loudness(samples: np.ndarray, reference: np.ndarray, sample_rate: int) -> np.ndarray:
    """Give the result the source's perceived loudness, so an axis never just sounds louder."""
    level, target = (
        AF.loudness(torch.from_numpy(value.astype(np.float32)).unsqueeze(0), sample_rate).item()
        for value in (samples, reference)
    )
    if not (math.isfinite(level) and math.isfinite(target)):
        return samples
    return samples * 10.0 ** ((target - level) / 20.0)
