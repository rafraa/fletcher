# Fletcher

A drum assistant: describe a drum part in plain language and get a pattern you can see, play and download.

**Status:** early work on v0.1. The app shows a sample pattern on the grid. The model that writes patterns comes next. See the [plan](docs/PLAN.md).

## Run it

You need Python 3.11 or newer and Node.js 24.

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
ruff check backend
cd app && npm run lint && npm run build
```

## Licence

[MIT](LICENSE)
