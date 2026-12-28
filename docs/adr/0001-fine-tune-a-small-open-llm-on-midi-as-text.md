# Fine-tune a small open LLM on MIDI written as text

Fletcher generates patterns with a small general-purpose open LLM (candidates Qwen3-1.7B and Qwen3-4B), fine-tuned with QLoRA on drum MIDI converted to text tokens. A pretrained LLM already understands descriptions like "laid-back" or "busy hats", so one model can read plain language and write patterns, and three of the six features (generation, fills, humanizing) become text-to-text tasks for the same model. The final model is picked from evaluation results.

## Considered Options

- **A music-specific pretrained model** (e.g. the Anticipatory Music Transformer): strong on MIDI, but trained on whole songs rather than drums and not conditioned on text.
- **A small transformer trained from scratch:** fast and cheap, but it only understands fixed tags, not free text.

## Consequences

Fallback order if the Qwen candidates underperform is in [FALLBACKS.md](../FALLBACKS.md) row 2.
