# Plan: transcript

The current features are described in the [PRD](PRD.md).

## Implemented

| Change | Pull request |
|---|---|
| First version: captions, Whisper, playlists and local files | Direct commits, 2026-12-12 |
| Original language in videos with dubs | [#1](../../../pull/1), [#9](../../../pull/9) |
| Whisper off by default | [#2](../../../pull/2) |
| Whisper as an optional extra | [#3](../../../pull/3) |
| MIT license, and use from GitHub with `uvx` | [#5](../../../pull/5), [#7](../../../pull/7) |
| One verification command in CI, and corrections of three input errors | [#10](../../../pull/10) |
| Separate name for the files of Whisper | [#11](../../../pull/11) |
| Skill that covers local files and a missing uv | [#13](../../../pull/13) |

Pull requests [#6](../../../pull/6), [#12](../../../pull/12) and [#14](../../../pull/14) merged `develop` into `main`.
[#8](../../../pull/8) changed only how GitHub shows the records.

## Planned

No change is planned.

## Known limitations

### Captions

- **Changes in YouTube.** A change of YouTube can stop the captions, the metadata or the audio until the libraries have
  a new version. YouTube can also block the address of a server.
- **Metadata from yt-dlp only.** The second provider replaces only the captions. If yt-dlp cannot read the video, the
  program ends with an error.
- **Language that is not available.** If `--lang` requests a language that the video does not have, the program writes
  only the original. It shows no message and ends without an error.
- **Unknown original language.** If YouTube gives no information about the language, the program prefers the English
  captions written by a person.
- **Generated captions.** They can have no punctuation, so a paragraph can end in the middle of a sentence.

### Local transcription

- **Speed without a graphics card.** The processor is much slower. The measurements are in the
  [README](../README.md#speed-rtx-3070-8-gb-large-v3-turbo-float16).
- **Graphics card.** The `[cuda]` extra installs the libraries of Windows. The user installs them on Linux.
- **One language.** Whisper detects one language for the complete audio. `--lang` has no effect.
- **Local files with the same name.** The output of a local file has only its name, without the folder. Two files with
  the same name in different folders write the same output, and the second replaces the first.

### Command

- **Limit of zero.** `--max-videos 0` processes the complete playlist.
- **Repeated run.** The program writes the file again and does not ask.
- **Source in the skill.** If the text comes from the captions, the program does not show it. The agent deduces it
  because there are no messages of Whisper.
- **Verification.** The tests use no network, so they do not detect a change in YouTube. No automatic test runs Whisper.
