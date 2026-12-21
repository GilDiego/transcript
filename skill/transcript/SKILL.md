---
name: transcript
description: Save the full raw transcript of a YouTube video, playlist or local audio/video file as a Markdown file, with no model and zero tokens. Use when the user runs /transcript or asks to transcribe or get the transcript of a YouTube URL or media file.
---

# /transcript

Run the `transcript` CLI on what the user passed and report the file path. Do not read the transcript.

1. Run, with the user's URL or path and any flags they gave (needs [uv](https://docs.astral.sh/uv/)):

   ```
   uvx --from git+https://github.com/GilDiego/transcript transcript "<URL or file>"
   ```

   For `--whisper` or `--whisper-only`, use the extra instead:
   `uvx --from "transcript[whisper] @ git+https://github.com/GilDiego/transcript" transcript "<URL or file>" --whisper`.

   Useful flags: `-t` timestamps as links, `--lang es` also write that caption language,
   `-o <folder>` output folder (default `.\transcripts`), `--whisper` transcribe locally when there are no captions (off by default), `--whisper-only` skip captions,
   `--max-videos N` for playlists. Whisper on a long video can take minutes: give the command a long timeout.
2. stdout holds one absolute `.md` path per line; stderr holds progress and errors.
3. Reply with the path(s) and, from stderr, the source (captions or Whisper). On a non-zero exit, quote the error line.
4. Do not open, read, summarize or quote the transcript file unless the user asks for it in this conversation.
