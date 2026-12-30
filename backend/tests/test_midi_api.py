"""Tests for MIDI export through the web API, reading the exported file as music software would."""

import io

import mido
import pytest
from fastapi.testclient import TestClient
from sample import SAMPLE

from fletcher.api import create_app

NOTES = {
    "kick": 36,
    "snare": 38,
    "closed hi-hat": 42,
    "open hi-hat": 46,
    "low tom": 43,
    "mid tom": 47,
    "high tom": 50,
    "crash": 49,
    "ride": 51,
}


def hit(voice, step, velocity=100, microtiming=0.0):
    return {"voice": voice, "step": step, "velocity": velocity, "microtiming": microtiming}


def export(hits, tempo=120, bars=1):
    pattern = {"tempo": tempo, "bars": bars, "hits": hits}
    response = TestClient(create_app()).post("/api/midi", json=pattern)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "audio/midi"
    return mido.MidiFile(file=io.BytesIO(response.content))


def events(midi):
    """Every message with its position in quarter notes."""
    position = 0
    for message in mido.merge_tracks(midi.tracks):
        position += message.time
        yield position / midi.ticks_per_beat, message


def strikes(midi):
    return [
        (position, message.note, message.velocity)
        for position, message in events(midi)
        if message.type == "note_on" and message.velocity > 0
    ]


def test_hits_keep_their_place_microtiming_and_velocity():
    # Four steps make a quarter note, so 0.2 of a step is 0.05 of a quarter note.
    midi = export([hit("kick", 0, 110), hit("snare", 4, 90, 0.2), hit("snare", 12, 30, -0.2)])

    assert strikes(midi) == [
        (pytest.approx(0, abs=0.001), 36, 110),
        (pytest.approx(1.05, abs=0.001), 38, 90),
        (pytest.approx(2.95, abs=0.001), 38, 30),
    ]


def test_every_voice_uses_its_standard_drum_note_on_the_drum_channel():
    midi = export([hit(voice, step) for step, voice in enumerate(NOTES)])

    assert [note for _, note, _ in strikes(midi)] == list(NOTES.values())
    assert {m.channel for _, m in events(midi) if m.type.startswith("note_")} == {9}


def test_the_file_carries_the_tempo_and_the_time_signature():
    found = {m.type: m for _, m in events(export([hit("kick", 0)], tempo=96))}

    assert mido.tempo2bpm(found["set_tempo"].tempo) == pytest.approx(96, abs=0.001)
    assert (found["time_signature"].numerator, found["time_signature"].denominator) == (4, 4)


@pytest.mark.parametrize("hits", [[], [hit("kick", 0)], [hit("ride", 31, microtiming=0.4999)]])
def test_the_file_is_as_long_as_the_pattern_so_that_it_loops(hits):
    end, last = list(events(export(hits, bars=2)))[-1]

    assert last.type == "end_of_track"
    assert end == 8


def test_an_early_first_hit_gets_an_empty_bar_in_front_to_land_in():
    # A MIDI file can't have anything before its start.
    midi = export([hit("crash", 0, microtiming=-0.2), hit("kick", 4)])

    assert [position for position, _, _ in strikes(midi)] == pytest.approx([3.95, 5], abs=0.001)
    [(start, marker)] = [(p, m) for p, m in events(midi) if m.type == "marker"]
    assert (start, marker.text) == (4, "Pattern")
    assert list(events(midi))[-1][0] == 8


def test_every_note_ends_before_the_same_voice_is_hit_again():
    flam = [hit("snare", 4, 40, -0.1), hit("snare", 4, 100, 0.05), hit("snare", 5)]
    sounding = set()
    for _, message in events(export(flam)):
        if message.type == "note_on":
            assert message.note not in sounding
            sounding.add(message.note)
        elif message.type == "note_off":
            sounding.remove(message.note)
    assert not sounding


def test_reading_the_file_back_gives_the_same_pattern():
    pattern = SAMPLE.model_dump()
    names = {note: voice for voice, note in NOTES.items()}

    midi = export(pattern["hits"], pattern["tempo"], pattern["bars"])

    start = next((p for p, m in events(midi) if m.type == "marker"), 0)
    read = []
    for position, note, velocity in strikes(midi):
        steps = (position - start) * 4
        step = round(steps)
        read.append((names[note], step, velocity, pytest.approx(steps - step, abs=0.005)))
    written = [(h["voice"], h["step"], h["velocity"], h["microtiming"]) for h in pattern["hits"]]
    assert len(written) == 63
    [tempo] = [m.tempo for _, m in events(midi) if m.type == "set_tempo"]
    assert mido.tempo2bpm(tempo) == pytest.approx(pattern["tempo"], abs=0.001)
    assert (list(events(midi))[-1][0] - start) / 4 == pattern["bars"]
    assert sorted(written) == sorted(read, key=lambda h: h[:3])


def test_a_very_late_hit_still_reads_back_on_its_own_step():
    [(position, _, _)] = strikes(export([hit("kick", 15, microtiming=0.4999)]))

    assert 15.49 < position * 4 < 15.5


@pytest.mark.parametrize("tempo", [3, 29.9, 300.1, 1e9])
def test_a_pattern_whose_tempo_cannot_be_played_is_refused(tempo):
    pattern = {"tempo": tempo, "bars": 1, "hits": []}

    response = TestClient(create_app(), raise_server_exceptions=False).post(
        "/api/midi", json=pattern
    )

    assert response.status_code == 422


KICK = {"voice": "kick", "step": 0, "velocity": 100}


@pytest.mark.parametrize(
    "unsupported",
    [
        {"bars": 0},
        {"bars": 9},
        {"time_signature": "3/4"},
        {"hits": [KICK | {"voice": "cowbell"}]},
        {"hits": [KICK | {"step": -1}]},
        {"hits": [KICK | {"step": 16}]},
        {"hits": [KICK | {"velocity": 0}]},
        {"hits": [KICK | {"velocity": 128}]},
        {"hits": [KICK | {"microtiming": 0.5}]},
        {"hits": [KICK | {"microtiming": -0.6}]},
    ],
    ids=str,
)
def test_an_unsupported_pattern_is_refused(unsupported):
    one_bar = {"tempo": 100, "bars": 1, "hits": [KICK]}

    response = TestClient(create_app()).post("/api/midi", json=one_bar | unsupported)

    assert response.status_code == 422
