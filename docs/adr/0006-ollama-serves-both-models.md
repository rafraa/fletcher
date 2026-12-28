# Ollama serves both the fine-tuned model and the agent model

The fine-tuned model is exported to GGUF and served by Ollama, the same runtime that serves the agent model (qwen3:4b), so one process manages GPU memory for both. Serving the fine-tuned model from Hugging Face Transformers inside the backend would give more control but would put two runtimes in competition for the same 8 GB of VRAM. The GGUF export also lets anyone run the published model with `ollama run`.
