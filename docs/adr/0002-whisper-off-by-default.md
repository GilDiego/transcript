# 2. Whisper off by default; `--whisper` turns it on

Date: 2026-12-19

## Status

Accepted

## Context

When a video had no captions, the CLI downloaded its audio and transcribed it with faster-whisper, which downloads a ~1.6 GB model on first use. The skill that calls this CLI may be published for other people, who should not get a large download they did not ask for.

## Decision

The user chose Whisper **off by default**. A video with no captions, or a local file, exits with an error that says to run again with `--whisper`. `--whisper` turns the local fallback on; `--whisper-only` (the old `--whisper`) skips captions. `--no-whisper` is gone because it is now the default. On the user's own PC the private skill always passes `--whisper`.

## Alternatives considered

- **Keep Whisper on by default** · every user gets the model download the first time a video has no captions.
- **Make faster-whisper an optional pip extra** · not done yet; the package still installs, only the model download waits for `--whisper`.

## Consequences

- Scripts or habits that relied on automatic Whisper must add `--whisper`.
- `--whisper` no longer means «skip captions»: that is `--whisper-only`.

Source: Claude Code, Obsidian thread, 2026-12-19.
