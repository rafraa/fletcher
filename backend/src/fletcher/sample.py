"""A fixed sample pattern, used until a model writes the patterns."""

from fletcher.pattern import STEPS_PER_BAR, Hit, Pattern, Voice

# (voice, step within the bar, microtiming, velocity)
_Hits = list[tuple[Voice, int, float, int]]

_HATS: _Hits = [
    ("closed hi-hat", 0, -0.04, 88),
    ("closed hi-hat", 2, 0.05, 54),
    ("closed hi-hat", 4, -0.02, 84),
    ("closed hi-hat", 6, 0.06, 50),
    ("closed hi-hat", 8, -0.03, 90),
    ("closed hi-hat", 10, 0.04, 56),
    ("closed hi-hat", 12, -0.02, 82),
]
_GROOVE: _Hits = [
    *_HATS,
    ("open hi-hat", 14, 0.03, 76),
    ("kick", 0, -0.05, 112),
    ("kick", 3, 0.08, 70),
    ("kick", 10, 0.02, 104),
    ("snare", 4, 0.16, 114),
    ("snare", 7, 0.10, 26),
    ("snare", 9, 0.12, 30),
    ("snare", 12, 0.18, 118),
    ("snare", 15, 0.08, 22),
]
_RIDE_BAR: _Hits = [
    ("crash", 0, -0.06, 116),
    *[("ride", step, 0.03, 92 if step % 4 == 0 else 60) for step in range(2, 16, 2)],
    ("kick", 0, -0.05, 116),
    ("kick", 6, 0.04, 82),
    ("kick", 10, 0.02, 106),
    ("snare", 4, 0.15, 116),
    ("snare", 7, 0.10, 28),
    ("snare", 12, 0.17, 118),
    ("snare", 14, 0.05, 32),
]
_FILL_BAR: _Hits = [
    *_HATS[:4],
    ("kick", 0, -0.05, 112),
    ("kick", 7, 0.06, 88),
    ("snare", 4, 0.16, 116),
    ("snare", 8, -0.08, 62),
    ("snare", 8, 0.12, 108),
    ("snare", 9, 0.04, 78),
    ("high tom", 10, 0.02, 104),
    ("high tom", 11, -0.03, 84),
    ("mid tom", 12, 0.04, 108),
    ("mid tom", 13, -0.02, 88),
    ("low tom", 14, 0.06, 114),
    ("low tom", 15, 0.02, 98),
]


def write_sample_pattern(description: str) -> Pattern:
    """Return the same laid-back pattern for every description."""
    bars = [_GROOVE, _GROOVE, _RIDE_BAR, _FILL_BAR]
    hits = [
        Hit(voice=voice, step=bar * STEPS_PER_BAR + step, microtiming=timing, velocity=velocity)
        for bar, bar_hits in enumerate(bars)
        for voice, step, timing, velocity in bar_hits
    ]
    return Pattern(tempo=96, bars=len(bars), hits=tuple(hits))
