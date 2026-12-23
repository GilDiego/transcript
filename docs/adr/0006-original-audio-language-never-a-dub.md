# 6. Write the original audio language, never a dub

Date: 2026-12-22

## Status

Accepted

## Context

YouTube auto-dubs videos into many languages. On `4dgCIiKzS8Q` (English original) the CLI
wrote Bengali: the English speech recognition existed only as `en-orig`, which the yt-dlp
provider skipped, and the fallback provider took the first auto track, a dub.

A transcript should have the words that were really said, whatever their language.

## Decision

We write the language YouTube marks as the original audio. When that language has no real
captions, we write no captions at all (with `--whisper`, the audio is transcribed), never
those of a dub. No language is preferred by name. Videos with a single audio language keep
the previous rules, and `--lang` still adds other languages.

## Alternatives considered

- **Prefer English on dubbed videos** · dropped: the original can be any language.
- **Fall back to a dub when the original has no captions** · it would pass a machine dub off
  as the video.

## Consequences

A dubbed video without captions in its original language now fails unless `--whisper` is on.
Do not reintroduce a fallback to another language without a new ADR.
