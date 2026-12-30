"""Tests for the web API: what a client sends and what comes back."""

import pytest
from fastapi.testclient import TestClient

from fletcher.api import create_app
from fletcher.pattern import Hit, Pattern

VOICES = {
    "kick",
    "snare",
    "closed hi-hat",
    "open hi-hat",
    "low tom",
    "mid tom",
    "high tom",
    "crash",
    "ride",
}


@pytest.fixture
def client():
    return TestClient(create_app())


def client_with(writer):
    return TestClient(create_app(write_pattern=writer))


def test_a_description_returns_a_four_bar_pattern_in_4_4(client):
    response = client.post("/api/patterns", json={"description": "laid-back funk"})

    assert response.status_code == 200
    pattern = response.json()["pattern"]
    assert pattern["time_signature"] == "4/4"
    assert pattern["bars"] == 4
    assert pattern["tempo"] > 0
    assert {hit["voice"] for hit in pattern["hits"]} == VOICES
    assert all(0 <= hit["step"] < 64 for hit in pattern["hits"])
    assert all(1 <= hit["velocity"] <= 127 for hit in pattern["hits"])
    assert all(-0.5 <= hit["microtiming"] < 0.5 for hit in pattern["hits"])


@pytest.mark.parametrize("description", ["", "   \n"])
def test_an_empty_description_returns_a_clear_message(client, description):
    response = client.post("/api/patterns", json={"description": description})

    assert response.status_code == 422
    assert response.json()["detail"] == "Describe the pattern you want, for example: laid-back funk"


KICK = {"voice": "kick", "step": 0, "velocity": 100}


@pytest.mark.parametrize(
    "unsupported",
    [
        {"bars": 0},
        {"bars": 9},
        {"time_signature": "3/4"},
        {"tempo": 0},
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
def test_an_unsupported_pattern_is_an_error_and_never_returned(unsupported):
    one_bar = {"tempo": 100, "bars": 1, "hits": [KICK]}
    client = client_with(lambda _: Pattern.model_validate(one_bar | unsupported))

    response = client.post("/api/patterns", json={"description": "anything"})

    assert response.status_code == 502
    assert response.json()["detail"] == "Fletcher wrote a pattern it can't use. Try again."


@pytest.mark.parametrize("bars", [1, 8])
def test_the_shortest_and_longest_patterns_are_returned(bars):
    last = Hit(voice="ride", step=bars * 16 - 1, microtiming=-0.5, velocity=1)
    client = client_with(lambda _: Pattern(tempo=60, bars=bars, hits=(last,)))

    pattern = client.post("/api/patterns", json={"description": "anything"}).json()["pattern"]

    assert pattern["bars"] == bars
    assert pattern["hits"] == [
        {"voice": "ride", "step": bars * 16 - 1, "microtiming": -0.5, "velocity": 1}
    ]


def test_two_hits_of_one_voice_can_share_a_step():
    flam = (
        Hit(voice="snare", step=4, microtiming=-0.2, velocity=40),
        Hit(voice="snare", step=4, microtiming=0.1, velocity=110),
    )
    client = client_with(lambda _: Pattern(tempo=90, bars=1, hits=flam))

    pattern = client.post("/api/patterns", json={"description": "a flam"}).json()["pattern"]

    assert [hit["velocity"] for hit in pattern["hits"]] == [40, 110]
