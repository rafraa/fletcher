"""Tests for the command that turns the Groove MIDI Dataset into patterns, on a tiny dataset."""

import csv
import json

import mido
import pytest

from fletcher_training.prepare_patterns import main

BAR = 1920  # ticks, at 480 per quarter note
STRAIGHT = [(beat * 480 + part * 120, 42, 80) for beat in range(4) for part in range(4)]
TRIPLET = [(beat * 480 + part * 160, 51, 80) for beat in range(4) for part in range(3)]


def bars_of(hits, count):
    return [(bar * BAR + at, note, velocity) for bar in range(count) for at, note, velocity in hits]


class Dataset:
    """Writes performances the way the Groove MIDI Dataset does."""

    def __init__(self, root):
        self.root, self.out, self.rows = root / "groove", root / "patterns", []

    def add(self, name, hits, split="train", kind="beat", signature="4-4", bpm=100, softer=None):
        # Each performance is a little softer than the one before, so that none are copies.
        softer = len(self.rows) if softer is None else softer
        hits = [(at, note, velocity - softer) for at, note, velocity in hits]
        track = mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm))])
        now = 0
        for at, note, velocity in sorted(hits):
            track.append(
                mido.Message("note_on", channel=9, note=note, velocity=velocity, time=at - now)
            )
            track.append(mido.Message("note_on", channel=9, note=note, velocity=0, time=0))
            now = at
        path = self.root / "drummer1" / f"{name}.mid"
        path.parent.mkdir(parents=True, exist_ok=True)
        mido.MidiFile(ticks_per_beat=480, tracks=[track]).save(path)
        self.rows.append(
            {
                "drummer": "drummer1",
                "session": "drummer1/session1",
                "id": f"drummer1/{name}",
                "style": "funk/groove1",
                "bpm": bpm,
                "beat_type": kind,
                "time_signature": signature,
                "midi_filename": f"drummer1/{name}.mid",
                "audio_filename": "",
                "duration": 1,
                "split": split,
            }
        )

    def prepare(self):
        with open(self.root / "info.csv", "w", newline="") as file:
            writer = csv.DictWriter(file, self.rows[0].keys())
            writer.writeheader()
            writer.writerows(self.rows)
        main([str(self.root), str(self.out)])

    def patterns(self, split="train", bars=None):
        lines = (self.out / f"{split}.jsonl").read_text().splitlines()
        found = [json.loads(line) for line in lines]
        return [p for p in found if bars is None or p["pattern"]["bars"] == bars]

    def report(self):
        return json.loads((self.out / "report.json").read_text())

    def performances(self):
        with open(self.out / "performances.csv", newline="") as file:
            return {row["performance"]: row for row in csv.DictReader(file)}


@pytest.fixture
def dataset(tmp_path):
    return Dataset(tmp_path)


def test_a_performance_becomes_patterns_with_its_tempo_and_style(dataset):
    # A kick on the first step, and a snare a quarter of a step late on the fifth.
    dataset.add("1", bars_of([*STRAIGHT, (0, 36, 110), (510, 38, 90)], 8), bpm=92)

    dataset.prepare()

    [pattern] = dataset.patterns(bars=8)
    assert (pattern["performance"], pattern["first_bar"]) == ("drummer1/1", 1)
    assert pattern["style"] == "funk/groove1"
    assert (pattern["pattern"]["tempo"], pattern["pattern"]["time_signature"]) == (92, "4/4")
    hits = [h for h in pattern["pattern"]["hits"] if h["voice"] in ("kick", "snare")]
    assert hits[:2] == [
        {"voice": "kick", "step": 0, "microtiming": 0, "velocity": 110},
        {"voice": "snare", "step": 4, "microtiming": 0.25, "velocity": 90},
    ]


