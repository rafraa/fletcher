# Fallbacks

Every major decision in Fletcher has a first choice and a planned fallback. This file
lists them with the trigger that would make us switch, so a switch is a planned move
and not a surprise. When a fallback is used, record it in an ADR (decision record)
under `docs/adr/` and update the row here.

| # | Decision | First choice | Fallback(s), in order | Switch when |
|---|---|---|---|---|
| 1 | MIDI as text | REMI (MidiTok's token names, read and written by our own code) | Our own compact drum format | The model's output quality is too low, sequences are too long for the context window, or generation takes too long (see #3) |
| 2 | Base model (all fine-tuned by us) | Qwen3-1.7B and Qwen3-4B, fine-tuned locally; the model is chosen from the test results | 1. Qwen2.5 sizes. 2. Gemma 3 (Google's open models, fine-tuned locally the same way). 3. Last resort: fine-tuning a Gemini model on Google Cloud (Vertex AI) | The Qwen models don't perform well enough on the evaluation, don't fit in 8 GB VRAM for training (even on Kaggle), or replies average more than 2 minutes. Step 3 only if every local option underperforms |
| 3 | Response time | Replies average up to 2 minutes on the laptop GPU | Streaming (the grid fills in as tokens arrive), a shorter default length, then the compact format (#1) | Waiting feels too long in practice, even under 2 minutes |
| 4 | Agent LLM | qwen3:4b, local via Ollama | Gemini API free tier, then Groq free tier | The local agent's task success rate is too low, or the two models don't fit in 8 GB of VRAM together |
| 5 | Agent LLM size (local) | qwen3:4b | qwen3:8b (the fine-tuned model may need to be unloaded while the agent runs) | 4B is too weak and the cloud fallbacks are unavailable |
| 6 | When to use the agent | Rules (simple request → model directly; multi-step → agent) | An LLM router | The rules route too many requests wrongly on the labelled routing test set |
| 7 | Agent implementation | Our own small loop (typed tools, plan → act → check → retry, step limits) | A framework (PydanticAI or LangGraph) | The loop needs features a framework already handles well: parallel branches, saved state across sessions, human approval steps |
| 8 | Running the app | Docker on the laptop, using the RTX 3070 (no APK, no hosting) | Running the backend directly in a Python virtual environment | Docker's GPU support (WSL2) fails or makes the setup too complex |
| 9 | Training compute | Laptop RTX 3070 (8 GB) for prototypes and small runs | Kaggle free GPU, then Google Colab free | A run is too long or too big for 8 GB, or the laptop throttles |
| 10 | Storage | Datasets, caches and models on D:; Docker in its default location | — | C: runs low on space |
| 11 | Writing training descriptions | Measured features → template sentence → LLM paraphrase (free tier) | Local qwen3:8b for paraphrasing, then templates only | Free-tier limits block the data run, or paraphrases change the meaning |
| 12 | Proving generated beats sound real | Real-vs-generated classifier test + distances between feature distributions | More feature-level metrics (e.g. per-drum timing and velocity statistics) | The classifier test is unstable or too easy to pass |
| 13 | Transcription test data (v4) | Public datasets (E-GMD) | One studio session on an electronic kit (audio + MIDI recorded together) | We want proof that it works on real recordings outside the dataset |
| 14 | Experiment tracking | Weights & Biases, free, with public reports | MLflow (local), then JSON logs in the repo | W&B is unavailable or its limits are hit |
| 15 | Time signatures | 4/4 only in v1 | — | **Planned change:** add other time signatures and triplets in later versions. Raise this when planning every version after v1 |
| 16 | Test-set result is weak | The sealed test set is used once per version, at the end | 1. Report the result honestly. 2. Find the cause and improve using only the training and validation sets (diagnosing-bugs skill). 3. Re-run the test after a real fix and record every run in `TEST_LOG.md` | The final test score is below the goal or below a baseline. Never re-run the test just to pick the best score |
