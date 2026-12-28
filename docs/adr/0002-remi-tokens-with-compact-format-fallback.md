# REMI tokens for MIDI, with a compact drum format as the fallback

Patterns are converted to text with the standard REMI tokenization (via MidiTok), because it is published, well understood and compares with research. REMI sequences are long, so if output quality, context length or generation time become a problem, we switch to our own compact drum format (one token per step with microtiming and velocity), recorded in a new ADR. Changing the format means retraining every model, so the switch must be made early.
