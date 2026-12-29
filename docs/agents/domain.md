# Domain docs

This is a single-context repo: one `GLOSSARY.md` at the root and one set of decisions in `docs/adr/`.

## Before exploring

- Read `GLOSSARY.md`.
- Read the ADRs in `docs/adr/` that touch the area you're about to work in.

## Vocabulary

When your output names a domain concept (an issue title, a test name, a variable, a hypothesis), use the term as `GLOSSARY.md` defines it, not one of the synonyms listed under _Avoid_.

A concept missing from the glossary is a signal: either the project already has another word for it, or there is a real gap to settle with `/domain-modeling`.

## ADR conflicts

If your output contradicts an ADR, say so explicitly:

> _Contradicts ADR 0006 (Ollama serves both models), but worth reopening because…_

A planned fallback from `docs/FALLBACKS.md` is recorded as a new ADR when it is used, and its row is updated.
