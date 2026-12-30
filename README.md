# Fletcher

A drum assistant: describe a drum part in plain language and get a pattern you can see, play and download.

**Status:** early work on v0.1. A general language model writes the pattern, and the app shows it, plays it in a loop at any BPM and saves it as MIDI. Training a model on real drumming comes next. See the [plan](docs/PLAN.md).

## Run it

You need Python 3.11 or newer, Node.js 24 and [Ollama](https://ollama.com). Get the model that writes patterns (2.5 GB):

```bash
ollama pull qwen3:4b
```

To use another model, set `FLETCHER_MODEL` to its name. Any server with an OpenAI-style chat API works if you set `FLETCHER_MODEL_URL`, which is `http://127.0.0.1:11434/v1` by default.

Start the backend from the repository root:

```bash
python -m venv .venv
source .venv/Scripts/activate   # Linux and macOS: source .venv/bin/activate
pip install -e "backend[dev]"
uvicorn fletcher.api:create_app --factory --reload
```

In a second terminal, start the app and open http://localhost:5173:

```bash
cd app
npm install
npm run dev
```

## Prepare the training data

The training data is the [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove) by Google Magenta ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Download `groove-v1.0.0-midionly.zip` from that page and unpack it into `data/groove`. Then turn it into patterns, which takes about a minute:

```bash
pip install -e training
python -m fletcher_training.prepare_patterns data/groove/groove data/patterns
```

`data/patterns/report.json` says how many performances were used, and how many were left out and why. The test split is sealed: it is counted, but its music is never opened. Each performance is cut once for every length from 1 to 8 bars, so the same bar is in patterns of different lengths.

Next, measure every pattern and describe it in a sentence:

```bash
python -m fletcher_training.describe_patterns data/patterns data/described
```

What the words mean, and the limits behind them, is in [words and limits](docs/research/v0.1-words-and-limits.md).

## Check it

```bash
pytest backend
pytest training
ruff check backend scripts training
cd app && npm run lint && npm run build
```

## Drum sounds

The drum sounds come from [Virtuosity Drums](https://github.com/sfzinstruments/virtuosity_drums) by Versilian Studios and Karoryfer Samples, played by Austin McMahon and recorded at Virtuosity Musical Instruments in Boston. They are in the public domain ([CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)). `scripts/build_kit.py` trims and mixes them, and makes the mid tom by tuning up the low tom.

## Licence

[MIT](LICENSE), except the drum sounds, which stay CC0.
