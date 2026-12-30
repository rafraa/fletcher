"""Tests for the commands that measure patterns, fit the limits behind words, and describe them."""

import json

import pytest

from fletcher_training import describe_patterns, fit_limits

# The model's text holds microtiming in sixths of a step, so the tests use them too.
SIXTH = 1 / 6
MS_PER_SIXTH = 125 / 6  # at 120 BPM

LIMITS = {
    "ghost_softness": 0.5,
    # On the beat, normal playing is a sixth of a step early.
    "normal_timing": {"beat": -MS_PER_SIXTH, "off-beat": 0},
    "usual": {
        "kick": [3, 5],
        "snare": [3, 7],
        "hi-hats": [4, 9],
        "ride": [3, 7.5],
        "crash": [0.25, 1],
        "toms": [0.5, 3],
        "ghost notes": [1, 4],
        "syncopation": [1, 4],
        "timing": [-9, 9],
        "swing": [-0.1, 0.19],
    },
    "on_top": [-2, 2],
    "straight": [-0.04, 0.04],
}


def hits(voice, steps, velocity=100, late=0.0, bars=1):
    return [
        {"voice": voice, "step": bar * 16 + step, "microtiming": late, "velocity": velocity}
        for bar in range(bars)
        for step in steps
    ]


def line(hits, performance="drummer1/1", style="funk", bars=1, tempo=120):
    pattern = {"tempo": tempo, "time_signature": "4/4", "bars": bars, "hits": hits}
    return {"performance": performance, "first_bar": 1, "style": style, "pattern": pattern}


def write(folder, lines, split="train"):
    folder.mkdir(exist_ok=True)
    for name in ("train", "validation"):
        chosen = lines if name == split else []
        text = "".join(json.dumps(one) + "\n" for one in chosen)
        (folder / f"{name}.jsonl").write_text(text)


@pytest.fixture
def describe(tmp_path):
    def run(hits, limits=LIMITS, **more):
        write(tmp_path / "patterns", [line(hits, **more)])
        (tmp_path / "limits.json").write_text(json.dumps(limits))
        describe_patterns.main(
            [
                str(tmp_path / "patterns"),
                str(tmp_path / "described"),
                "--limits",
                str(tmp_path / "limits.json"),
            ]
        )
        [described] = (tmp_path / "described" / "train.jsonl").read_text().splitlines()
        return json.loads(described)

    return run


EIGHTHS = range(0, 16, 2)
PLAIN = [
    *hits("kick", [0, 4, 8, 12], late=-SIXTH),
    *hits("snare", [4, 12, 8], late=-SIXTH),
    *hits("closed hi-hat", [0, 4, 8, 12], late=-SIXTH),
    *hits("closed hi-hat", [2, 6, 10, 14]),
]


def test_density_is_the_number_of_steps_a_voice_plays_per_bar(describe):
    flam = hits("snare", [4], velocity=60, late=-0.3)
    pattern = [
        *hits("kick", [0, 8], bars=2),
        *hits("snare", [4, 12], bars=2),
        *flam,
        *hits("closed hi-hat", EIGHTHS, bars=2),
        *hits("open hi-hat", [15]),
    ]

    measured = describe(pattern, bars=2)["measurements"]["density"]

    assert {voice: density for voice, density in measured.items() if density} == {
        "kick": 2,
        "snare": 2,
        "closed hi-hat": 8,
        "open hi-hat": 0.5,
        "hi-hats": 8.5,
    }
    assert len(measured) == 9 + 2  # the nine voices, the hi-hats and the toms


def test_ghost_notes_are_snare_hits_much_softer_than_the_main_ones(describe):
    pattern = [*PLAIN, *hits("snare", [7, 9], velocity=40), *hits("kick", [7], velocity=20)]

    assert describe(pattern)["measurements"]["ghost_notes"] == 2


def test_the_soft_stroke_of_a_flam_is_not_a_ghost_note(describe):
    pattern = [*PLAIN, *hits("snare", [4], velocity=30, late=-0.5)]

    assert describe(pattern)["measurements"]["ghost_notes"] == 0


