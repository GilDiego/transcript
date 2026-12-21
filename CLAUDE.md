# transcript

CLI that writes raw YouTube / local media transcripts as Markdown (captions first; faster-whisper fallback only with `--whisper`, from the optional `[whisper]` extra). See README.md.

## Prove a change works

```powershell
.\.venv\Scripts\python -m pytest -q; .\.venv\Scripts\transcript jNQXAC9IVRw -t -o $env:TEMP\transcript-check
```

Both must succeed: tests pass, and the run prints one `.md` path whose front matter says `source: "captions-manual"`.
If you touched `whisper.py` or the no-captions path, also run `.\.venv\Scripts\transcript xzdoe7DRA14 --whisper -o $env:TEMP\transcript-check`
(2-min video without captions; expect `whisper: ... on cuda` on stderr and `source: "whisper"`).

## Rules

- No model calls and no tokens in the core path; later LLM passes go through `postprocess.py` only.
- stdout carries only written file paths (the skill depends on it); everything else goes to stderr.
- Keep `select_tracks`, `to_paragraphs` and `parse_target` pure and covered by tests.
