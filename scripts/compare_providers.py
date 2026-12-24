"""Compare yt-dlp and youtube-transcript-api on the same videos.

    python scripts/compare_providers.py VIDEO_ID [VIDEO_ID ...]

For each video and library: time to list + fetch the selected track, track chosen,
cue count, characters, and word-level similarity of the two texts. Used for docs/decision.md.
"""

from __future__ import annotations

import difflib
import sys
import time

from transcript.captions import TranscriptApiCaptions, YtDlpCaptions, original_language, select_tracks
from transcript.cli import _ydl
from transcript.urls import watch_url


def run(provider, vid, info):
    t0 = time.perf_counter()
    tracks, asr = provider.list_tracks(vid, info)
    sel = select_tracks(tracks, original_language(tracks, info.get("language"), asr))
    segs = provider.fetch(sel[0]) if sel else []
    dt = time.perf_counter() - t0
    track = f"{sel[0].lang}/{'auto' if sel[0].generated else 'manual'}" if sel else "-"
    return dt, track, len(tracks), segs


def main(ids):
    sys.stdout.reconfigure(encoding="utf-8")
    print("| video | library | time (s) | tracks | chosen | cues | chars |")
    print("|---|---|---|---|---|---|---|")
    with _ydl() as ydl:
        for vid in ids:
            t0 = time.perf_counter()
            info = ydl.extract_info(watch_url(vid), download=False)
            meta_dt = time.perf_counter() - t0
            texts = {}
            for p in (YtDlpCaptions(ydl), TranscriptApiCaptions()):
                try:
                    dt, track, n, segs = run(p, vid, info)
                    texts[p.name] = " ".join(s.text for s in segs).split()
                    extra = f" (+{meta_dt:.2f} metadata)" if p.name == "yt-dlp" else ""
                    print(
                        f"| {vid} | {p.name} | {dt:.2f}{extra} | {n} | {track} | {len(segs)} | {sum(len(s.text) for s in segs)} |"
                    )
                except Exception as e:
                    print(f"| {vid} | {p.name} | ERROR {type(e).__name__}: {e} | | | | |")
            if len(texts) == 2:
                a, b = texts.values()
                r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
                print(f"| {vid} | similarity | {r:.3f} | | | | |")


if __name__ == "__main__":
    main(sys.argv[1:])
