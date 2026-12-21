"""Local transcription with faster-whisper: CUDA float16 if available, else CPU int8.

On Windows, CTranslate2 needs cuBLAS 12 and cuDNN 9 DLLs. If the pip wheels
nvidia-cublas-cu12 / nvidia-cudnn-cu12 are installed (`pip install .[cuda]`), their
bin folders are put on the DLL search path here, so no system CUDA install is needed.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from .models import Segment

DEFAULT_MODEL = "large-v3-turbo"

INSTALL_HINT = (
    "Whisper is not installed: install transcript with the [whisper] extra, e.g. "
    "pip install -e \".[whisper]\" (\".[cuda]\" for the GPU on Windows) or "
    "uvx --from \"transcript[whisper] @ git+https://github.com/GilDiego/transcript\" transcript ..."
)


def require_installed() -> None:
    """Fail before any download when --whisper is asked for but faster-whisper is missing."""
    if importlib.util.find_spec("faster_whisper") is None:
        raise RuntimeError(INSTALL_HINT)


os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


def _add_nvidia_dll_dirs() -> None:
    if sys.platform != "win32":
        return
    for base in map(Path, sys.path):
        nvidia = base / "nvidia"
        if not nvidia.is_dir():
            continue
        for bin_dir in nvidia.glob("*/bin"):
            os.add_dll_directory(str(bin_dir))
            # CTranslate2 loads cuDNN lazily via LoadLibrary, which also reads PATH.
            os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"


@dataclass
class WhisperResult:
    segments: list[Segment]
    language: str
    language_probability: float
    duration: float  # audio seconds
    elapsed: float  # wall seconds for transcription (model load excluded)
    device: str
    compute_type: str
    model: str


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def load_model(model: str = DEFAULT_MODEL, device: str = "auto"):
    """Return (WhisperModel, device, compute_type); falls back to CPU if CUDA fails."""
    _add_nvidia_dll_dirs()
    import ctranslate2
    from faster_whisper import WhisperModel

    attempts = []
    if device in ("auto", "cuda") and ctranslate2.get_cuda_device_count() > 0:
        attempts.append(("cuda", "float16"))
    if device in ("auto", "cpu") or not attempts:
        attempts.append(("cpu", "int8"))
    last_err = None
    for dev, ctype in attempts:
        try:
            return WhisperModel(model, device=dev, compute_type=ctype), dev, ctype
        except Exception as e:  # missing DLLs, out of memory...
            last_err = e
            _log(f"[transcript] could not load {model} on {dev}: {e}; trying next option")
    raise RuntimeError(f"could not load Whisper model {model}: {last_err}")


def transcribe(path: str, model: str = DEFAULT_MODEL, device: str = "auto", language: str | None = None) -> WhisperResult:
    wm, dev, ctype = load_model(model, device)
    _log(f"[transcript] whisper {model} on {dev} ({ctype})")
    t0 = time.perf_counter()
    try:
        segs, info = wm.transcribe(path, language=language, vad_filter=True, beam_size=5)
        segments = [Segment(s.start, s.end - s.start, s.text.strip()) for s in segs]
    except RuntimeError as e:
        if dev != "cuda" or device == "cuda":
            raise
        # cuBLAS/cuDNN problems often only show up at the first inference.
        _log(f"[transcript] CUDA failed during transcription ({e}); retrying on CPU")
        return transcribe(path, model, "cpu", language)
    elapsed = time.perf_counter() - t0
    return WhisperResult(segments, info.language, info.language_probability, info.duration, elapsed, dev, ctype, model)
