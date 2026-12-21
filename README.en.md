# Context Arbor

[Русский](README.md) | **English**

Local linked project memory, code indexing, session continuity, CLI output compression, and output-style controls for Claude Code, Codex CLI, and other coding agents.

- **Single file (`arbor.py`), Python 3.10+ stdlib only** — zero external packages, zero servers, zero databases to run.
- **No model calls by default** — Markdown vault in Obsidian/Git is the source of truth; `.arbor/memory.sqlite` (SQLite FTS5) is a rebuildable cache.
- **One optional model integration (`Jev`)** — disabled by default, enabled manually per project via OpenRouter Decisions API (`~typesafe/jev-latest`).

Context Arbor does not promise magic token savings. It reduces what gets multiplied on every turn (`turns × context_size`), keeps stale decisions out of context, and measures actual usage (`arbor stats`, `arbor ui`).

## Quick Install

In any project root:

```powershell
irm https://raw.githubusercontent.com/renf0x/context-arbor/main/install.ps1 | iex
```

```sh
curl -fsSL https://raw.githubusercontent.com/renf0x/context-arbor/main/install.sh | bash
```

From a local clone:

```sh
python install.py /path/to/project --agents all
```

Or install the Claude Code mod (`mod/arbor`) from this repo's plugin marketplace:

```sh
claude plugin marketplace add renf0x/context-arbor
claude plugin install arbor@context-arbor
```

## Core Capabilities

| Area | Commands | What it does |
|---|---|---|
| **Ringed Markdown memory** | `memory query`, `context`, `check`, `rotate`, `open` | Hot (`NOW.md`, ~1500 tok), warm (`architecture.md`, ~400 tok English facts; `decisions.md`, `bugs.md`, `investigations.md`), cold (`archive/`). |
| **SQLite FTS5 cache** | `memory index [--rebuild]` | Stat-synced `.arbor/memory.sqlite` (`unicode61` + `bm25()`); automatic fallback to lexical scan. |
| **Temporal windows & typed edges** | `memory trace <ID>`, `--as-of DATE`, `--include-superseded`, `--valid-until`, `--provenance` | 5 hand-filled `Relations:` edge types (`supersedes`, `caused-by`, `blocks`, `depends-on`, `relates-to`). Superseded and expired entries stay hidden by default. |
| **Code index (brace-aware)** | `code map`, `find`, `outline`, `show`, `refs` | Python via `ast`; JS/TS/Go/Rust/Java/Kotlin/C#/PHP with string/comment-aware `{}` block bounds. |
| **CLI compression & scratch** | `compress [on\|off\|status\|-- CMD]`, `scratch list\|show\|clean` | Strips ANSI, progress bars, passing test noise, and duplicate lines; offloads heavy dumps (>8 KB) to `.arbor/scratch/`. Optional `PreToolUse` Bash hook via `compress on` (prefers `rtk` when `--backend auto`). |
| **Session compaction** | `session save`, `restore`, `compaction`, `limit`, `stats --simulate-compact` | Replays your own transcripts to pick the cheapest auto-compact window (200k was 0.85x vs 2.00x at ~967k on 4,739 measured turns). |
| **Output style (opt-in)** | `style set\|status\|prompt\|check\|reset` | Caveman-inspired terse modes (`lite`, `full`, `ultra`) + Sepia-lite human prose rules (`light`, `docs`, `review`) + deterministic RU/EN anti-slop linter (`style check`). |
| **Offline chronicle UI** | `ui --open`, `ui --serve` | Single static HTML report (CSP `default-src 'none'`); `--serve` binds `127.0.0.1` for local Jev settings. |

## Measured Results

Benchmarks live in `bench/` and include a `nomem` control arm to isolate Claude Code's built-in Auto Memory (~3.4–4k tokens saved by turning it off alone):

- **`memory` suite (19 tasks × 3, Sonnet):** `arbor` vs `control` **-42% context / -36% steady cost**; `arbor` vs `nomem` **-26% / -21%** at equal accuracy (`1.00`).
- **`co-mem` suite (6 cross-lingual tasks × 3, Sonnet):** opt-in `jev` vs `control` **-54% context / -67% steady cost** (memory reads 2,290 → 60 tokens; accuracy `1.00` vs `0.97`).
- **`co` suite (`bug016-autosave`):** `arbor` vs `control` **-27% context**; push-injection `jev` added **+46% context** when notes were irrelevant (why Jev stays opt-in).
- **2-round live React/Vite test (`f:\arbor-portfolio`):** Round 2 used **`arbor code show` for 100% of code reads** (`0` full-source `read_file` calls), `arbor compress -- npm run build` ran in 334 ms with zero footer bloat, and `arbor style check` scored **0–5/100 (`clean`)** across 1,160+ Russian words.

## License

MIT — see [LICENSE](LICENSE).
