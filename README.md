# transcript

`transcript <YouTube URL>` writes the **full, raw transcript** of a video to a Markdown file.
No summary, no LLM, zero tokens:

1. YouTube captions first (manual preferred over auto-generated, in the video's original language), via
   **yt-dlp**, with **youtube-transcript-api** as fallback ([why](docs/decision.md)).
2. No captions? With `--whisper` it downloads only the audio and transcribes it locally with **faster-whisper**
   (`large-v3-turbo`) on the GPU, or on the CPU if CUDA is not available. Whisper is **off by default**
   (its model is a ~1.6 GB download): without `--whisper`, a video with no captions exits with an error.

It also takes playlist URLs (one file per video) and, with `--whisper`, local audio/video files.

## Quick start: give it to your agent

Point your coding agent (Claude Code, Codex…) at this repo and ask for a transcript. It follows
[`skill/transcript/SKILL.md`](skill/transcript/SKILL.md), which runs the CLI with
[uv](https://docs.astral.sh/uv/) straight from GitHub: no clone, venv or PATH. You only install uv once.
For a permanent `/transcript` command, copy the `skill/transcript` folder into your skills directory
(see [Claude Code skill](#claude-code-skill)).

## Install from source (Windows)

Needs Python 3.10+ and, for the GPU, an NVIDIA driver recent enough for CUDA 12 (≥ 525).

```powershell
git clone https://github.com/GilDiego/transcript
cd transcript
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[cuda,dev]"
```

Extras: none installs **captions only** (light: yt-dlp and youtube-transcript-api). `[whisper]` adds
faster-whisper, the engine that runs the Whisper model, for `--whisper`; `[cuda]` is `[whisper]` plus the GPU
libraries for Windows. Without `[whisper]`, `--whisper` exits with an error that says how to install it.

### CUDA / cuDNN for faster-whisper

faster-whisper runs on CTranslate2, which on Windows needs **cuBLAS for CUDA 12** and **cuDNN 9** DLLs.
You do **not** need to install the CUDA Toolkit or cuDNN system-wide:

- The `[cuda]` extra installs the pip wheels `nvidia-cublas-cu12` and `nvidia-cudnn-cu12`.
- `transcript` adds their `site-packages\nvidia\*\bin` folders to the DLL search path at runtime.
- If the DLLs are missing or the GPU fails, it prints a line and falls back to CPU (`int8`), which is
  about 20x slower.
- Alternative: put `cublas64_12.dll`, `cublasLt64_12.dll` and the `cudnn*64_9.dll` files on your `PATH`
  (CUDA 12 toolkit + cuDNN 9 for CUDA 12).
- CTranslate2 4.5+ needs cuDNN 9; for cuDNN 8 / CUDA 11 you would need `ctranslate2==3.24.0`.

The Whisper model (~1.6 GB) downloads once, the first time you use `--whisper`, to `%USERPROFILE%\.cache\huggingface`.

No ffmpeg needed: the audio is downloaded as a single m4a/webm stream and decoded by PyAV.
yt-dlp uses a JavaScript runtime (deno or node, if installed) for some YouTube requests.

## Usage

```powershell
.\.venv\Scripts\transcript "https://www.youtube.com/watch?v=jNQXAC9IVRw"
```

The examples below write `transcript` for short: put `.venv\Scripts` on your `PATH` or use the full path.
Each written file's path is printed on stdout, one per line; progress goes to stderr.

| Flag | Meaning |
|---|---|
| `-o, --out-dir DIR` | output folder (default `./transcripts`) |
| `-t, --timestamps` | start each paragraph with `[mm:ss](url&t=Ns)`, a link to that second |
| `-l, --lang es` | also write that caption language (repeat or `es,fr`); the original is always written |
| `--captions youtube-transcript-api` | try that library first (default `yt-dlp`) |
| `--whisper` | turn Whisper on: transcribe locally when there are no captions, and for local files (off by default) |
| `--whisper-only` | skip captions and always transcribe locally |
| `--model NAME` | faster-whisper model (default `large-v3-turbo`) |
| `--device auto\|cuda\|cpu` | Whisper device (default `auto`) |
| `--max-videos N` | only the first N videos of a playlist |

### Examples

```powershell
# One video, timestamps as links
transcript https://youtu.be/jNQXAC9IVRw -t

# Original language plus Spanish captions (Spanish file gets a .es.md suffix)
transcript "https://www.youtube.com/watch?v=CKAyfGItpgg" --lang es

# Whole playlist into a folder
transcript "https://www.youtube.com/playlist?list=PL..." -o D:\notes\transcripts

# Local recording
transcript "C:\Users\me\Videos\meeting.mp4" -t
```

### Output

```markdown
---
title: "31 minutos - Entrevista a Bodoque"
channel: "31 minutos"
url: "https://www.youtube.com/watch?v=xzdoe7DRA14"
upload_date: "2015-11-06"
duration: "02:00"
language: "es"
source: "whisper"            # captions-manual | captions-auto | whisper
video_id: "xzdoe7DRA14"
whisper_model: "large-v3-turbo"
whisper_device: "cuda"
---

# 31 minutos - Entrevista a Bodoque

[00:02](https://www.youtube.com/watch?v=xzdoe7DRA14&t=2s) Entrevista a Juan Carlos Bodoque, hecha por Tulio Triviño. ...
```

File name: `<title> [<video id>].md` (`.<lang>.md` for extra `--lang` files).
For YouTube, Whisper writes `<title> [<video id>].whisper.md`, so it never replaces a captions file.
For local media, the name is `<stem> [<path id>].whisper.md`. The identifier comes from the resolved file path,
including the extension. Two files named `talk.mp4` in different folders keep separate transcripts. Repeating a
path updates its transcript. Older transcripts without an identifier stay in place.
Captions are grouped into paragraphs at sentence ends (~500 characters), long pauses, or 900 characters.

## Speed (RTX 3070 8 GB, large-v3-turbo, float16)

| audio | GPU | CPU int8 |
|---|---|---|
| 2 min, Spanish | 7 s (~17x realtime) | 93 s (1.3x) |
| 10 min, English | 19 s (~31x realtime) | — |

GPU memory: about 2.1 GB on top of the desktop. Model load and the first download are extra.

## Claude Code skill

`skill/transcript/SKILL.md` runs the CLI with `uvx` and gives you the file or its path (it never reads the
transcript into context unless asked). Install [uv](https://docs.astral.sh/uv/), then copy the
`skill/transcript` folder into your skills directory (`~/.claude/skills/`).

## Extending

`src/transcript/postprocess.py` is the seam for later passes (punctuation, summary, topics with a model):
a post-processor is a function `TranscriptDoc -> TranscriptDoc`, registered in `POSTPROCESSORS` and selected
with the hidden `--post NAME` flag. None ship today.

## Layout

```
src/transcript/
  cli.py          entry point, per-video pipeline
  urls.py         video / playlist / file detection
  captions.py     both caption providers + track selection
  whisper.py      faster-whisper, CUDA DLL setup, CPU fallback
  markdown.py     paragraphs, front matter, file names
  postprocess.py  seam for future passes
tests/            pytest unit tests (no network)
scripts/check.py  lint, format check and tests; CI runs it on every PR
scripts/compare_providers.py   benchmark behind docs/decision.md
```

## License

[MIT](LICENSE)

## Documentation

- [docs/PRD.md](docs/PRD.md): features, supported platforms and scope.
- [docs/plan.md](docs/plan.md): implemented changes and known limitations.
- [docs/adr/](docs/adr/README.md): architecture decision records.
