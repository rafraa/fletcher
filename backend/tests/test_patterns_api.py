"""Tests for writing patterns through the web API, with a fake model behind it."""

import pytest
from fastapi.testclient import TestClient
from sample import SAMPLE

from fletcher.api import create_app
from fletcher.remi import pattern_to_text

ONE_BAR = "Tempo_100 Bar_None Position_3 PitchDrum_36 Velocity_99"


class FakeModel:
    """Gives scripted replies, repeating the last one, and remembers what it was asked."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.asked = []
        self.limits = []

    def __call__(self, messages, limit, stop=None):
        self.asked.append(messages)
        self.limits.append(limit)
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


def ask(model, description="funk, 1 bar"):
    client = TestClient(create_app(chat=model))
    return client.post("/api/patterns", json={"description": description})


def written(text, description="funk, 1 bar"):
    response = ask(FakeModel(text), description)
    assert response.status_code == 200, response.text
    return response.json()["pattern"]


# From the model's text to a pattern


def test_the_model_s_text_becomes_the_pattern():
    # A bar has 96 positions, 6 to a step. The first step is at 3, so that early hits fit before it.
    text = (
        "Tempo_100 Bar_None Position_3 PitchDrum_36 Velocity_99 PitchDrum_42 Velocity_63 "
        "Position_28 PitchDrum_38 Velocity_91 Bar_None Position_1 PitchDrum_49 Velocity_127"
    )

    pattern = written(text, "funk, 2 bars")

    assert (pattern["tempo"], pattern["time_signature"], pattern["bars"]) == (100, "4/4", 2)
    hits = [(h["voice"], h["step"], h["microtiming"], h["velocity"]) for h in pattern["hits"]]
    assert hits == [
        ("kick", 0, 0, 99),
        ("closed hi-hat", 0, 0, 63),
        ("snare", 4, pytest.approx(1 / 6), 91),
        ("crash", 16, pytest.approx(-1 / 3), 127),
    ]


def test_a_pattern_written_as_text_reads_back_as_the_same_pattern():
    pattern = written(pattern_to_text(SAMPLE), "funk")

    assert (pattern["tempo"], pattern["bars"]) == (96, 4)

    def in_order(hits):
        return sorted(hits, key=lambda h: (h["step"], h["voice"], h["velocity"]))

    before, after = in_order(SAMPLE.model_dump()["hits"]), in_order(pattern["hits"])
    assert len(after) == 63
    for a, b in zip(before, after, strict=True):
        assert (a["voice"], a["step"]) == (b["voice"], b["step"])
        assert a["microtiming"] == pytest.approx(b["microtiming"], abs=1 / 12 + 0.001)
        assert a["velocity"] == pytest.approx(b["velocity"], abs=2)


UNUSABLE = {
    "chat": "Sure! Here is a funky pattern.",
    "nothing": "",
    "no tempo": "Bar_None Position_3 PitchDrum_36 Velocity_99",
    "impossible tempo": ONE_BAR.replace("Tempo_100", "Tempo_900"),
    "no hits": "Tempo_100 Bar_None",
    "no bar": "Tempo_100 Position_3 PitchDrum_36 Velocity_99",
    "no position": "Tempo_100 Bar_None PitchDrum_36 Velocity_99",
    "position outside the bar": ONE_BAR.replace("Position_3", "Position_96"),
    "unknown drum": ONE_BAR.replace("PitchDrum_36", "PitchDrum_60"),
    "no velocity": "Tempo_100 Bar_None Position_3 PitchDrum_36",
    "impossible velocity": ONE_BAR.replace("Velocity_99", "Velocity_128"),
    "too long": ONE_BAR + " Bar_None",
    "a huge number": ONE_BAR.replace("99", "9" * 5000),
    "a tempo in the middle": ONE_BAR + " Tempo_100",
}


@pytest.mark.parametrize("text", UNUSABLE.values(), ids=UNUSABLE.keys())
def test_an_unusable_reply_is_tried_again(text):
    model = FakeModel(text, ONE_BAR)

    response = ask(model)

    assert response.status_code == 200
    assert len(response.json()["pattern"]["hits"]) == 1
    assert len(model.asked) == 2


def test_after_three_unusable_replies_there_is_a_clear_message():
    model = FakeModel("la la la")

    response = ask(model)

    assert len(model.asked) == 3
    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Fletcher couldn't write a usable pattern this time. Try again, or describe it differently."
    )


def test_the_model_carries_on_from_the_start_of_the_text():
    # Models that reason aloud go straight to the pattern when its first token is given.
    model = FakeModel(ONE_BAR.removeprefix("Tempo_"))

    response = ask(model)

    assert model.asked[0][-1] == {"role": "assistant", "content": "Tempo_"}
    assert response.json()["pattern"]["tempo"] == 100


def test_a_reply_that_repeats_the_start_is_read_too():
    assert written(f" {ONE_BAR}\n")["tempo"] == 100


def test_longer_patterns_get_longer_replies():
    short, long = FakeModel(bars_of(1)), FakeModel(bars_of(8))
    ask(short, "funk, 1 bar")
    ask(long, "funk, 8 bars")

    assert long.limits[0] > 4 * short.limits[0]


def test_the_same_description_can_give_a_different_pattern_each_time():
    client = TestClient(create_app(chat=FakeModel(ONE_BAR, ONE_BAR.replace("36", "38"))))

    first, second = (
        client.post("/api/patterns", json={"description": "funk, 1 bar"}).json()["pattern"]
        for _ in range(2)
    )

    assert first != second


# What the description asks for


@pytest.mark.parametrize("description", ["", "   \n"])
def test_an_empty_description_returns_a_clear_message(description):
    response = ask(FakeModel(ONE_BAR), description)

    assert response.status_code == 422
    assert response.json()["detail"] == "Describe the pattern you want, for example: laid-back funk"


def bars_of(count, tempo=100):
    return f"Tempo_{tempo} " + " ".join(["Bar_None Position_3 PitchDrum_36 Velocity_99"] * count)


@pytest.mark.parametrize(
    ("description", "bars"),
    [
        ("laid-back funk", 4),
        ("funk, 2 bars", 2),
        ("a 2-bar funk pattern", 2),
        ("Two bars of funk", 2),
        ("1 bar of rock", 1),
        ("eight-bar rock", 8),
        ("3 measures of jazz", 3),
        ("rock with a crash every 2 bars", 4),
        ("8 bars of rock with a crash every 2 bars", 8),
        ("rock with a fill in the last 2 bars", 4),
        ("rock with a fill in the final 2 bars", 4),
        ("rock with a 1 bar fill", 4),
        ("a 1 bar fill at the end of 8 bars", 8),
        ("kick drops for 2 bars, 8 bars long", 8),
        ("a 2-bar fill", 2),
        ("funk for 8 bars", 8),
        ("8 long bars of funk", 8),
        ("bars: 8, funk", 8),
        ("a bar of funk", 1),
        ("a single bar of funk", 1),
        ("snare on 2 and 4 every bar", 4),
        ("accents at the end of a bar", 4),
        ("busy 1/16 hats", 4),
        ("1/8 note hi-hats", 4),
        ("accents on 2/4", 4),
        ("3/4 of the snares are ghosts", 4),
        ("not a waltz, straight 4/4", 4),
    ],
)
def test_the_length_is_the_one_asked_for_or_four_bars(description, bars):
    model = FakeModel(bars_of(bars + 1 if bars < 8 else 7), bars_of(bars))

    response = ask(model, description)

    assert response.json()["pattern"]["bars"] == bars
    assert len(model.asked) == 2


@pytest.mark.parametrize(
    ("description", "tempo"),
    [
        ("funk at 92 BPM", 92),
        ("funk, 92bpm", 92),
        ("92.5 bpm funk", 92.5),
        ("bpm: 140, punk", 140),
        ("rock with a tempo of 75", 75),
        ("rock at 120, busy hats", 120),
        ("funk", 101),
        ("rock with a fill at 4 bars", 101),
        ("hats at 60 velocity, 120 bpm", 120),
        ("swing at 60, 95 bpm", 95),
        ("funk at 100 beats per minute", 100),
        ("tempo around 90, funk", 90),
        ("funk at around 90", 90),
        ("funk 120", 120),
        ("rock with a crash at 16 steps", 101),
        ("boom bap like an 808", 101),
        ("funk with tempo, 4 bars", 101),
        ("funk with tempo 4 bars", 101),
    ],
)
def test_the_tempo_is_the_one_asked_for_or_the_model_s_choice(description, tempo):
    bars = 4
    assert written(bars_of(bars, tempo=101), description)["tempo"] == tempo


@pytest.mark.parametrize(
    "description",
    [
        "a 3/4 groove",
        "jazz in 6/8",
        "7/8 prog",
        "a slow waltz",
        "4/4 rock, then 3/4",
        "three-four time",
        "in 3 / 4",
        "6 8 time",
        "jazz in six eight",
    ],
)
def test_other_time_signatures_get_their_own_message(description):
    model = FakeModel(ONE_BAR)
    response = ask(model, description)

    assert response.status_code == 422
    assert response.json()["detail"] == "Fletcher only writes in 4/4 for now."
    assert not model.asked


@pytest.mark.parametrize(
    "description",
    [
        "12 bars of blues",
        "16-bar rock",
        "0 bars",
        "1.5 bars",
        "sixteen bars",
        "twenty bars",
        "twenty-four bars",
        "12 funky bars",
        "funk, length: 12",
    ],
)
def test_other_lengths_get_their_own_message(description):
    response = ask(FakeModel(ONE_BAR), description)

    assert response.status_code == 422
    assert response.json()["detail"] == "Fletcher writes whole patterns of 1 to 8 bars."


@pytest.mark.parametrize("description", ["rock at 20 BPM", "speed metal, 400 bpm"])
def test_a_tempo_out_of_range_gets_its_own_message(description):
    response = ask(FakeModel(ONE_BAR), description)

    assert response.status_code == 422
    assert response.json()["detail"] == "Choose a tempo from 30 to 300 BPM."


def test_the_model_is_told_the_description_the_length_and_the_tempo():
    model = FakeModel(bars_of(2))

    ask(model, "busy hats, two bars at 92 BPM")

    [messages] = model.asked
    assert [message["role"] for message in messages][0] == "system"
    request = [message["content"] for message in messages if message["role"] == "user"][-1]
    assert "busy hats, two bars at 92 BPM" in request
    assert "Bars: 2" in request
    assert "Tempo: 92" in request
