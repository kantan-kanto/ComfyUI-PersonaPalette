import sys

import numpy as np
import pytest
import torch


@pytest.fixture(scope="session")
def dsp(package):
    return sys.modules["personapalette.persona_palette.dsp"]


@pytest.fixture(scope="session")
def source(package, voice):
    return sys.modules["personapalette.persona_palette.audio_utils"].normalize_audio(voice)


@pytest.fixture(scope="session")
def render(dsp, source):
    return lambda **axes: dsp.apply_persona_dsp(source, dsp.build_dsp_params(axes))


@pytest.fixture(scope="session")
def pitch(dsp):
    """Median F0 in semitones and its spread."""

    def measure(audio):
        f0 = dsp._detect_f0(audio.waveform[0].double().numpy(), audio.sample_rate)
        semitones = 12 * np.log2(f0[f0 > 0] / 100)
        return np.median(semitones), np.percentile(semitones, 90) - np.percentile(semitones, 10)

    return measure


def band_db(audio, low, high):
    power = np.abs(np.fft.rfft(audio.waveform[0].numpy())) ** 2
    freqs = np.fft.rfftfreq(audio.waveform.shape[-1], 1 / audio.sample_rate)
    return 10 * np.log10(power[(freqs >= low) & (freqs < high)].sum())


def test_all_axes_zero_returns_source_unchanged(render, source):
    assert torch.equal(render().waveform, source.waveform)


def test_period_edit_without_changes_reproduces_source(dsp, source):
    samples = source.waveform[0].double().numpy()
    track = dsp._track_pitch(samples, source.sample_rate)
    marks = dsp._find_period_marks(samples, source.sample_rate, track)
    result = dsp._psola(samples, track, marks, 0.0, 1.0, 1.0)
    np.testing.assert_allclose(result, samples, atol=1e-9)


@pytest.mark.parametrize("value", [1.0, 0.5, -1.0])
def test_youth_moves_pitch_and_keeps_length(render, source, pitch, value):
    result = render(youth=value)
    assert result.duration_sec == pytest.approx(source.duration_sec, abs=0.01)
    assert pitch(result)[0] - pitch(source)[0] == pytest.approx(1.33 * value, abs=0.3)


@pytest.mark.parametrize("value,tempo", [(1.0, 0.94), (-1.0, 1.10)])
def test_composure_changes_tempo_without_changing_pitch(render, source, pitch, value, tempo):
    result = render(composure=value)
    assert result.duration_sec == pytest.approx(source.duration_sec / tempo, abs=0.01)
    assert pitch(result)[0] == pytest.approx(pitch(source)[0], abs=0.3)


def test_energy_and_composure_change_intonation_range(render, source, pitch):
    original = pitch(source)[1]
    assert pitch(render(energy=1.0))[1] > original * 1.1
    assert pitch(render(composure=1.0))[1] < original * 0.9


def test_brightness_moves_treble_in_both_directions(render, source):
    def treble(audio):
        return band_db(audio, 2000, 5000) - band_db(audio, 300, 1000)

    assert treble(render(brightness=1.0)) > treble(source) + 1
    assert treble(render(brightness=-1.0)) < treble(source) - 1


def test_positive_softness_raises_lowest_harmonic(render, source):
    def lowest(audio):
        return band_db(audio, 150, 300) - band_db(audio, 330, 1200)

    assert lowest(render(softness=1.0)) > lowest(source) + 5


def test_loudness_matches_source(render, source):
    from torchaudio.functional import loudness

    result = render(energy=0.5, brightness=0.5)
    assert loudness(result.waveform, result.sample_rate).item() == pytest.approx(
        loudness(source.waveform, source.sample_rate).item(), abs=0.2
    )


def test_combined_axes_stay_within_limits(dsp):
    livelier = dsp.build_dsp_params({"brightness": 1, "energy": 1, "softness": -1, "composure": -1})
    calmer = dsp.build_dsp_params({"brightness": -1, "energy": -1, "composure": 1})
    assert livelier.intonation_scale == 1.5
    assert livelier.spectral_tilt_db_per_oct == 2.0
    assert calmer.intonation_scale == 0.6
    assert calmer.spectral_tilt_db_per_oct == -2.0


@pytest.mark.parametrize("sample_rate", [16000, 44100, 48000])
@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_silence_stays_finite_and_silent(dsp, source, sample_rate, sign):
    silent = type(source)(waveform=torch.zeros(1, sample_rate), sample_rate=sample_rate)
    axes = dict.fromkeys(("youth", "brightness", "energy", "softness", "composure"), sign)
    result = dsp.apply_persona_dsp(silent, dsp.build_dsp_params(axes)).waveform
    assert torch.isfinite(result).all()
    assert result.abs().max() < 1e-3


def test_missing_pyworld_names_the_package(render, monkeypatch):
    monkeypatch.setitem(sys.modules, "pyworld", None)
    with pytest.raises(RuntimeError, match="pyworld"):
        render(youth=1.0)