def test_every_length_from_one_to_eight_bars_is_cut_without_overlap(dataset):
    dataset.add("1", bars_of(STRAIGHT, 8))

    dataset.prepare()

    first_bars = {
        bars: [p["first_bar"] for p in dataset.patterns(bars=bars)] for bars in range(1, 9)
    }
    assert first_bars == {
        1: [1, 2, 3, 4, 5, 6, 7, 8],
        2: [1, 3, 5, 7],
        3: [1, 4],
        4: [1, 5],
        5: [1],
        6: [1],
        7: [1],
        8: [1],
    }


def test_a_hit_just_ahead_of_the_bar_line_belongs_to_the_bar_it_leads_into(dataset):
    early_crash = (BAR - 30, 49, 120)
    dataset.add("1", [*bars_of(STRAIGHT, 2), early_crash])

    dataset.prepare()

    first, second = dataset.patterns(bars=1)
    assert "crash" not in {hit["voice"] for hit in first["pattern"]["hits"]}
    assert {"voice": "crash", "step": 0, "microtiming": -0.25, "velocity": 120} in second[
        "pattern"
    ]["hits"]


def test_every_drum_of_the_kit_becomes_one_of_the_nine_voices(dataset):
    voices = {
        "kick": [36],
        "snare": [37, 38, 40],
        "closed hi-hat": [22, 42, 44],
        "open hi-hat": [26, 46],
        "low tom": [43, 58],
        "mid tom": [45, 47],
        "high tom": [48, 50],
        "crash": [49, 52, 55, 57],
        "ride": [51, 53, 59],
    }
    notes = [note for group in voices.values() for note in group]
    hits = [(120 * i, notes[i % len(notes)], 1 + i % len(notes)) for i in range(32)]
    dataset.add("1", hits)

    dataset.prepare()

    [pattern] = dataset.patterns(bars=2)
    heard = {h["velocity"]: h["voice"] for h in pattern["pattern"]["hits"]}
    assert heard == {1 + notes.index(note): v for v, group in voices.items() for note in group}


