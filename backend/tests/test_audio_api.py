"""Tests for audio rendering through the web API.

The test kit is made of single-sample clicks, so where a hit lands and how loud it is can be read
straight from the audio.
"""

import io
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

from fletcher.api import create_app

RATE = 48000


def click_kit(**tails):
    """One click per voice, and for voices named in `tails`, a steady tone of that many samples."""
    kit = {}
    for voice in (
        "kick",
        "snare",
        "closed hi-hat",
        "open hi-hat",
        "low tom",
        "mid tom",
        "high tom",
        "crash",
        "ride",
    ):
        sound = np.ones((tails.get(voice.replace(" ", "_").replace("-", "_"), 1), 2))
        kit[voice] = [sound]
    return kit


def hit(voice, step, velocity=100, microtiming=0.0):
    return {"voice": voice, "step": step, "velocity": velocity, "microtiming": microtiming}


def render(hits, tempo=120, bars=1, kit=None):
    client = TestClient(create_app(kit=kit or click_kit()))
    pattern = {"tempo": 97, "bars": bars, "hits": hits}
    response = client.post("/api/audio", json={"pattern": pattern, "tempo": tempo})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "audio/wav"
    with wave.open(io.BytesIO(response.content)) as wav:
        assert (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) == (RATE, 2, 2)
        audio = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").reshape(-1, 2) / 32767
    start = int(response.headers["x-loop-start"])
    end = int(response.headers["x-loop-end"])
    assert end <= len(audio)
    return audio, start, end


def seconds_of_clicks(audio):
    return (np.flatnonzero(np.abs(audio[:, 0]) > 0) / RATE).tolist()


def test_hits_land_on_their_step_plus_microtiming():
    # At 120 BPM a step lasts 0.125 s, so 0.2 of a step is 0.025 s.
    audio, start, end = render(
        [hit("kick", 0), hit("snare", 4, microtiming=0.2), hit("snare", 12, microtiming=-0.2)]
    )

    assert (end - start) / RATE == 2.0
    assert seconds_of_clicks(audio[start:end]) == pytest.approx([0.0, 0.525, 1.475], abs=1 / RATE)


def test_a_hit_ahead_of_the_first_step_is_heard_the_first_time_and_every_time_after():
    # 0.4 of a step ahead is 0.05 s at 120 BPM.
    audio, start, end = render([hit("kick", 0, microtiming=-0.4)])

    assert seconds_of_clicks(audio[:start])[0] == pytest.approx(
        start % (2 * RATE) / RATE - 0.05, abs=2 / RATE
    )
    assert seconds_of_clicks(audio[start:end]) == pytest.approx([1.95], abs=2 / RATE)


def test_a_sound_that_rings_past_the_end_carries_on_into_the_next_time_round():
    # The crash lasts 1 s and starts on the last step, 0.125 s before the end of the bar.
    audio, start, end = render([hit("crash", 15)], kit=click_kit(crash=RATE))

    loop = np.abs(audio[start:end, 0]) > 0
    assert np.count_nonzero(loop) == RATE
    assert loop[: round(0.875 * RATE)].all()
    assert loop[-round(0.125 * RATE) :].all()
    first_time = np.flatnonzero(np.abs(audio[:, 0]) > 0)[0] / RATE
    assert first_time == pytest.approx(0.0625 + 1.875, abs=2 / RATE)


def test_a_sound_longer_than_the_whole_loop_keeps_ringing():
    # One bar at 240 BPM lasts 1 s, and the crash rings for 2.5 s, so two or three overlap.
    audio, start, end = render([hit("crash", 0)], tempo=240, kit=click_kit(crash=RATE * 5 // 2))

    loop = audio[start:end, 0]
    assert loop[: RATE // 2 - 2] == pytest.approx(np.full(RATE // 2 - 2, loop[0]))
    assert loop[0] / loop[-1] == pytest.approx(1.5, abs=0.01)


def test_harder_hits_are_louder():
    steps = [hit("snare", i * 2, velocity=v) for i, v in enumerate((1, 20, 50, 80, 110, 127))]
    audio, start, end = render(steps)

    peaks = audio[start:end, 0][np.abs(audio[start:end, 0]) > 0]
    assert len(peaks) == 6
    assert (np.diff(peaks) > 0).all()


def test_harder_hits_use_a_harder_recording():
    left, right = np.array([[1.0, 0.0]]), np.array([[0.0, 1.0]])
    kit = click_kit() | {"snare": [left, right]}
    audio, start, end = render(
        [hit("snare", 0, velocity=30), hit("snare", 8, velocity=120)], kit=kit
    )

    soft, hard = audio[start], audio[start + RATE]
    assert soft[0] > 0 and soft[1] == 0
    assert hard[0] == 0 and hard[1] > 0


def test_a_closed_hi_hat_stops_an_open_one():
    kit = click_kit(open_hi_hat=RATE)
    ringing, start, _ = render([hit("open hi-hat", 0)], kit=kit)
    stopped, _, _ = render([hit("open hi-hat", 0), hit("closed hi-hat", 4)], kit=kit)

    after = start + round(0.6 * RATE)  # the closed hi-hat is at 0.5 s
    assert abs(ringing[after, 0]) > 0
    assert stopped[after, 0] == 0


def test_many_loud_hits_together_do_not_distort():
    together = [hit(voice, 0, velocity=127) for voice in click_kit()]
    audio, start, _ = render([*together, hit("kick", 8, velocity=127)])

    assert np.abs(audio).max() < 1
    assert audio[start, 0] == pytest.approx(9 * audio[start + RATE, 0], rel=0.01)


@pytest.mark.parametrize("tempo", [29, 301])
def test_a_tempo_out_of_range_returns_a_clear_message(tempo):
    client = TestClient(create_app(kit=click_kit()))
    pattern = {"tempo": 100, "bars": 1, "hits": []}

    response = client.post("/api/audio", json={"pattern": pattern, "tempo": tempo})

    assert response.status_code == 422
    assert response.json()["detail"] == "Choose a tempo from 30 to 300 BPM."


def test_an_empty_pattern_is_silent():
    audio, start, end = render([])

    assert end - start == 2 * RATE
    assert not audio.any()


# The kit that comes with Fletcher


@pytest.fixture(scope="module")
def fletcher():
    return TestClient(create_app())


def render_with_own_kit(fletcher, hits):
    pattern = {"tempo": 120, "bars": 4, "hits": hits}
    response = fletcher.post("/api/audio", json={"pattern": pattern, "tempo": 120})
    assert response.status_code == 200, response.text
    with wave.open(io.BytesIO(response.content)) as wav:
        audio = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").reshape(-1, 2) / 32767
    lead_in = round(0.0625 * RATE)
    return np.abs(audio[lead_in:]).max(axis=1)


@pytest.mark.parametrize("velocity", [10, 60, 127])
@pytest.mark.parametrize("voice", list(click_kit()))
def test_every_voice_sounds_at_the_moment_it_is_hit(fletcher, voice, velocity):
    level = render_with_own_kit(fletcher, [hit(voice, 4, velocity)])

    heard = np.argmax(level > level[: 2 * RATE].max() / 4) / RATE
    assert heard == pytest.approx(0.5, abs=0.005)


@pytest.mark.parametrize("voice", list(click_kit()))
def test_harder_hits_are_louder_on_every_voice(fletcher, voice):
    velocities = (10, 30, 50, 70, 90, 110, 127)
    peaks = [
        render_with_own_kit(fletcher, [hit(voice, 0, v)])[: RATE // 2].max() for v in velocities
    ]

    assert (np.diff(peaks) > 0).all()
