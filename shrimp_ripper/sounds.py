import logging
import threading
import wave

import numpy as np
import sounddevice as sd

from shrimp_ripper.utils import get_resource_path

LOGGER = logging.getLogger(__name__)

# The source file (Kenney "Interface Sounds", CC0) is mastered near full
# scale; normalize to that same level. Actual loudness is then controlled by
# the user's volume setting (see play_posture_tone), not by this constant.
MAX_PEAK = 0.9

_tone = None
_sample_rate = None
_lock = threading.Lock()


def _load_tone():
    global _tone, _sample_rate
    if _tone is not None:
        return _tone, _sample_rate

    path = get_resource_path("shrimp_ripper/audio/posture_tone.wav")
    with wave.open(path, "rb") as wav_file:
        sample_rate = wav_file.getframerate()
        channels = wav_file.getnchannels()
        raw = wav_file.readframes(wav_file.getnframes())

    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels)

    peak = np.abs(samples).max()
    if peak > 0:
        samples = samples * (MAX_PEAK / peak)

    _tone = samples
    _sample_rate = sample_rate
    return _tone, _sample_rate


def play_posture_tone(volume: float = 1.0):
    tone, sample_rate = _load_tone()
    volume = max(0.0, min(1.0, volume))
    try:
        with _lock:
            sd.play(tone * volume, sample_rate)
    except Exception:
        LOGGER.debug("Could not play auditory mode tone", exc_info=True)
