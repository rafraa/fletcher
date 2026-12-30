"""PROTOTYPE, throwaway. Question (issue #3): how many beats have a triplet or swung feel?

Run: python training/prototype_triplet_feel.py <groove folder>
Fits each performance to a sixteenth grid and to a triplet grid (6 per beat). Each fit has its own overall
early/late shift, spread and stray hits, so rushing or dragging alone doesn't look like triplets.
A first attempt that only counted hits near 1/3 and 2/3 of the beat was wrong: it called early sixteenths triplets.
"""
import collections
import csv
import sys
from pathlib import Path

import numpy as np
from symusic import Score

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(sys.argv[1])
VOICE = {38: 1, 40: 1, 37: 1, 42: 2, 22: 2, 44: 2, 46: 3, 26: 3, 43: 4, 58: 4, 45: 5, 47: 5, 48: 6, 50: 6,
         49: 7, 55: 7, 57: 7, 52: 7, 51: 8, 59: 8, 53: 8, 36: 0}


def fit(ph, k):
    """Log-likelihood of beat phases (0-1) under k evenly spaced peaks plus a uniform floor."""
    grid, best = np.arange(k) / k, -np.inf
    for shift in (-0.03, 0.0, 0.03):
        sd, w, bg = 0.03, np.full(k, 0.9 / k), 0.1
        for _ in range(40):
            d = (ph[:, None] - grid - shift + 0.5) % 1 - 0.5
            p = w * np.exp(-0.5 * (d / sd) ** 2) / (sd * 2.5066)
            tot = p.sum(1) + bg
            g = p / tot[:, None]
            shift += np.clip((g * d).sum() / g.sum(), -0.02, 0.02)
            sd = np.clip(np.sqrt((g * d ** 2).sum() / g.sum()), 0.008, 0.045)
            w, bg = g.sum(0) / len(ph), max((bg / tot).mean(), 1e-3)
        best = max(best, np.log(tot).sum())
    return best - 0.5 * (k + 2) * np.log(len(ph))


res, gaps, by = [], [], collections.defaultdict(list)
for r in csv.DictReader(open(ROOT / "info.csv")):
    if r["split"] == "test" or r["time_signature"] != "4-4" or r["beat_type"] != "beat":
        continue
    notes = Score(ROOT / r["midi_filename"]).tracks[0].notes
    t = np.array([n.time for n in notes])
    bars = max(1, round(t.max() / 1920 + 0.499))
    last = {}
    for n in sorted(notes, key=lambda n: n.time):
        v, step = VOICE[n.pitch], (n.time + 60) // 120
        if v in last and last[v][1] == step:
            gaps.append((n.time - last[v][0]) / 480 * 60000 / int(r["bpm"]))
        last[v] = (n.time, step)
    ph = (t % 480) / 480
    ph = ph[:: max(1, len(ph) // 1500)]
    score = (fit(ph, 6) - fit(ph, 4)) / len(ph)  # above 0: triplet grid explains it better
    res.append((score, bars, r["style"], r["id"]))
    by[r["style"]].append(score)

s = np.array([x[0] for x in res])
b = np.array([x[1] for x in res])
print(f"{len(res)} performances, {b.sum()} bars")
for lo, hi, name in ((0.05, 9, "clearly triplet"), (-0.05, 0.05, "unclear"), (-9, -0.05, "clearly sixteenth")):
    m = (s > lo) & (s <= hi)
    print(f"{name}: {m.sum()} performances ({100 * m.mean():.0f}%), {100 * b[m].sum() / b.sum():.0f}% of bars;",
          collections.Counter(x[2].split("/")[0] for x, k in zip(res, m) if k).most_common(8))
print("\nKNOWN STYLES (share of performances where the triplet grid wins)")
for name, keys in (("should be triplet", ("swing", "shuffle", "12-8", "12/8")), ("should be sixteenth", ("punk", "disco", "samba", "songo"))):
    for st, v in sorted(by.items()):
        if any(k in st for k in keys):
            print(f"  {name}: {st}: {sum(x > 0 for x in v)}/{len(v)}, scores {np.round(v, 2).tolist()[:8]}")
print("\nrock:", np.histogram(by["rock"], bins=[-9, -.3, -.1, -.05, 0, .05, .1, .3, 9])[0].tolist(), "(bins -.3 -.1 -.05 0 .05 .1 .3)")
g = np.array(gaps)
print(f"\nREPEATED HITS on one voice in one step: {len(g)}; gap ms 10/50/90%: {np.percentile(g, [10, 50, 90]).round().tolist()}; "
      f"under 15 ms (double triggers): {100 * (g < 15).mean():.0f}%")
