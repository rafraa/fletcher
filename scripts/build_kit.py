"""Build Fletcher's drum kit from Virtuosity Drums recordings.

Fetches the recordings listed in `RECORDINGS` into data/virtuosity-drums if they are missing, and
writes the finished kit to backend/src/fletcher/kit. Run it only to change the kit.
"""

import urllib.request
from pathlib import Path

import numpy as np
import soundfile

ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "data" / "virtuosity-drums"
KIT = ROOT / "backend" / "src" / "fletcher" / "kit"
COMMIT = "9f04cf9a734527edfbb0a4eee1f674e45bbf71bc"
URL = f"https://raw.githubusercontent.com/sfzinstruments/virtuosity_drums/{COMMIT}"

SNARE, TOM = (1, 6, 12, 18, 24, 30, 36), (1, 6, 11, 16)
OVERHEAD = "Samples/oh/{0}/oh_{0}_"

# For each voice: the recordings from soft to hard, each a mix of microphones and their volumes;
# how loud the voice is in the kit; and the longest it may ring, in seconds.
RECORDINGS = {
    "kick": (
        [
            {
                f"Samples/kickmic/kick/kickmic_kick_snon_vl{n}_rr1.flac": 1.0,
                f"{OVERHEAD.format('kick')}snon_vl{n}_rr1.flac": 2.0,
            }
            for n in range(1, 5)
        ],
        1.0,
        1.5,
    ),
    "snare": (
        [
            {
                f"Samples/snaremic/snare/snaremic_snare_center_vl{n}.flac": 0.7,
                f"{OVERHEAD.format('snare')}center_vl{n}.flac": 1.0,
            }
            for n in SNARE
        ],
        0.9,
        1.5,
    ),
    "closed hi-hat": (
        [{f"{OVERHEAD.format('hh')}closed_vl{n}_rr1.flac": 1.0} for n in range(1, 5)],
        0.4,
        0.6,
    ),
    "open hi-hat": (
        [{f"{OVERHEAD.format('hh')}open_vl{n}_rr1.flac": 1.0} for n in range(1, 5)],
        0.45,
        3.0,
    ),
    "low tom": (
        [{f"{OVERHEAD.format('ltom')}center_vl{n}.flac": 1.0} for n in TOM],
        0.8,
        2.0,
    ),
    "high tom": (
        [{f"{OVERHEAD.format('htom')}center_vl{n}.flac": 1.0} for n in TOM],
        0.7,
        1.5,
    ),
    "crash": (
        [{f"{OVERHEAD.format('crash')}crash_vl{n}_rr1.flac": 1.0} for n in range(1, 4)],
        0.5,
        5.0,
    ),
    "ride": (
        [{f"{OVERHEAD.format('ride')}ride_vl{n}_rr1.flac": 1.0} for n in range(1, 4)],
        0.4,
        3.0,
    ),
}


def read(name: str) -> tuple[np.ndarray, int]:
    path = SOURCE / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(f"{URL}/{name}", path)
    sound, rate = soundfile.read(path, always_2d=True)
    return np.broadcast_to(sound, (len(sound), 2)), rate


def mix(microphones: dict[str, float]) -> tuple[np.ndarray, int]:
    sounds = [(read(name), volume) for name, volume in microphones.items()]
    rate = sounds[0][0][1]
    length = min(len(sound) for (sound, _), _ in sounds)
    return sum(sound[:length] * volume for (sound, _), volume in sounds), rate


def trim(sound: np.ndarray, rate: int, longest: float) -> np.ndarray:
    """Start where the strike is first heard, and fade out once it has rung away."""
    level = np.abs(sound).max(axis=1)
    peak = level.max()
    start = max(0, int(np.argmax(level > peak * 0.1)) - round(0.001 * rate))
    end = min(
        int(np.flatnonzero(level > peak * 0.005)[-1]), start + round(longest * rate)
    )
    sound = sound[start:end].copy()
    fade_in, fade_out = round(0.0005 * rate), min(round(0.4 * rate), len(sound) // 2)
    sound[:fade_in] *= np.linspace(0, 1, fade_in)[:, np.newaxis]
    sound[-fade_out:] *= np.linspace(1, 0, fade_out)[:, np.newaxis] ** 2
    return sound


def pitch(sound: np.ndarray, rate: int) -> float:
    """The strongest low frequency, in hertz."""
    spectrum = np.abs(np.fft.rfft(sound.mean(axis=1), rate * 4))
    low, high = 50 * 4, 400 * 4
    return (low + int(np.argmax(spectrum[low:high]))) / 4


def raise_pitch(sound: np.ndarray, ratio: float) -> np.ndarray:
    """Play the sound faster by `ratio`, which raises its pitch by the same amount."""
    length = round(len(sound) / ratio)
    spectrum = np.fft.rfft(sound, axis=0)[: length // 2 + 1]
    return np.fft.irfft(spectrum, length, axis=0)


def main():
    KIT.mkdir(exist_ok=True)
    kit = {}
    for voice, (recordings, volume, longest) in RECORDINGS.items():
        kit[voice] = [
            (trim(sound, rate, longest), rate, volume)
            for sound, rate in map(mix, recordings)
        ]

    # The drummer's kit has two toms, so the mid tom is the low tom tuned halfway to the high one.
    low, high = (pitch(*kit[voice][-1][:2]) for voice in ("low tom", "high tom"))
    print(f"low tom {low:.0f} Hz, high tom {high:.0f} Hz")
    ratio = (high / low) ** 0.5
    kit["mid tom"] = [
        (raise_pitch(sound, ratio), rate, 0.75) for sound, rate, _ in kit["low tom"]
    ]

    for voice, sounds in kit.items():
        for number, (sound, rate, volume) in enumerate(sounds, start=1):
            # Every recording gets the same peak: the renderer sets the volume from the velocity.
            sound = sound * volume / np.abs(sound).max() * 0.98
            name = f"{voice.replace(' ', '-')}-{number}.flac"
            soundfile.write(KIT / name, sound, rate, subtype="PCM_16")


if __name__ == "__main__":
    main()
