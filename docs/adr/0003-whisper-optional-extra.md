# 3. faster-whisper only comes with the `[whisper]` extra

Date: 2026-12-21

## Status

Accepted

## Context

ADR 0002 turned Whisper off by default, so the ~1.6 GB model is only downloaded with `--whisper`. But faster-whisper, the engine that runs that model, was still a base dependency: everyone who installed the CLI for captions got it, though it does nothing without the model. The CLI is meant to be shared (for example, run with `uvx` straight from GitHub by someone who only wants captions).

## Decision

The user chose to keep the engine and the model together: faster-whisper (and its pinned `av`) moves to the optional `[whisper]` extra. `[cuda]` includes `[whisper]`. A plain install handles captions only. `--whisper` or `--whisper-only` without the extra fails at once, before any download, with a message that says how to install it.

## Consequences

- The captions-only install is lighter; nothing about Whisper is installed unless asked.
- The user's PC is unchanged: it installs `.[cuda,dev]`, which brings faster-whisper.
- Anyone who wants Whisper installs `transcript[whisper]` (or `[cuda]`).