def test_a_quiet_pattern_is_not_full_of_ghost_notes(describe):
    quiet = [hit | {"velocity": 30} for hit in PLAIN]

    assert describe(quiet)["measurements"]["ghost_notes"] == 0


@pytest.mark.parametrize(
    ("kick", "syncopation"),
    [
        ([0, 4, 8, 12], 0),
        # On the last sixteenth before a silent first beat: from -4 up to 0.
        ([4, 8, 15], 4),
        # On the eighth before a silent beat 3: from -3 up to -1.
        ([0, 4, 6, 12], 2),
    ],
)
def test_syncopation_is_strong_beats_skipped_after_a_weaker_hit(describe, kick, syncopation):
    assert describe(hits("kick", kick))["measurements"]["syncopation"] == syncopation


def test_timing_is_compared_with_normal_playing(describe):
    late = [hit | {"microtiming": hit["microtiming"] + SIXTH} for hit in PLAIN]

    assert describe(PLAIN)["measurements"]["timing_ms"] == pytest.approx(0, abs=0.01)
    assert describe(late)["measurements"]["timing_ms"] == pytest.approx(MS_PER_SIXTH, abs=0.01)


def test_swing_is_how_late_the_sixteenths_between_eighths_are(describe):
    sixteenths = hits("closed hi-hat", range(1, 16, 2), late=2 * SIXTH)
    straight = hits("closed hi-hat", EIGHTHS)

    assert describe([*straight, *sixteenths])["measurements"]["swing"] == pytest.approx(1 / 3)
    assert describe(straight)["measurements"]["swing"] is None


@pytest.mark.parametrize(
    ("late", "word"), [(0, "straight"), (2 * SIXTH, "swung"), (SIXTH, None), (-2 * SIXTH, None)]
)
def test_only_sixteenths_right_between_eighths_are_straight(describe, late, word):
    pattern = [*hits("ride", EIGHTHS), *hits("ride", range(1, 16, 2), late=late)]

    assert describe(pattern)["facts"].get("sixteenths") == word


def test_a_pattern_is_measured_as_the_model_s_text_holds_it(describe):
    # 0.07 of a step is under half a sixth, so the text can't hold it.
    described = describe([hit | {"microtiming": 0.07} for hit in PLAIN])

    assert {hit["microtiming"] for hit in described["pattern"]["hits"]} == {0}
    assert described["measurements"]["timing_ms"] == pytest.approx(MS_PER_SIXTH * 11 / 15, abs=0.01)


def test_too_few_hits_are_not_called_syncopated(describe):
    described = describe(hits("snare", [3, 15]))

    assert described["measurements"]["syncopation"] is None
    assert "syncopation" not in described["facts"]


def test_a_plain_pattern_gets_only_the_facts_that_are_always_true(describe):
    described = describe(PLAIN, bars=1)

    assert described["facts"] == {"style": "funk", "tempo": 120, "bars": 1, "feel": "on top"}
    assert described["description"] == "Funk right on the beat at 120 BPM, 1 bar."


def test_every_measured_word_reaches_the_description(describe):
    pattern = [
        *hits("kick", [0, 8], bars=2),
        *hits("snare", [4, 12], bars=2),
        *hits("snare", [2, 6, 7, 9, 15], velocity=30, bars=2),
        *hits("closed hi-hat", EIGHTHS, bars=2),
        *hits("closed hi-hat", range(1, 16, 2), late=2 * SIXTH, bars=2),
    ]

    described = describe(pattern, bars=2, tempo=92, style="latin/brazilian-samba")

    assert described["facts"] == {
        "style": "samba",
        "tempo": 92,
        "bars": 2,
        "feel": "laid-back",
        "sixteenths": "swung",
        "kick": "sparse",
        "hi-hats": "busy",
        "ghost notes": "many",
    }
    assert described["description"] == (
        "Laid-back samba at 92 BPM, 2 bars, with swung sixteenths, a sparse kick, busy hi-hats "
        "and lots of ghost notes."
    )


def test_crashes_are_described_too(describe):
    described = describe([*PLAIN, *hits("crash", [0, 4, 8, 12])])

    assert described["facts"]["crash"] == "busy"
    assert "a busy crash" in described["description"]


