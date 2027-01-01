# Architecture decision records

One file per decision, numbered in order; numbers are never reused. Format: Michael Nygard,
[Documenting Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
(2011), plus *Alternatives considered*. Read the matching ADR before changing what it covers.

A decision that changes is never edited away: write a new ADR and mark the old one
`Superseded by NNNN`.

Every ADR here is written as public documentation: the project's reasons, without quotes or conversations.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-whisper-off-by-default.md) | Whisper off by default; `--whisper` turns it on | Accepted |
| [0003](0003-whisper-optional-extra.md) | faster-whisper only comes with the `[whisper]` extra | Accepted |
| [0004](0004-share-with-uvx-from-a-public-repo.md) | Share the CLI with `uvx` from a public repo; the README points to the skill | Accepted (not built yet) |
| [0005](0005-mit-license.md) | MIT license for the public repo | Accepted |
| [0006](0006-original-audio-language-never-a-dub.md) | Write the original audio language, never a dub | Accepted |
| [0007](0007-whisper-files-have-their-own-name.md) | Whisper transcripts are saved as `.whisper.md` | Accepted |
| [0008](0008-yt-dlp-for-the-captions.md) | yt-dlp for the captions, with youtube-transcript-api as the second option | Accepted |
| [0009](0009-raw-text-without-a-language-model.md) | Raw text without a language model | Accepted |
