"""PROTOTYPE, throwaway. Question (issue #3): what do real patterns lose as REMI text, and how long is it?

Run: python training/prototype_remi_round_trip.py <groove folder> <qwen tokenizer.json>
Uses the train and validation splits only. Prints everything, saves nothing.
"""
import collections
import csv
import sys
from pathlib import Path

import numpy as np
from miditok import REMI, TokenizerConfig
from symusic import Note, Score, Tempo, TimeSignature, Track
from tokenizers import Tokenizer

sys.stdout.reconfigure(encoding="utf-8")
ROOT, QWEN = Path(sys.argv[1]), Tokenizer.from_file(sys.argv[2])
TPQ, STEP, BAR, LEAD = 480, 120, 1920, 60  # LEAD: half a step, so early downbeats stay in their bar
VOICES = {36: [36], 38: [38, 40, 37], 42: [42, 22, 44], 46: [46, 26], 43: [43, 58], 47: [45, 47],
          50: [48, 50], 49: [49, 55, 57, 52], 51: [51, 59, 53]}
TO_VOICE = {p: v for v, ps in VOICES.items() for p in ps}
LETTER = dict(zip(VOICES, "KSHOLMTCR"))


def pct(a, b):
    return f"{100 * a / max(b, 1):.1f}%"


def dist(x):
    return "median {:.0f}, 95% {:.0f}, max {:.0f}".format(*np.percentile(x, [50, 95, 100]))


rows = [r for r in csv.DictReader(open(ROOT / "info.csv")) if r["split"] != "test" and r["time_signature"] == "4-4"]
perf = []
for r in rows:
    notes = Score(ROOT / r["midi_filename"]).tracks[0].notes
    hits = sorted((n.time, TO_VOICE[n.pitch], n.velocity) for n in notes if n.pitch in TO_VOICE)
    perf.append((r, hits))
beats = [(r, h) for r, h in perf if r["beat_type"] == "beat"]
print("== DATA (train + validation, 4/4)")
for kind in ("beat", "fill"):
    sel = [(r, h) for r, h in perf if r["beat_type"] == kind]
    bars = [round((h[-1][0] + LEAD) / BAR + 0.499) for _, h in sel]
    print(f"{kind}: {len(sel)} performances, {sum(bars)} bars, length in bars {dist(bars)}")
    for split in ("train", "validation"):
        print("  ", split, sum(r["split"] == split for r, _ in sel), "performances,",
              sum(b for b, (r, _) in zip(bars, sel) if r["split"] == split), "bars")


def windows(hits, n):
    """Non-overlapping n-bar patterns. Times are relative to the bar line and can be slightly negative."""
    out = collections.defaultdict(list)
    for t, v, vel in hits:
        k = (t + LEAD) // (BAR * n)
        out[k].append((t - k * BAR * n, v, vel))
    return [w for k, w in sorted(out.items()) if (k + 1) * BAR * n <= hits[-1][0] + BAR]


