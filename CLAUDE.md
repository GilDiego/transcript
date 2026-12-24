# transcript

CLI that writes raw YouTube / local media transcripts as Markdown (captions first; faster-whisper fallback only with `--whisper`, from the optional `[whisper]` extra). See README.md.

## Prove a change works

```powershell
.\.venv\Scripts\python scripts\check.py
```

It runs Ruff (lint and format check) and the tests, lint findings and test warnings fail, and CI runs the same on every PR (no network).
`.\.venv\Scripts\ruff format .` fixes the format.

If you touched the download or caption path, also run `.\.venv\Scripts\transcript jNQXAC9IVRw -t -o $env:TEMP\transcript-check`:
it prints one `.md` path whose front matter says `source: "captions-manual"`.
If you touched `whisper.py` or the no-captions path, also run `.\.venv\Scripts\transcript xzdoe7DRA14 --whisper -o $env:TEMP\transcript-check`
(2-min video without captions; expect `whisper: ... on cuda` on stderr and `source: "whisper"`).

## Rules

- Python follows PEP 8 (https://peps.python.org/pep-0008/); Ruff enforces what it can, with lines up to 120.
- No model calls and no tokens in the core path; later LLM passes go through `postprocess.py` only.
- stdout carries only written file paths (the skill depends on it); everything else goes to stderr.
- Keep `select_tracks` and `to_paragraphs` pure (`parse_target` only reads the filesystem) and all three covered by tests.
