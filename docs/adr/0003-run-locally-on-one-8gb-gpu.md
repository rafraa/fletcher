# Run locally with Docker on one 8 GB laptop GPU

Fletcher runs as a Docker Compose app on a single laptop with an RTX 3070 (8 GB): a FastAPI backend, Ollama serving the models on the GPU, and a React + TypeScript front end in the browser. There is no mobile app and no hosted deployment, so the GPU is always available and nothing depends on a remote server. Every model choice must fit this budget: the fine-tuned model and the agent model must fit in 8 GB of VRAM together, and replies should average at most 2 minutes.

## Considered Options

- **A mobile app (Android APK) with a hosted backend:** rejected because hosting on a free CPU made generation too slow and the build tooling added complexity without improving the models.
