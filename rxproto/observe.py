"""Observation, spectrum analysis and burst segmentation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal as sps
from scipy.ndimage import uniform_filter1d

from .signal_io import Signal


def welch_psd(x: np.ndarray, fs: float, nperseg: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Two-sided, fftshifted Welch PSD (f in Hz, pxx in power/Hz)."""
    n = len(x)
    if nperseg is None:
        nperseg = int(min(4096, max(256, 2 ** int(np.floor(np.log2(max(256, n // 8)))))))
    nperseg = min(nperseg, n)
    f, pxx = sps.welch(x, fs=fs, nperseg=nperseg, noverlap=nperseg * 3 // 4,
                       return_onesided=False, detrend=False)
    return np.fft.fftshift(f), np.fft.fftshift(pxx)


def occupied_bandwidth(f: np.ndarray, pxx: np.ndarray, frac: float = 0.99) -> float:
    """Bandwidth containing `frac` of the total measured power."""
    p = np.asarray(pxx, dtype=np.float64)
    total = p.sum()
    if total <= 0:
        return 0.0
    c = np.cumsum(p) / total
    lo = np.searchsorted(c, (1.0 - frac) / 2.0)
    hi = np.searchsorted(c, 1.0 - (1.0 - frac) / 2.0)
    lo, hi = int(np.clip(lo, 0, len(f) - 1)), int(np.clip(hi, 0, len(f) - 1))
    return float(f[hi] - f[lo])


def spectral_peaks(f: np.ndarray, pxx: np.ndarray, max_peaks: int = 8) -> list[dict[str, float]]:
    pdb = 10 * np.log10(np.maximum(pxx, 1e-30))
    prominence = max(3.0, (np.percentile(pdb, 95) - np.median(pdb)) * 0.25)
    idx, props = sps.find_peaks(pdb, prominence=prominence,
                               distance=max(1, len(pdb) // 200))
    order = np.argsort(pdb[idx])[::-1][:max_peaks]
    out = []
    for k in order:
        i = int(idx[k])
        out.append({
            "freq_hz": float(f[i]),
            "power_db": float(pdb[i]),
            "prominence_db": float(props["prominences"][k]),
        })
    return out


def describe(sig: Signal) -> dict[str, Any]:
    x, fs = sig.x, sig.fs
    mag = np.abs(x)
    rms = float(np.sqrt(np.mean(mag ** 2)))
    peak = float(mag.max()) if len(mag) else 0.0
    f, pxx = welch_psd(x, fs)
    bw = occupied_bandwidth(f, pxx)
    noise_db = float(10 * np.log10(np.median(pxx) + 1e-30))
    sig_db = float(10 * np.log10(pxx.sum() * (f[1] - f[0]) + 1e-30))
    peaks = spectral_peaks(f, pxx)
    return {
        "path": sig.path,
        "fs": fs,
        "center_freq": sig.center_freq,
        "n_samples": int(len(x)),
        "duration_s": float(len(x) / fs),
        "rms": rms,
        "peak": peak,
        "crest_factor_db": float(20 * np.log10((peak + 1e-30) / (rms + 1e-30))),
        "dc_offset": float(abs(np.mean(x))),
        "occupied_bw_hz": bw,
        "noise_floor_db": noise_db,
        "total_power_db": sig_db,
        "spectral_peaks": peaks,
        "narrowband_interferers": detect_persistent_interferers(x, fs),
    }


def spectrogram_data(x: np.ndarray, fs: float, nperseg: int = 512):
    nperseg = int(min(nperseg, len(x)))
    f, t, sxx = sps.spectrogram(x, fs=fs, nperseg=nperseg,
                               noverlap=nperseg * 3 // 4, return_onesided=False,
                               detrend=False, mode="psd")
    return np.fft.fftshift(f), t, np.fft.fftshift(sxx, axes=0)


def detect_persistent_interferers(x: np.ndarray, fs: float,
                                  max_peaks: int = 8) -> list[dict[str, float]]:
    """Narrowband tones that persist even in quiet periods (STFT low percentile)."""
    fg, tg, sxx = spectrogram_data(x, fs, nperseg=min(1024, max(64, len(x) // 16)))
    p = np.abs(sxx) ** 2
    p_low = np.percentile(p, 5, axis=1)
    p_low = uniform_filter1d(p_low, 3)
    db = 10 * np.log10(p_low + 1e-30)
    floor = float(np.median(db))
    idx, props = sps.find_peaks(db, prominence=12.0,
                               distance=max(1, len(db) // 200))
    if len(idx) == 0:
        return []
    order = np.argsort(db[idx])[::-1][:max_peaks]
    df = fg[1] - fg[0]
    strongest = float(db[idx[order[0]]])
    out = []
    for k in order:
        i = int(idx[k])
        if db[i] < strongest - 40:  # numerical leakage, not a real interferer
            continue
        # -6 dB width around the peak
        lo = hi = i
        while lo > 0 and db[lo] > db[i] - 6:
            lo -= 1
        while hi < len(db) - 1 and db[hi] > db[i] - 6:
            hi += 1
        out.append({
            "freq_hz": float(fg[i]),
            "power_db": float(db[i]),
            "prominence_db": float(props["prominences"][k]),
            "width_hz": float(max(1, hi - lo) * df),
        })
    return out


def detect_interferers_from_silence(x: np.ndarray, fs: float,
                                    bursts: list[dict[str, float]],
                                    max_peaks: int = 8) -> list[dict[str, float]]:
    """Find persistent tones using only samples outside detected bursts."""
    mask = np.ones(len(x), dtype=bool)
    for b in bursts:
        mask[int(b["start"]):int(b["end"])] = False
    if mask.sum() < 4096:
        return detect_persistent_interferers(x, fs)
    xs = x[mask]
    f, pxx = welch_psd(xs, fs, nperseg=min(1024, len(xs)))
    db = 10 * np.log10(pxx + 1e-30)
    idx, props = sps.find_peaks(db, prominence=12.0,
                               distance=max(1, len(db) // 200))
    if len(idx) == 0:
        return []
    order = np.argsort(db[idx])[::-1][:max_peaks]
    df = f[1] - f[0]
    strongest = float(db[idx[order[0]]])
    out = []
    for k in order:
        i = int(idx[k])
        if db[i] < strongest - 40:  # ignore numerical leakage / noise peaks
            continue
        lo = hi = i
        while lo > 0 and db[lo] > db[i] - 6:
            lo -= 1
        while hi < len(db) - 1 and db[hi] > db[i] - 6:
            hi += 1
        out.append({
            "freq_hz": float(f[i]), "power_db": float(db[i]),
            "prominence_db": float(props["prominences"][k]),
            "width_hz": float(max(1, hi - lo) * df),
        })
    return out


def detect_bursts(x: np.ndarray, fs: float, min_duration: float = 0.5e-3,
                  merge_gap: float = 0.25e-3) -> list[dict[str, float]]:
    """Energy-envelope burst detection with hysteresis.

    Returns segments as dicts with start/end sample indices and times.
    """
    env = np.abs(x)
    win = max(1, int(fs * 1e-4))
    env = uniform_filter1d(env.astype(np.float64), size=win)
    if env.size == 0:
        return []
    noise = float(np.percentile(env, 20))
    high_level = float(np.percentile(env, 99))
    if high_level <= noise * 1.05:
        return [{"start": 0, "end": len(x), "duration_s": len(x) / fs}]

    hi = noise + 0.10 * (high_level - noise)
    lo = noise + 0.03 * (high_level - noise)

    segments: list[list[int]] = []
    state = False
    start = 0
    for i, v in enumerate(env):
        if not state and v >= hi:
            state, start = True, i
        elif state and v <= lo:
            state = False
            segments.append([start, i])
    if state:
        segments.append([start, len(env)])

    pad = int(fs * 0.25e-3)
    merged: list[list[int]] = []
    gap = int(fs * merge_gap)
    for s, e in segments:
        s, e = max(0, s - pad), min(len(x), e + pad)
        if merged and s - merged[-1][1] <= gap:
            merged[-1][1] = e
        else:
            merged.append([s, e])

    min_len = int(fs * min_duration)
    out = []
    for s, e in merged:
        if e - s >= min_len:
            out.append({"start": int(s), "end": int(e),
                        "duration_s": float((e - s) / fs)})
    return out or [{"start": 0, "end": len(x), "duration_s": len(x) / fs}]


def plot_observation(sig: Signal, out_png: str | Path,
                     segments: list[dict[str, float]] | None = None) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    x, fs = sig.x, sig.fs
    t = np.arange(len(x)) / fs

    f, pxx = welch_psd(x, fs)
    fg, tg, sxx = spectrogram_data(x, fs, nperseg=min(512, max(64, len(x) // 32)))

    fig, axes = plt.subplots(3, 1, figsize=(12, 9), constrained_layout=True)
    step = max(1, len(x) // 4000)
    axes[0].plot(t[::step], np.abs(x[::step]), lw=0.6)
    axes[0].set_title("Magnitude / envelope")
    axes[0].set_xlabel("time (s)")
    axes[0].set_ylabel("|x|")
    if segments:
        for s in segments:
            axes[0].axvspan(s["start"] / fs, s["end"] / fs, color="tab:orange", alpha=0.15)

    axes[1].plot(f, 10 * np.log10(np.maximum(pxx, 1e-30)), lw=0.7)
    axes[1].set_title("Welch PSD")
    axes[1].set_xlabel("baseband frequency (Hz)")
    axes[1].set_ylabel("dB/Hz")
    axes[1].grid(alpha=0.3)

    db = 10 * np.log10(np.maximum(sxx, 1e-30))
    im = axes[2].imshow(db, aspect="auto", origin="lower",
                       extent=[tg[0], tg[-1], fg[0], fg[-1]], cmap="viridis")
    axes[2].set_title("Spectrogram")
    axes[2].set_xlabel("time (s)")
    axes[2].set_ylabel("frequency (Hz)")
    fig.colorbar(im, ax=axes[2], label="dB")

    fig.savefig(out_png, dpi=120)
    plt.close(fig)
    return out_png
