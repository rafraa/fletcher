"""Tell a performance on a triplet grid from one on sixteenths.

The dataset doesn't say which performances are played in triplets. Fletcher's patterns have 16
steps per bar, so a triplet hit would land on the wrong step and teach the wrong groove. The
method and its check against known styles are in docs/research/v0.1-remi-round-trip.md.
"""

import numpy as np

# How much better the triplet grid has to explain each hit before we call it a triplet performance.
CLEARLY_TRIPLET = 0.05
MOST_HITS = 1500


def triplet_score(beat_phases: np.ndarray) -> float:
    """Above 0, a triplet grid fits better than sixteenths. A phase is 0 to 1 through a beat."""
    phases = beat_phases[:: max(1, len(beat_phases) // MOST_HITS)]
    return float((_fit(phases, 6) - _fit(phases, 4)) / len(phases))


def _fit(phases: np.ndarray, peaks: int) -> float:
    """How well evenly spaced peaks, plus some stray hits, explain the phases.

    This is a log-likelihood found by expectation maximisation, less a penalty for each parameter.
    The peaks share one shift, so playing early or late throughout doesn't look like triplets.
    """
    grid, best = np.arange(peaks) / peaks, -np.inf
    for shift in (-0.03, 0.0, 0.03):
        spread, weights, stray = 0.03, np.full(peaks, 0.9 / peaks), 0.1
        for _ in range(40):
            distance = (phases[:, None] - grid - shift + 0.5) % 1 - 0.5
            peak = np.exp(-0.5 * (distance / spread) ** 2) / (spread * np.sqrt(2 * np.pi))
            density = weights * peak
            total = density.sum(1) + stray
            share = density / total[:, None]
            belongs = max(share.sum(), 1e-9)
            shift += np.clip((share * distance).sum() / belongs, -0.02, 0.02)
            spread = np.clip(np.sqrt((share * distance**2).sum() / belongs), 0.008, 0.045)
            weights = share.sum(0) / len(phases)
            stray = max((stray / total).mean(), 1e-3)
        best = max(best, np.log(total).sum())
    return best - 0.5 * (peaks + 2) * np.log(len(phases))
