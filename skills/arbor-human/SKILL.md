---
name: arbor-human
description: Lightweight Sepia-inspired anti-slop prose rules for human-sounding RU/EN text (PRs, release notes, docs, postmortems, explanations). No LLM required for linting via arbor style check.
---

# Arbor Human (Sepia-lite)

Lightweight distillation of venue-matched human prose rules for technical writing (inspired by StoryScope / Sepia).

## Core Rules
1. **Deletion beats addition**: cut empty transitions, filler qualifiers, and throat-clearing openers before rewriting anything else.
2. **Specificity over hype**: replace vague claims ("improves performance", "повышает эффективность") with concrete facts, measurements, or mechanisms.
3. **Break AI cadence**: avoid repetitive rule-of-three lists, uniform sentence lengths, and em-dash (`—`) spam.
4. **No register drift**: keep PRs, release notes, docs, and postmortems blunt, factual, and free of marketing phrasing.
5. **Preserve payload**: never alter code, commands, paths, IDs, numbers, or quoted error strings.

## Modes
- `light`: minimal in-place cleanup for everyday replies and notes.
- `docs`: utilitarian register for release notes, PR descriptions, docs, and postmortems (what changed → impact → verification).
- `review`: flag AI tells without rewriting facts.

## Deterministic Local Check (No Model)
```sh
python arbor.py style check --file RELEASE_NOTES.md
python arbor.py style check --stdin --json
python arbor.py style set --human docs --lang ru
```
