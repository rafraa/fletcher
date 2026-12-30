"""Turn a pattern into a MIDI file."""

import io

import mido

from fletcher.pattern import STEPS_PER_BAR, Hit, Pattern, Voice

# General MIDI drum notes, the same ones the training data is reduced to.
NOTES: dict[Voice, int] = {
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
DRUM_CHANNEL = 9  # channel 10, counted from 0
TICKS_PER_STEP = 240
TICKS_PER_BAR = TICKS_PER_STEP * STEPS_PER_BAR
NOTE_LENGTH = TICKS_PER_STEP // 2


def write_midi(pattern: Pattern) -> bytes:
    """Write the pattern as a MIDI file that lasts a whole number of bars.

    Nothing can come before the start of a MIDI file, so if the first hit is ahead of the first
    step, the pattern starts one bar in. A marker shows where.
    """
    strikes = sorted(
        (hit.step * TICKS_PER_STEP + _ticks_off_step(hit), NOTES[hit.voice], hit.velocity)
        for hit in pattern.hits
    )
    start = TICKS_PER_BAR if strikes and strikes[0][0] < 0 else 0

    timed = [
        (0, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(pattern.tempo))),
        (0, mido.MetaMessage("time_signature", numerator=4, denominator=4)),
    ]
    if start:
        timed.append((start, mido.MetaMessage("marker", text="Pattern")))
    for at, note, velocity in strikes:
        again = min((t for t, n, _ in strikes if n == note and t > at), default=at + NOTE_LENGTH)
        end = min(at + NOTE_LENGTH, again)
        on = mido.Message("note_on", channel=DRUM_CHANNEL, note=note, velocity=velocity)
        off = mido.Message("note_off", channel=DRUM_CHANNEL, note=note)
        timed += [(start + at, on), (start + end, off)]
    timed.append((start + pattern.bars * TICKS_PER_BAR, mido.MetaMessage("end_of_track")))
    # At the same moment, a note ends before the next one starts.
    timed.sort(key=lambda event: (event[0], event[1].type == "note_on"))

    track = mido.MidiTrack()
    now = 0
    for at, message in timed:
        track.append(message.copy(time=at - now))
        now = at
    midi = mido.MidiFile(ticks_per_beat=TICKS_PER_STEP * 4, tracks=[track])
    buffer = io.BytesIO()
    midi.save(file=buffer)
    return buffer.getvalue()


def _ticks_off_step(hit: Hit) -> int:
    """Microtiming in ticks, kept under half a step late so that the hit still belongs to its step."""
    return min(round(hit.microtiming * TICKS_PER_STEP), TICKS_PER_STEP // 2 - 1)
