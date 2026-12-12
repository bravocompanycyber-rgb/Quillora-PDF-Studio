"""Crash-resistant file output helpers.

All generated files are written beside their destination and atomically moved
into place only after the writer has completed successfully.
"""
from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def validate_input_file(path: str | Path, *, suffixes: tuple[str, ...] = ()) -> Path:
    source = Path(path).expanduser().resolve()
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"Input file does not exist: {source}")
    if suffixes and source.suffix.lower() not in {s.lower() for s in suffixes}:
        raise ValueError(f"Unsupported file type: {source.suffix or '(no extension)'}")
    if source.stat().st_size == 0:
        raise ValueError(f"Input file is empty: {source}")
    return source


def validate_destination(source: str | Path, destination: str | Path) -> Path:
    src = Path(source).expanduser().resolve()
    dst = Path(destination).expanduser().resolve()
    if src == dst:
        raise ValueError("The output file cannot overwrite the source file.")
    if dst.exists() and dst.is_dir():
        raise IsADirectoryError(f"Output path is a directory: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    return dst


@contextmanager
def atomic_output_path(destination: str | Path) -> Iterator[Path]:
    """Yield a temporary path and replace destination only on success."""
    target = Path(destination).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{target.stem}.quillora-",
        suffix=target.suffix or ".tmp",
        dir=str(target.parent),
    )
    os.close(fd)
    temporary = Path(temp_name)
    try:
        yield temporary
        if not temporary.exists() or temporary.stat().st_size == 0:
            raise OSError("The operation did not produce a valid output file.")
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