print("\n== STEP GRID (beats)")
total = same_step = early = down = 0
for _, h in beats:
    cells = collections.Counter(((t + LEAD) // STEP, v) for t, v, _ in h)
    total += len(h)
    same_step += len(h) - len(cells)
    first = [t % BAR for t, _, _ in h if (t + LEAD) % BAR < STEP]
    down += len(first)
    early += sum(t >= BAR - LEAD for t in first)
print(f"{total} hits; second hit of one voice on one step: {pct(same_step, total)}")
print(f"hits on beat 1 played before the bar line: {pct(early, down)}")
off = collections.defaultdict(list)
for r, h in beats:
    for t, _, _ in h:
        s = (t + LEAD) // STEP
        off[s % 4].append((t - s * STEP) / TPQ * 60000 / int(r["bpm"]))
for q, name in enumerate(("on the beat", "2nd sixteenth", "off-beat eighth", "4th sixteenth")):
    print(f"   {name}: {len(off[q])} hits, microtiming ms median {np.median(off[q]):+.1f}, "
          f"10-90% {np.percentile(off[q], 10):+.0f} to {np.percentile(off[q], 90):+.0f}")
w4 = [(int(r["bpm"]), w) for r, h in beats for w in windows(h, 4)]
print(f"{len(w4)} four-bar patterns; first bar has a hit before its bar line: {pct(sum(w[0][0] < 0 for _, w in w4), len(w4))}")


def make(res, vel=32):
    return REMI(TokenizerConfig(beat_res={(0, 4): res}, num_velocities=vel, use_tempos=False,
                                use_time_signatures=False, use_programs=False, use_pitchdrum_tokens=True,
                                use_note_duration_programs=list(range(1, 128))))


def encode(tok, w, lead):
    s = Score(TPQ)
    s.tempos.append(Tempo(0, 120))
    s.time_signatures.append(TimeSignature(0, 4, 4))
    tr = Track(program=0, is_drum=True)
    for t, v, vel in w:
        if t + lead >= 0:
            tr.notes.append(Note(t + lead, 30, v, vel))
    s.tracks.append(tr)
    out = tok(s)
    return out[0] if isinstance(out, list) else out


def round_trip(tok, w, lead):
    seq = encode(tok, w, lead)
    # MidiTok 3.1.2 crashes on program -1 here, so pass program 0 as drums and give program 0 no durations.
    back = tok.decode([seq], programs=[(0, True)])
    scale = TPQ / back.ticks_per_quarter
    got = [(n.time * scale - lead, n.pitch, n.velocity) for tr in back.tracks for n in tr.notes]
    return seq.tokens, got


print("\n== ROUND TRIP through MidiTok REMI (four-bar beats, real tempo)")
for res in (8, 12, 24, 48):
    for vel in ((32,) if res != 24 else (32, 64)):
        tok, lost, extra, dt, dms, dv, wrong_step, n = make(res, vel), 0, 0, [], [], [], 0, 0
        for bpm, w in w4:
            _, got = round_trip(tok, w, LEAD)
            for v in VOICES:
                a = sorted((t, x) for t, p, x in w if p == v)
                b = sorted((t, x) for t, p, x in got if p == v)
                n += len(a)
                if len(a) != len(b):
                    lost += max(0, len(a) - len(b))
                    extra += max(0, len(b) - len(a))
                    continue
                for (t, x), (u, y) in zip(a, b):
                    dms.append(abs(t - u) / TPQ * 60000 / bpm)
                    dv.append(abs(x - y))
                    wrong_step += (t + LEAD) // STEP != (u + LEAD) // STEP
        print(f"res {res:2d}, {vel} velocities, vocab {len(tok.vocab):3d}: lost {pct(lost, n)}, extra {pct(extra, n)}, "
              f"timing error ms mean {np.mean(dms):.1f} / 95% {np.percentile(dms, 95):.1f} / max {max(dms):.1f}, "
              f"moved to another step {pct(wrong_step, n)}, velocity error mean {np.mean(dv):.1f} max {max(dv)}")
tok = make(24)
lost0 = sum(len(w) - len(round_trip(tok, w, 0)[1]) for _, w in w4)
print(f"res 24 without the half-step lead-in: lost {pct(lost0, sum(len(w) for _, w in w4))} of hits")


def compact(w):
    """One group per step: voice, microtiming in 1/6 steps, velocity in 32 levels."""
    steps = collections.defaultdict(dict)
    for t, v, vel in w:
        s = (t + LEAD) // STEP
        if vel > steps[s].get(v, (0, 0))[0]:
            steps[s][v] = (vel, round((t - s * STEP) / 20))
    text, count, bar = [], 0, -1
    for s in sorted(steps):
        while bar < s // 16:
            bar += 1
            count += 1
            text.append("|")
        count += 1 + 2 * len(steps[s])  # step, then (voice + microtiming) and velocity per hit
        text.append(f"{s % 16}" + "".join(f"{LETTER[v]}{vel // 4}{d:+d}" for v, (vel, d) in steps[s].items()))
    return " ".join(text), count


print("\n== LENGTH IN TOKENS (beats, resolution 24)")
for n in (1, 2, 4, 8):
    ws = [w for _, h in beats for w in windows(h, n)]
    ws = ws[:: max(1, len(ws) // 1500)]
    t = [round_trip(tok, w, LEAD)[0] for w in ws]
    c = [compact(w) for w in ws]
    print(f"{n} bars ({len(ws)} patterns)")
    print("   REMI, own tokens      ", dist([len(x) for x in t]))
    print("   REMI, plain text      ", dist([len(QWEN.encode(" ".join(x)).ids) for x in t]))
    print("   compact, own tokens   ", dist([x[1] for x in c]))
    print("   compact, plain text   ", dist([len(QWEN.encode(x[0]).ids) for x in c]))
print("sample REMI:", " ".join(t[0][:24]))
print("sample compact:", c[0][0][:150])
