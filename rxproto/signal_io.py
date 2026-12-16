"""Signal file loading for the digital receiver prototype.

Supports:
  * .npy / .npz              complex or real IQ arrays
  * .wav                     mono (analytic) or stereo (I/Q)
  * raw IQ files             .iq .bin .dat .cfile .raw .complex .sigmf-data
  * SigMF                    .sigmf-data + .sigmf-meta
  * sidecar metadata         <file>.json or <stem>.json with fs/center_freq/dtype
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal as sps


RAW_EXTENSIONS = {".iq", ".bin", ".dat", ".cfile", ".raw", ".complex", ".sigmf-data"}


@dataclass
class Signal:
    x: np.ndarray                 # complex64 IQ samples
    fs: float                    # sample rate in Hz
    center_freq: float = 0.0      # RF center frequency, if known
    path: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return len(self.x) / self.fs if self.fs else 0.0


def _as_complex_analytic(arr: np.ndarray) -> np.ndarray:
    arr = np.asarray(arr, dtype=np.float64)
    if arr.ndim > 1:
        arr = arr[:, 0]
    return sps.hilbert(arr - arr.mean()).astype(np.complex64)


def _interleaved_to_complex(arr: np.ndarray) -> np.ndarray:
    arr = np.asarray(arr).ravel()
    if arr.size % 2:
        arr = arr[:-1]
    return (arr[0::2] + 1j * arr[1::2]).astype(np.complex64)


def _read_sidecar(path: Path) -> dict[str, Any]:
    candidates = [
        path.with_name(path.name + ".json"),
        path.with_suffix(".json"),
        path.with_suffix(".meta.json"),
    ]
    for cand in candidates:
        if cand.exists():
            try:
                return json.loads(cand.read_text(encoding="utf-8"))
            except Exception:
                continue
    return {}


def _read_sigmf_meta(path: Path) -> dict[str, Any]:
    meta_path = path.with_suffix(".sigmf-meta")
    if not meta_path.exists():
        return {}
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    glob = meta.get("global", {})
    return {
        "fs": glob.get("core:sample_rate"),
        "center_freq": glob.get("core:frequency"),
        "dtype": glob.get("core:datatype"),
    }


def _raw_dtype(name: str | None, default: str = "complex64") -> np.dtype:
    if not name:
        return np.dtype(default)
    key = name.lower().strip()
    # SigMF datatypes
    sigmf = {
        "cf32_le": np.dtype("<c8"), "cf32_be": np.dtype(">c8"),
        "cf64_le": np.dtype("<c16"), "cf64_be": np.dtype(">c16"),
        "ci16_le": np.dtype("<i2"), "ci16_be": np.dtype(">i2"),
        "ci8": np.dtype("i1"), "cu8": np.dtype("u1"),
        "rf32_le": np.dtype("<f4"), "rf64_le": np.dtype("<f8"),
    }
    if key in sigmf:
        return sigmf[key]
    aliases = {
        "complex64": np.dtype("<c8"), "complex128": np.dtype("<c16"),
        "float32": np.dtype("<f4"), "float64": np.dtype("<f8"),
        "int16": np.dtype("<i2"), "int8": np.dtype("i1"), "uint8": np.dtype("u1"),
    }
    return aliases.get(key, np.dtype(default))


def load_signal(
    path: str | Path,
    fs: float | None = None,
    center_freq: float | None = None,
    dtype: str | None = None,
    offset: int = 0,
    count: int | None = None,
) -> Signal:
    """Load an IQ recording and return a complex-baseband Signal."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)

    sidecar = _read_sidecar(path)
    if path.suffix.lower() == ".sigmf-data":
        sidecar.update({k: v for k, v in _read_sigmf_meta(path).items() if v is not None})

    fs = float(fs or sidecar.get("fs") or sidecar.get("sample_rate") or 1.0)
    center_freq = float(center_freq or sidecar.get("center_freq") or 0.0)
    dtype = dtype or sidecar.get("dtype")

    suffix = path.suffix.lower()
    if suffix == ".npy":
        arr = np.load(path, mmap_mode="r")
        x = np.asarray(arr[offset: offset + count] if count else arr[offset:])
        if not np.iscomplexobj(x):
            x = _as_complex_analytic(x)
        else:
            x = x.astype(np.complex64)
    elif suffix == ".npz":
        data = np.load(path)
        key = sidecar.get("key") or next(iter(data.files))
        arr = data[key]
        x = np.asarray(arr[offset: offset + count] if count else arr[offset:])
        x = x.astype(np.complex64) if np.iscomplexobj(x) else _as_complex_analytic(x)
    elif suffix == ".wav":
        from scipy.io import wavfile
        rate, arr = wavfile.read(path)
        fs = float(fs if fs != 1.0 else rate)
        if arr.ndim == 2 and arr.shape[1] >= 2:
            a = arr.astype(np.float64)
            if np.issubdtype(arr.dtype, np.integer):
                a /= np.iinfo(arr.dtype).max
            x = (a[:, 0] + 1j * a[:, 1]).astype(np.complex64)
        else:
            a = arr.astype(np.float64)
            if np.issubdtype(arr.dtype, np.integer):
                a /= np.iinfo(arr.dtype).max
            x = _as_complex_analytic(a)
        x = x[offset: offset + count] if count else x[offset:]
    elif suffix in RAW_EXTENSIONS:
        dt = _raw_dtype(dtype)
        raw = np.fromfile(path, dtype=dt, offset=offset * dt.itemsize,
                         count=count if count else -1)
        if np.iscomplexobj(raw):
            x = raw.astype(np.complex64)
        elif dt.kind == "f":
            x = _as_complex_analytic(raw)
        else:
            x = _interleaved_to_complex(raw)
    else:
        raise ValueError(f"Unsupported signal file type: {path.suffix}")

    x = np.asarray(x, dtype=np.complex64)
    return Signal(x=x, fs=fs, center_freq=center_freq, path=str(path),
                  meta={"sidecar": sidecar, "dtype": str(dtype) if dtype else None})


def save_signal(path: str | Path, x: np.ndarray, fs: float,
                center_freq: float = 0.0, **extra: Any) -> Path:
    """Save complex IQ as .npy plus a small JSON sidecar."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, np.asarray(x, dtype=np.complex64))
    meta = {"fs": fs, "center_freq": center_freq, **extra}
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return path
