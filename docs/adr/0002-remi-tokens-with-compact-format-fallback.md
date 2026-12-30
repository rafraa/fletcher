# REMI tokens for MIDI, with a compact drum format as the fallback

Patterns are converted to text with the standard REMI tokenization (as in MidiTok), because it is published, well understood and compares with research. REMI sequences are long, so if output quality, context length or generation time become a problem, we switch to our own compact drum format (one token per step with microtiming and velocity), recorded in a new ADR. Changing the format means retraining every model, so the switch must be made early.

## Update: our own reader and writer

The text uses MidiTok's REMI token names at 24 positions per beat and 32 velocities, with a `Tempo_` token first so that the text holds the whole pattern. Fletcher reads and writes it with its own code instead of MidiTok. MidiTok skips a wrong token without saying so, and we need the reason to retry, to report errors and to measure the valid output rate. The measurements behind the settings are in the [prototype notes](../research/v0.1-remi-round-trip.md).
