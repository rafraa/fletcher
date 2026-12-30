# Fletcher plan

Fletcher is a drum assistant built around two things: **fine-tuning** a small open LLM to write and edit drum patterns, and an **agent** that handles requests needing several steps. Every claim about it is backed by objective measurements against baselines.

Vocabulary: [GLOSSARY.md](../GLOSSARY.md). Decisions: [docs/adr/](adr/). Planned fallbacks: [FALLBACKS.md](FALLBACKS.md).

## Versions

| Version | Feature | Builds on |
|---|---|---|
| v0.1 | **Text to pattern:** a description in, a playable pattern out | builds the shared tokenizer, data pipeline, fine-tuning, evaluation harness, agent and app |
| v0.2 | **Fills:** a fill that fits a given pattern | v0.1 model, new task |
| v0.3 | **Humanize:** a stiff pattern in, the same hits with a human groove out | v0.1 model, new task |
| v0.4 | **Transcription:** a drum recording in, a pattern out | first audio model (E-GMD) |
| v0.5 | **Practice coach:** feedback on timing and velocity against a click | v0.4 transcription + agent |
| v0.6 | **Sample organizer:** sort one-shot drum samples by voice and character | audio classifier |
| v1.0 | All six features finished and polished | |

Each version gets a short design session (`/mattpocock-skills:grill-with-docs`) before work starts, and ends with a GitHub Release: results summary, Hugging Face model link and a 30-second demo video.

### Roadmap items not to lose

- **Time signatures and triplets.** v0.1 supports 4/4 only. Other time signatures (3/4, 6/8, 7/8…) and triplet grids are planned. Raise this in the design session of every version from v0.2 on.
- **Grid editing** in the app (tap a step to add or remove a hit).
- **Saved history** of generated patterns.

## v0.1 scope

- **Patterns:** 4/4 only, 1–8 bars (default 4), 16 steps per bar, the nine voices.
- **Data:** the Groove MIDI Dataset (GMD), with its official train/validation/test split.
- **Descriptions for training:** measure each pattern (density per voice, swing, syncopation, ghost notes, feel), turn the measurements into a sentence, then paraphrase it a few ways with an LLM.
- **Tokens:** REMI ([ADR 0002](adr/0002-remi-tokens-with-compact-format-fallback.md)).
- **Model:** QLoRA fine-tunes of Qwen3-1.7B and Qwen3-4B; the final model is chosen from the evaluation results ([ADR 0001](adr/0001-fine-tune-a-small-open-llm-on-midi-as-text.md)).
- **Agent:** our own loop on local qwen3:4b; rules route direct requests and agent requests ([ADR 0004](adr/0004-our-own-agent-loop.md), [ADR 0005](adr/0005-agent-only-for-agent-requests.md)).
- **App:** one screen with a description box, the pattern grid, play/stop, BPM, MIDI download and the demo gallery. The server renders audio with CC0 drum samples.
- **Running it:** `docker compose up` starts the backend, Ollama and the front end on the laptop GPU ([ADR 0003](adr/0003-run-locally-on-one-8gb-gpu.md)). Replies average at most 2 minutes.

## Evaluation

Fixed before training ([ADR 0007](adr/0007-objective-evaluation-with-a-sealed-test-set.md)):

- **Model metrics:** valid output rate; prompt adherence (tempo, length, density per voice, feel); realness test; distances between real and generated feature distributions (microtiming, velocity, density, syncopation).
- **Baselines:** the same Qwen model prompted only; qwen3:8b prompted only; retrieval of the best-matching real pattern; a random real pattern.
- **Agent metrics:** on the agent task set, the task success rate, tool-call errors, steps and time, comparing qwen3:4b with a hosted free-tier model.
- **Routing metric:** how often the rules route requests correctly, on a labelled set.
- **Sealed test set:** used once per version for the final numbers; every use is logged in `docs/TEST_LOG.md`.

Training runs are tracked in Weights & Biases, with public reports linked from the README.

## Repository

```
fletcher/
├── training/   # data pipeline, tokenizer, descriptions, fine-tuning, Kaggle notebooks
├── eval/       # metrics, baselines, realness test, reports
├── backend/    # FastAPI, model access, agent and tools, audio rendering
├── app/        # React + TypeScript front end (Vite)
├── scripts/    # one-off tools, such as building the drum kit
├── docs/       # PLAN, FALLBACKS, ADRs, research notes, TEST_LOG
└── GLOSSARY.md
```

Public on GitHub under the MIT licence, with credit for the Groove MIDI Dataset and E-GMD (CC BY 4.0) and the base models' licences in the README and model cards. Datasets, caches and models live on D:; Docker keeps its default location.

## How we work

1. **Plan:** a design session per version, then `/mattpocock-skills:to-spec` and `/mattpocock-skills:to-tickets` to turn it into GitHub issues.
2. **Build:** one branch per issue, test-first with `tdd`, throwaway experiments with `prototype`, facts gathered with `research`, module boundaries with `codebase-design`, and `diagnosing-bugs` when something breaks.
3. **Commit:** small commits with clear prefixes (`feat:`, `fix:`, `test:`, `docs:`), pushed often.
4. **Review:** `code-review`, then `pr` for the description, then merge. CI runs the tests and linting on every PR.
5. **Release:** tag the version, publish the results, the model and the demo video.

The README gets a "How this was built" section describing this workflow with Claude Code.

## Accounts (set up with a `wizard` step when first needed)

GitHub repository, Hugging Face, Weights & Biases, Kaggle, and free-tier API keys for Gemini and Groq. Keys live only in a local `.env` file that is never committed.
