# Fletcher

A drum assistant: a small open LLM fine-tuned on drum MIDI, plus an agent for requests that need several steps. Runs locally in Docker on one 8 GB laptop GPU.

## Where decisions live

- `docs/PLAN.md`: scope of each version, evaluation, repository layout. Read before starting or scoping work.
- `docs/adr/`: decisions already made. Read before proposing a different design.
- `docs/FALLBACKS.md`: the agreed next move and its trigger. Read when a first choice underperforms.

## Gotchas

- **Storage:** datasets, model downloads, caches and virtual environments go on D:. Docker keeps its default location. The `HF_HOME` value in `.env` points Hugging Face there.
- **GPU:** ask before training, benchmarks or long generation runs. The GPU is a laptop's and shared with everything else on it.
- **Sealed test set:** develop against the train and validation splits. The test split is opened once per version, for final results, and each use is logged in `docs/TEST_LOG.md`.
- **Base model:** present the evaluation evidence for each candidate; the maintainer picks.
- **Time signatures:** v0.1 is 4/4 only. Raise other time signatures and triplets in every design session from v0.2 on.

## Workflow

One branch per issue, then a PR into `main`. Commit after each meaningful step with a `feat:`, `fix:`, `test:`, `docs:` or `chore:` prefix, and push often.

## Agent skills

### Issue tracker

GitHub issues on `rafraa/fletcher`, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels, unchanged. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context. See `docs/agents/domain.md`.