def test_one_crash_in_a_bar_is_not_busy(describe):
    limits = LIMITS | {"usual": LIMITS["usual"] | {"crash": [0.25, 0.5]}}

    assert "crash" not in describe([*PLAIN, *hits("crash", [0])], limits=limits)["facts"]
    assert describe([*PLAIN, *hits("crash", [0, 8])], limits=limits)["facts"]["crash"] == "busy"


def test_a_single_ride_hit_does_not_make_it_the_lead_cymbal(describe):
    described = describe([*hits("kick", [0, 4, 8, 12]), *hits("ride", [0])])

    assert "lead cymbal" not in described["facts"]


def test_a_ride_played_once_a_bar_is_not_the_lead_cymbal_even_if_that_is_usual(describe):
    limits = LIMITS | {"usual": LIMITS["usual"] | {"ride": [0.5, 7.5]}}

    described = describe([*hits("kick", [0, 4, 8, 12]), *hits("ride", [0])], limits=limits)

    assert "lead cymbal" not in described["facts"]


def test_a_ride_pattern_says_so(describe):
    pattern = [hit | {"voice": "ride"} if hit["voice"] == "closed hi-hat" else hit for hit in PLAIN]

    described = describe(pattern, style="jazz/swing")

    assert described["facts"]["lead cymbal"] == "ride"
    assert "played on the ride" in described["description"]


@pytest.mark.parametrize(
    ("style", "words"),
    [
        ("rock", "Rock"),
        ("hiphop", "Hip-hop"),
        ("neworleans/secondline", "New Orleans second line"),
        ("rock/halftime", "Half-time rock"),
        ("funk/fast", "Funk"),
        ("afrocuban/unheard-of", "Afro-Cuban"),
    ],
)
def test_the_style_is_written_as_people_say_it(describe, style, words):
    assert describe(PLAIN, style=style)["description"].startswith(words + " right")


# Fitting the limits


def fit(tmp_path, lines, split="train"):
    write(tmp_path / "patterns", lines, split)
    out = tmp_path / "fitted.json"
    fit_limits.main([str(tmp_path / "patterns"), str(out)])
    return json.loads(out.read_text())


def test_limits_come_from_how_performances_are_spread(tmp_path):
    # Five performances with 1 to 5 kicks per bar. The quarters fall at 2 and 4.
    lines = [
        line(hits("kick", range(0, 2 * count, 2), bars=4), performance=str(count), bars=4)
        for count in range(1, 6)
    ]

    assert fit(tmp_path, lines)["usual"]["kick"] == [2, 4]


def test_a_long_performance_counts_as_much_as_a_short_one(tmp_path):
    lines = [
        line(hits("kick", range(0, 2 * count, 2), bars=4), performance=str(count), bars=4)
        for count in range(1, 6)
    ]
    lines += [lines[4]] * 50

    assert fit(tmp_path, lines)["usual"]["kick"] == [2, 4]


def test_patterns_without_a_voice_do_not_make_its_performance_count_less(tmp_path):
    lines = [
        line(hits("kick", range(0, 2 * count, 2), bars=4), performance=str(count), bars=4)
        for count in range(1, 6)
    ]
    lines += [line(hits("ride", [0, 8], bars=4), performance="5", bars=4)] * 20

    assert fit(tmp_path, lines)["usual"]["kick"] == [2, 4]


def test_normal_timing_is_an_average_so_it_can_lie_between_the_text_s_steps(tmp_path):
    lines = [
        line(hits("kick", [0, 4, 8, 12], late=late, bars=4), performance=str(late), bars=4)
        for late in (0, 0, -SIXTH)
    ]
    lines[1] = lines[1] | {"performance": "another"}

    normal = fit(tmp_path, lines)["normal_timing"]["beat"]

    assert normal == pytest.approx(-MS_PER_SIXTH / 3, abs=0.01)


def test_limits_never_use_the_validation_split(tmp_path):
    with pytest.raises(SystemExit):
        fit(tmp_path, [line(PLAIN)], split="validation")
