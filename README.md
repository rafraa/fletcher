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

## Check it

```bash
pytest backend
ruff check backend scripts
cd app && npm run lint && npm run build
```

## Drum sounds

The drum sounds come from [Virtuosity Drums](https://github.com/sfzinstruments/virtuosity_drums) by Versilian Studios and Karoryfer Samples, played by Austin McMahon and recorded at Virtuosity Musical Instruments in Boston. They are in the public domain ([CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)). `scripts/build_kit.py` trims and mixes them, and makes the mid tom by tuning up the low tom.

## Licence

[MIT](LICENSE), except the drum sounds, which stay CC0.
