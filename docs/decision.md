# Caption library: yt-dlp (default) vs youtube-transcript-api (fallback)

Date: 2026-12-12. Versions: yt-dlp 2026.12.6, youtube-transcript-api 1.2.6, Windows 11, home connection.

## Measured

`python scripts/compare_providers.py <ids>`: for each video, list the tracks, pick one with
`select_tracks`, fetch it. yt-dlp's time excludes the video-info request, which the CLI makes
anyway for the front matter (title, channel, upload date, duration); that request is shown as
"+ metadata".

| video | kind | yt-dlp (s) | youtube-transcript-api (s) | same text |
|---|---|---|---|---|
| jNQXAC9IVRw | 19 s, manual en | 0.08 (+2.63 metadata) | 0.96 | yes (1.000) |
| Ge7c7otG2mk | 15 min TED, manual en | 0.10 (+2.31) | 0.98 | yes (1.000) |
| CKAyfGItpgg | 11 min TED, 6 manual, no ASR | 0.10 (+2.86) | 0.94 | yes (1.000) |
| 9xGz4Q_AFVk | 10 min TEDx, auto en | 0.11 (+2.50) | 1.19 | yes (1.000) |
| _3kAlDCMSng | 4 min, auto es, metadata says en-US | 0.14 (+2.24) | 0.83 | yes (1.000) |
| WpjgfVMaUOE | 2 min, auto es | 0.09 (+2.11) | 0.84 | yes (1.000) |
| 434vp_yfN94 | 4 min, auto es | 0.09 (+2.23) | 0.91 | yes (1.000) |

Both return the same cues and the same text, word for word (yt-dlp read as json3).

## Comparison

| | yt-dlp | youtube-transcript-api |
|---|---|---|
| Text quality | identical | identical |
| Extra cost per video | ~0.1 s (info already fetched) | ~0.9 s (its own page + caption requests) |
| Metadata (title, channel, date, duration) | yes | no, needs yt-dlp anyway |
| Playlists, audio download for Whisper | yes | no |
| Original-language hint | `-orig` ASR track, `language` field | `is_generated` track |
| Machine translations (`--lang`) | listed as auto captions | `translate()` |
| Breaks when YouTube changes | often, but fixed within days; needs a JS runtime (deno/node) for some requests | also breaks; IP blocks on cloud IPs are a known issue |
| Dependencies | already required | one more small package |

## Decision

**Default: yt-dlp.** The CLI needs yt-dlp for metadata, playlists and Whisper audio in every case,
so reading captions from the same info dict costs one extra request (~0.1 s) and no second
library on the hot path. Text is identical.

**Fallback: youtube-transcript-api.** It uses a different code path to YouTube, so it can still
work when a yt-dlp release is broken for captions (or vice versa). The CLI tries it automatically
when yt-dlp fails or finds no captions; `--captions youtube-transcript-api` makes it the first try.
