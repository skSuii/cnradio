"""Presentation figures for the synthetic signal file.

Two figures are produced:

* ``overview.png``      - envelope with burst annotations, PSD with the
  narrowband interferers marked, and a spectrogram of the whole recording.
* ``constellations.png``- one row per burst: time view, zoomed spectrum and a
  demodulation view (amplitude histogram for ASK, frequency histogram for
  FSK, I/Q constellation for BPSK/QPSK).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy import signal as sps

from .observe import spectrogram_data, welch_psd
from .signal_io import Signal


def _fig():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for name in ("Microsoft YaHei", "SimHei"):
        try:
            font_manager.findfont(name, fallback_to_default=False)
        except Exception:
            continue
        plt.rcParams["font.sans-serif"] = [name] + list(plt.rcParams["font.sans-serif"])
        plt.rcParams["axes.unicode_minus"] = False
        break
    return plt


def plot_overview(sig: Signal, truth: dict, out_png: str | Path) -> Path:
    plt = _fig()
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    x, fs = sig.x, sig.fs
    t = np.arange(len(x)) / fs
    f, pxx = welch_psd(x, fs)
    fg, tg, sxx = spectrogram_data(x, fs, nperseg=min(512, max(64, len(x) // 32)))

    fig, axes = plt.subplots(3, 1, figsize=(13, 10), constrained_layout=True)
    step = max(1, len(x) // 6000)
    axes[0].plot(t[::step] * 1e3, np.abs(x[::step]), lw=0.6, color="tab:blue")
    for s in truth.get("segments", []):
        t0, t1 = s["start"] / fs * 1e3, s["end"] / fs * 1e3
        axes[0].axvspan(t0, t1, color="tab:orange", alpha=0.15)
        axes[0].text((t0 + t1) / 2, axes[0].get_ylim()[1] * 0.8, s["modulation"],
                     ha="center", va="top", fontsize=9, fontweight="bold")
    axes[0].set_title("(a) 时域包络 |x(t)| 与时隙标注")
    axes[0].set_xlabel("time (ms)")
    axes[0].set_ylabel("|x|")
    axes[0].grid(alpha=0.3)

    db = 10 * np.log10(np.maximum(pxx, 1e-30))
    axes[1].plot(f / 1e3, db, lw=0.7, color="tab:green")
    for fi in truth.get("interferers_hz", []):
        axes[1].axvline(fi / 1e3, color="tab:red", ls="--", lw=0.9)
        axes[1].text(fi / 1e3, axes[1].get_ylim()[1], " 干扰", color="tab:red",
                     fontsize=8, va="top")
    axes[1].set_title("(b) Welch 功率谱密度（红色虚线 = 窄带干扰）")
    axes[1].set_xlabel("baseband frequency (kHz)")
    axes[1].set_ylabel("dB/Hz")
    axes[1].grid(alpha=0.3)

    sdb = 10 * np.log10(np.maximum(sxx, 1e-30))
    im = axes[2].imshow(sdb, aspect="auto", origin="lower",
                       extent=[tg[0] * 1e3, tg[-1] * 1e3, fg[0] / 1e3, fg[1] / 1e3],
                       cmap="viridis")
    axes[2].set_title("(c) 频谱瀑布图（时频分布）")
    axes[2].set_xlabel("time (ms)")
    axes[2].set_ylabel("frequency (kHz)")
    fig.colorbar(im, ax=axes[2], label="dB")

    fig.savefig(out_png, dpi=130)
    plt.close(fig)
    return out_png


def _segment_slice(sig: Signal, s: dict) -> np.ndarray:
    return sig.x[s["start"]:s["end"]].astype(np.complex128)


def _derotate(x: np.ndarray, fs: float, fc: float) -> np.ndarray:
    t = np.arange(len(x)) / fs
    return x * np.exp(-2j * np.pi * fc * t)


def plot_segments(sig: Signal, truth: dict, out_png: str | Path) -> Path:
    plt = _fig()
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fs = sig.fs
    segs = truth.get("segments", [])
    fig, axes = plt.subplots(len(segs), 3, figsize=(13, 3.1 * len(segs)),
                             constrained_layout=True)
    if len(segs) == 1:
        axes = axes[None, :]

    for row, s in zip(axes, segs):
        x = _segment_slice(sig, s)
        t = np.arange(len(x)) / fs * 1e3
        mod = s["modulation"]
        fc = float(s.get("carrier_hz", 0.0))
        z = _derotate(x, fs, fc)
        sr = float(s["symbol_rate"])
        bb = sps.filtfilt(*sps.butter(4, min(0.45 * sr / (fs / 2), 0.9)), z)

        # column 1: modulation-specific time view
        if mod == "ASK":
            row[0].plot(t, np.abs(x), lw=0.7)
            row[0].set_ylabel("|x|")
        elif mod == "FSK":
            fi = np.diff(np.unwrap(np.angle(x))) / (2 * np.pi) * fs
            row[0].plot(t[1:], fi / 1e3, lw=0.7)
            row[0].set_ylabel("inst. freq (kHz)")
        else:
            row[0].plot(t, x.real, lw=0.6, label="I")
            row[0].plot(t, x.imag, lw=0.6, label="Q", alpha=0.8)
            row[0].legend(loc="upper right", fontsize=7)
            row[0].set_ylabel("I/Q")
        row[0].set_title(f"{mod} · {sr/1e3:.1f} kBd · 时域")
        row[0].set_xlabel("time (ms)")
        row[0].grid(alpha=0.3)

        # column 2: spectrum of the detected burst
        f, pxx = welch_psd(z, fs, nperseg=min(512, len(z)))
        row[1].plot(f / 1e3, 10 * np.log10(np.maximum(pxx, 1e-30)), lw=0.7)
        row[1].set_title(f"{mod} · 频谱（载波已去除）")
        row[1].set_xlabel("frequency (kHz)")
        row[1].set_ylabel("dB/Hz")
        row[1].grid(alpha=0.3)

        # column 3: demodulation view
        if mod == "ASK":
            row[2].hist(np.abs(bb), bins=40, color="tab:blue", alpha=0.85)
            row[2].set_title(f"{mod} · 幅度直方图（OOK）")
            row[2].set_xlabel("|x| after LPF")
        elif mod == "FSK":
            fi = np.diff(np.unwrap(np.angle(z))) / (2 * np.pi) * fs
            row[2].hist(fi / 1e3, bins=48, color="tab:orange", alpha=0.85)
            row[2].set_title(f"{mod} · 瞬时频率直方图（2-FSK）")
            row[2].set_xlabel("frequency (kHz)")
        else:
            n = int(fs / sr)
            y = bb[n // 2::n][:800]
            y = y / (np.mean(np.abs(y)) + 1e-12)
            row[2].scatter(y.real, y.imag, s=6, alpha=0.5)
            row[2].set_title(f"{mod} · 星座图（{n} sps 抽取）")
            row[2].set_xlabel("I")
            row[2].set_ylabel("Q")
            row[2].set_aspect("equal", adjustable="datalim")
        row[2].grid(alpha=0.3)

    fig.savefig(out_png, dpi=130)
    plt.close(fig)
    return out_png
