"""`transcript <YouTube URL | playlist URL | video id | local file> ...`

Writes one Markdown file per video and prints each file path on stdout
(progress goes to stderr), so callers can capture just the paths.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import postprocess
from .captions import (
    TranscriptApiCaptions,
    YtDlpCaptions,
    has_original,
    original_audio_language,
    original_language,
    select_tracks,
    source_label,
)
from .markdown import render, safe_filename
from .models import TranscriptDoc, VideoMeta
from .urls import parse_target, playlist_url, watch_url
from .whisper import DEFAULT_MODEL, require_installed, transcribe

PROVIDERS = ("yt-dlp", "youtube-transcript-api")


def log(msg: str) -> None:
    print(f"[transcript] {msg}", file=sys.stderr, flush=True)


@dataclass
class Options:
    out_dir: Path
    timestamps: bool = False
    langs: list[str] = field(default_factory=list)
    captions: str = "yt-dlp"
    whisper: str = "never"  # never (default) | auto (--whisper) | force (--whisper-only)
    model: str = DEFAULT_MODEL
    device: str = "auto"
    post: list[str] = field(default_factory=list)


def _ydl(**extra):
    import yt_dlp

    params = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        # YouTube now needs a JS runtime for some requests; use whichever is installed.
        "js_runtimes": {"deno": {}, "node": {}, "bun": {}},
    }
    params.update(extra)
    return yt_dlp.YoutubeDL(params)


def meta_from_info(info: dict) -> VideoMeta:
    d = info.get("upload_date")
    return VideoMeta(
        title=info.get("title") or info.get("id") or "untitled",
        channel=info.get("channel") or info.get("uploader"),
        url=watch_url(info["id"]),
        video_id=info["id"],
        upload_date=f"{d[:4]}-{d[4:6]}-{d[6:]}" if d and len(d) == 8 else d,
        duration=info.get("duration"),
        language=original_audio_language(info) or info.get("language"),
    )


def _provider(name: str, ydl):
    return YtDlpCaptions(ydl) if name == "yt-dlp" else TranscriptApiCaptions()


def caption_docs(info: dict, meta: VideoMeta, opts: Options, ydl) -> list[TranscriptDoc]:
    """Try the chosen provider, then the other one. [] if neither has captions."""
    order = [opts.captions] + [p for p in PROVIDERS if p != opts.captions]
    for name in order:
        try:
            provider = _provider(name, ydl)
            tracks, asr_lang = provider.list_tracks(meta.video_id, info)
            if not tracks:
                log(f"{name}: no captions")
                continue
            # On auto-dubbed videos YouTube marks the original audio: that wins, and
            # captions of a dub are never an acceptable substitute.
            marked = original_audio_language(info)
            if marked and not has_original(tracks, marked):
                log(f"{name}: no captions in the original language ({marked})")
                continue
            lang0 = marked or original_language(tracks, meta.language, asr_lang)
            docs = []
            for track in select_tracks(tracks, lang0, opts.langs):
                extra = {"video_id": meta.video_id, "captions_provider": name}
                if track.translated:
                    extra["translated_from"] = track.translated_from
                docs.append(TranscriptDoc(meta, provider.fetch(track), track.lang, source_label(track), extra))
            if docs and any(d.segments for d in docs):
                return docs
            log(f"{name}: captions listed but empty")
        except Exception as e:  # network, IP block, format change: try the fallback
            log(f"{name} failed: {type(e).__name__}: {e}")
    return []


def _download_audio(video_id: str, tmp: str) -> str:
    # bestaudio is a single m4a/webm file: no ffmpeg needed, PyAV decodes it.
    with _ydl(format="bestaudio/best", outtmpl=f"{tmp}/%(id)s.%(ext)s") as ydl:
        info = ydl.extract_info(watch_url(video_id), download=True)
        return ydl.prepare_filename(info)


def _whisper_doc(path: str, meta: VideoMeta, opts: Options) -> TranscriptDoc:
    r = transcribe(path, model=opts.model, device=opts.device)
    speed = r.duration / r.elapsed if r.elapsed else 0
    log(f"whisper: {r.duration:.0f}s of audio in {r.elapsed:.1f}s ({speed:.1f}x realtime), language {r.language}")
    if meta.duration is None:
        meta.duration = r.duration
    extra = {"whisper_model": r.model, "whisper_device": r.device}
    if meta.video_id:
        extra = {"video_id": meta.video_id, **extra}
    return TranscriptDoc(meta, r.segments, r.language, "whisper", extra)


def write_docs(docs: list[TranscriptDoc], opts: Options, *, local_id: str | None = None) -> list[Path]:
    opts.out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, doc in enumerate(docs):
        doc = postprocess.apply(doc, opts.post)
        suffix = "" if i == 0 else f".{doc.language}"
        if doc.source == "whisper":  # never replace the captions file of the same video
            suffix = ".whisper"
        if local_id:
            ending = f" [{local_id}]{suffix}.md"
            # Leave space for the ASCII ending on filesystems with a 255-byte component limit.
            stem = safe_filename(doc.meta.title).removesuffix(".md")
            stem = stem.encode("utf-8")[: 255 - len(ending)].decode("utf-8", errors="ignore").rstrip(" .")
            path = opts.out_dir / (stem + ending)
        else:
            path = opts.out_dir / safe_filename(doc.meta.title, doc.meta.video_id, suffix)
        path.write_text(render(doc, opts.timestamps), encoding="utf-8", newline="\n")
        print(path.resolve(), flush=True)
        paths.append(path)
    return paths


def process_video(video_id: str, opts: Options) -> list[Path]:
    with _ydl() as ydl:
        info = ydl.extract_info(watch_url(video_id), download=False)
        meta = meta_from_info(info)
        log(f"{meta.title} ({video_id})")
        docs = [] if opts.whisper == "force" else caption_docs(info, meta, opts, ydl)
    if not docs:
        if opts.whisper == "never":
            raise RuntimeError(
                "no captions; Whisper is off by default: run again with --whisper to transcribe the audio locally"
            )
        if opts.langs:
            log("whisper writes the spoken language only; --lang ignored")
        log("transcribing audio locally with Whisper")
        with tempfile.TemporaryDirectory(prefix="transcript-") as tmp:
            docs = [_whisper_doc(_download_audio(video_id, tmp), meta, opts)]
    return write_docs(docs, opts)


def process_file(path: str, opts: Options) -> list[Path]:
    meta = VideoMeta(title=Path(path).stem)
    log(f"{path} (local file)")
    if opts.whisper == "never":
        raise RuntimeError("local files need Whisper, which is off by default: run again with --whisper")
    # Include the directory and extension in the identity without exposing the path in the output.
    identity = os.fsencode(Path(path).resolve())
    local_id = hashlib.blake2b(identity, digest_size=10).hexdigest()
    return write_docs([_whisper_doc(path, meta, opts)], opts, local_id=local_id)


def playlist_video_ids(playlist_id: str, limit: int | None = None) -> list[str]:
    extra = {"playlistend": limit} if limit else {}
    with _ydl(extract_flat="in_playlist", noplaylist=False, **extra) as ydl:
        info = ydl.extract_info(playlist_url(playlist_id), download=False)
    return [e["id"] for e in info.get("entries") or [] if e and e.get("id")]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="transcript",
        description="Write the full raw transcript of a YouTube video, playlist or local media file as Markdown.",
    )
    p.add_argument(
        "inputs", nargs="+", metavar="INPUT", help="YouTube video/playlist URL, video id, or audio/video file"
    )
    p.add_argument("-o", "--out-dir", default="transcripts", help="output folder (default: ./transcripts)")
    p.add_argument(
        "-t", "--timestamps", action="store_true", help="prefix paragraphs with [mm:ss] links to that second"
    )
    p.add_argument(
        "-l",
        "--lang",
        action="append",
        default=[],
        help="also write this caption language (repeat or comma-separate), e.g. --lang es",
    )
    p.add_argument(
        "--captions", choices=PROVIDERS, default="yt-dlp", help="caption library to try first (default: yt-dlp)"
    )
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--whisper",
        action="store_const",
        const="auto",
        dest="whisper_mode",
        help="when there are no captions (or for local files), transcribe locally with Whisper; "
        "off by default because the model is a ~1.6 GB download",
    )
    g.add_argument(
        "--whisper-only",
        action="store_const",
        const="force",
        dest="whisper_mode",
        help="skip captions and always transcribe with Whisper",
    )
    p.add_argument("--max-videos", type=int, metavar="N", help="only the first N videos of a playlist")
    p.add_argument("--model", default=DEFAULT_MODEL, help=f"faster-whisper model (default: {DEFAULT_MODEL})")
    p.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto", help="Whisper device (default: auto)")
    p.add_argument("--post", action="append", default=[], help=argparse.SUPPRESS)  # seam: see postprocess.py
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    opts = Options(
        out_dir=Path(args.out_dir),
        timestamps=args.timestamps,
        langs=[code.strip() for item in args.lang for code in item.split(",") if code.strip()],
        captions=args.captions,
        whisper=args.whisper_mode or "never",
        model=args.model,
        device=args.device,
        post=args.post,
    )
    if opts.whisper != "never":
        try:
            require_installed()
        except RuntimeError as e:
            log(f"error: {e}")
            return 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    failures = 0
    for raw in args.inputs:
        try:
            target = parse_target(raw)
        except ValueError as e:
            log(f"error: {e}")
            failures += 1
            continue
        if target.kind == "playlist":
            try:
                ids = playlist_video_ids(target.value, args.max_videos)
            except Exception as e:  # private, deleted or offline: go on with the other inputs
                log(f"error on {target.value}: {type(e).__name__}: {e}")
                failures += 1
                continue
            log(f"playlist {target.value}: {len(ids)} videos")
            jobs = [("video", i) for i in ids]
        else:
            jobs = [(target.kind, target.value)]
        for kind, value in jobs:
            try:
                (process_file if kind == "file" else process_video)(value, opts)
            except Exception as e:
                log(f"error on {value}: {type(e).__name__}: {e}")
                failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