def test_a_last_bar_that_stops_early_and_empty_bars_are_not_used(dataset):
    # Two full bars, an empty one, two full ones, and one hit to end on.
    hits = bars_of(STRAIGHT, 5)
    hits = [hit for hit in hits if hit[0] // BAR != 2] + [(5 * BAR, 49, 120)]
    dataset.add("1", hits)

    dataset.prepare()

    assert [p["first_bar"] for p in dataset.patterns(bars=1)] == [1, 2, 4, 5]
    assert [p["first_bar"] for p in dataset.patterns(bars=2)] == [1]
    assert dataset.patterns(bars=5) == []


def test_a_pickup_before_the_first_full_bar_is_not_used(dataset):
    pickup = (BAR - 120, 38, 30)
    full = [(at + BAR, note, velocity) for at, note, velocity in bars_of(STRAIGHT, 4)]
    dataset.add("1", [pickup, *full])

    dataset.prepare()

    assert [p["first_bar"] for p in dataset.patterns(bars=1)] == [2, 3, 4, 5]
    assert [p["first_bar"] for p in dataset.patterns(bars=4)] == [2]


def test_a_last_bar_with_only_a_late_hit_is_not_used(dataset):
    dataset.add("1", [*bars_of(STRAIGHT, 2), (2 * BAR + 1680, 38, 30)])

    dataset.prepare()

    assert [p["first_bar"] for p in dataset.patterns(bars=1)] == [1, 2]


def test_one_strike_heard_twice_becomes_one_hit_and_a_flam_stays_two(dataset):
    # At 100 BPM a tick lasts 1.25 ms: 8 ticks are 10 ms, and 24 ticks are 30 ms.
    double = [(480, 37, 60), (488, 38, 100)]
    flam = [(1440, 38, 40), (1464, 38, 110)]
    dataset.add("1", [*bars_of(STRAIGHT, 1), *double, *flam])

    dataset.prepare()

    [pattern] = dataset.patterns()
    snares = [h for h in pattern["pattern"]["hits"] if h["voice"] == "snare"]
    assert [(h["step"], h["velocity"]) for h in snares] == [(4, 100), (12, 40), (12, 110)]
    assert dataset.report()["train"]["double_hits_merged"] == 1


def test_a_copy_of_another_performance_is_used_once_even_across_splits(dataset):
    dataset.add("1", bars_of(STRAIGHT, 4), softer=0)
    dataset.add("2", bars_of(STRAIGHT, 4), softer=0)
    dataset.add("3", bars_of(STRAIGHT, 4), softer=0, split="validation")

    dataset.prepare()

    assert dataset.report()["train"]["left_out"] == {"copy of another": 1}
    assert dataset.report()["validation"]["left_out"] == {"copy of another": 1}


def test_a_note_that_is_not_on_the_kit_names_the_performance(dataset):
    dataset.add("1", [*bars_of(STRAIGHT, 1), (0, 39, 100)])

    with pytest.raises(ValueError, match="drummer1/1.mid.*39"):
        dataset.prepare()


def test_performances_keep_their_official_split(dataset):
    dataset.add("1", bars_of(STRAIGHT, 4))
    dataset.add("2", bars_of(STRAIGHT, 4), split="validation")
    dataset.add("3", bars_of(STRAIGHT, 4))

    dataset.prepare()

    assert {p["performance"] for p in dataset.patterns("train")} == {"drummer1/1", "drummer1/3"}
    assert {p["performance"] for p in dataset.patterns("validation")} == {"drummer1/2"}


def test_performances_that_do_not_belong_are_left_out_and_counted(dataset):
    dataset.add("1", bars_of(STRAIGHT, 4))
    dataset.add("2", bars_of(STRAIGHT, 4), signature="3-4")
    dataset.add("3", bars_of(STRAIGHT, 4), signature="6-8", kind="fill")
    dataset.add("4", bars_of(STRAIGHT, 1), kind="fill")
    dataset.add("5", bars_of(TRIPLET, 8))
    dataset.add("6", STRAIGHT[:3])

    dataset.prepare()

    assert {p["performance"] for p in dataset.patterns()} == {"drummer1/1"}
    report = dataset.report()["train"]
    assert report["performances"] == 6
    assert report["used"] == 1
    assert report["left_out"] == {
        "not in 4/4": 2,
        "fill": 1,
        "triplet grid": 1,
        "no full bar": 1,
    }
    assert report["triplet_bars"] == 8
    assert dataset.performances()["drummer1/5"]["left_out"] == "triplet grid"
    assert dataset.performances()["drummer1/5"]["bars"] == "8"
    assert dataset.performances()["drummer1/1"]["left_out"] == ""


def test_the_report_counts_bars_and_patterns_of_each_length(dataset):
    dataset.add("1", bars_of(STRAIGHT, 4))
    dataset.add("2", bars_of(STRAIGHT, 2))

    dataset.prepare()

    report = dataset.report()["train"]
    assert report["bars"] == 6
    assert report["patterns"] == {
        "1": 6,
        "2": 3,
        "3": 1,
        "4": 1,
        "5": 0,
        "6": 0,
        "7": 0,
        "8": 0,
    }


def test_the_sealed_test_set_is_counted_but_never_opened(dataset):
    dataset.add("1", bars_of(STRAIGHT, 4))
    dataset.add("2", bars_of(STRAIGHT, 4), split="test")
    (dataset.root / "drummer1" / "2.mid").unlink()

    dataset.prepare()

    assert dataset.report()["test"] == {"performances": 1, "sealed": True}
    assert not (dataset.out / "test.jsonl").exists()
    assert "drummer1/2" not in dataset.performances()


def test_running_twice_gives_the_same_files(dataset):
    dataset.add("2", bars_of(STRAIGHT, 5))
    dataset.add("1", bars_of(TRIPLET, 8), split="validation")

    dataset.prepare()
    first = {path.name: path.read_bytes() for path in dataset.out.iterdir()}
    dataset.prepare()

    assert {path.name: path.read_bytes() for path in dataset.out.iterdir()} == first
    assert len(first) == 4


def test_a_folder_without_the_dataset_gets_a_clear_message(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main([str(tmp_path), str(tmp_path / "out")])

    assert "info.csv" in capsys.readouterr().err
