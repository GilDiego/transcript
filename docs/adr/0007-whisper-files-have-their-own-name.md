# 7. Whisper transcripts have their own file name

Date: 2026-12-24

## Status

Accepted

## Context

Captions and Whisper wrote the same `<title> [<id>].md`. Transcribing a downloaded video with
`--whisper` in the folder that already held its captions replaced them without a warning.

## Decision

Whisper always writes `<name>.whisper.md`. Captions keep `<name>.md`.

## Alternatives considered

- **Add a number when the file exists** · the name would depend on what is in the folder, and
  every repeated run would leave one more file.
- **Ask before replacing** · the CLI also runs inside scripts, with nobody to answer.

## Consequences

Both transcripts of a video can live in one folder, and the name says which is which. Repeating
a run replaces only its own file. Whisper files written before this change keep the old name.
