# One feature per version, in a fixed order

Fletcher is built in six versions with one feature each: text to pattern (v0.1), fills (v0.2), humanize (v0.3), transcription (v0.4), practice coach (v0.5) and sample organizer (v0.6). Each version is finished, evaluated and released before the next starts, and the order follows dependencies: v0.1 builds the shared tokenizer, data pipeline, evaluation harness, agent and app; v0.2 and v0.3 reuse the same model; v0.5 builds on v0.4's transcription. Each version gets its own short design session before work starts.
