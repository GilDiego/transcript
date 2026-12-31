# 8. yt-dlp for the captions, with youtube-transcript-api as the second option

Date: 2026-12-12

## Status

Accepted

## Context

Two Python libraries read the captions of YouTube. yt-dlp also reads the metadata and the playlists, and downloads the
audio. youtube-transcript-api reads only the captions.

Both were measured on 2026-12-12 with `scripts/compare_providers.py`, on Windows 11 with a home connection. The versions
were yt-dlp 2026.12.6 and youtube-transcript-api 1.2.6. The time of yt-dlp does not include the request for the
metadata, which the program always makes. That time is in parentheses.

| Video | Type | yt-dlp (s) | youtube-transcript-api (s) | Same text |
|---|---|---|---|---|
| jNQXAC9IVRw | 19 s, manual en | 0.08 (+2.63) | 0.96 | yes (1.000) |
| Ge7c7otG2mk | 15 min, manual en | 0.10 (+2.31) | 0.98 | yes (1.000) |
| CKAyfGItpgg | 11 min, 6 manual, none generated | 0.10 (+2.86) | 0.94 | yes (1.000) |
| 9xGz4Q_AFVk | 10 min, generated en | 0.11 (+2.50) | 1.19 | yes (1.000) |
| _3kAlDCMSng | 4 min, generated es, metadata says en-US | 0.14 (+2.24) | 0.83 | yes (1.000) |
| WpjgfVMaUOE | 2 min, generated es | 0.09 (+2.11) | 0.84 | yes (1.000) |
| 434vp_yfN94 | 4 min, generated es | 0.09 (+2.23) | 0.91 | yes (1.000) |

| Aspect | yt-dlp | youtube-transcript-api |
|---|---|---|
| Quality of the text | Identical | Identical |
| Extra time for each video | About 0.1 s | About 0.9 s |
| Metadata, playlists and audio | Yes | No |
| Original language | `-orig` track and `language` field | `is_generated` track |
| Translations of YouTube | Listed as generated captions | `translate()` |
| Changes in YouTube | It fails often and has a correction within days. Some requests need a JavaScript runtime | It also fails. YouTube blocks the addresses of cloud servers |
| Dependency | Already necessary | One more small package |

## Decision

yt-dlp is the default provider. The program needs it in every case for the metadata, the playlists and the audio. The
captions then cost only one more request.

youtube-transcript-api is the second option. It uses a different path to YouTube, so it can work when a version of
yt-dlp fails with the captions. The program uses it when yt-dlp fails or has no captions.
`--captions youtube-transcript-api` makes it the first option.

## Consequences

- The text of both providers was identical in the measured videos.
- A failure of one library in the captions does not stop the program.
- The program depends on two libraries that need frequent updates.
- The selection of the language is a function that receives the list of either provider, with its own tests.
