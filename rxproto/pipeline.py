"""End-to-end receive pipeline: observe -> segment -> classify -> demodulate -> decode."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from .classify import classify, estimate_symbol_rate, extract_features, trim_active
from .demod import DemodResult, demodulate, refine_symbol_rate
from .observe import (describe, detect_bursts, detect_interferers_from_silence,
                      plot_observation)
from .signal_io import Signal, load_signal


def notch_interferers(x: np.ndarray, fs: float, freqs: list[float],
                      width_hz: float | list[float] | None = None) -> np.ndarray:
    """Frequency-domain excision of narrowband interferers with a cosine taper."""
    if not freqs:
        return x
    n = len(x)
    X = np.fft.fft(x.astype(np.complex128))
    f = np.fft.fftfreq(n, 1.0 / fs)
    if isinstance(width_hz, (list, tuple)):
        widths = list(width_hz) + [max(6.0 * fs / n, 1000.0)] * (len(freqs) - len(width_hz))
    else:
        widths = [width_hz or max(6.0 * fs / n, 1000.0)] * len(freqs)
    for f0, width in zip(freqs, widths):
        d = np.abs(f - f0) / (width / 2.0)
        atten = np.where(d < 1.0, 0.5 * (1.0 + np.cos(np.pi * np.clip(d, 0, 1))), 0.0)
        X *= (1.0 - atten)
    return np.fft.ifft(X).astype(np.complex64)


def _ber_vs_truth(bits: np.ndarray, truth: np.ndarray, max_shift: int = 64) -> tuple[float, int, int]:
    """Minimum BER over bit shifts and inversion; returns (ber, shift, invert)."""
    bits = np.asarray(bits, dtype=np.uint8)
    truth = np.asarray(truth, dtype=np.uint8)
    best = (1.0, 0, 0)
    for shift in range(-max_shift, max_shift + 1):
        if shift >= 0:
            a, b = bits[shift:], truth
        else:
            a, b = bits, truth[-shift:]
        n = min(len(a), len(b))
        if n <= 0:
            continue
        for inv in (0, 1):
            err = float(np.mean((a[:n] ^ inv) != b[:n]))
            if err < best[0]:
                best = (err, shift, inv)
    return best


def _result_summary(res: DemodResult) -> dict[str, Any]:
    variants = []
    for v in res.variants[:12]:
        variants.append({"name": v.name, "n_bits": int(len(v.bits)),
                         "hex": np.packbits(v.bits[: (len(v.bits) // 8) * 8],
                                            bitorder="big").tobytes()[:24].hex()})
    return {
        "modulation": res.modulation,
        "symbol_rate_hz": res.symbol_rate,
        "best_variant": res.best.name if res.best else None,
        "best_score": res.best_score,
        "best_text": res.best_text,
        "best_bytes_hex": res.best_bytes[:64].hex(),
        "n_bits": int(len(res.best.bits)) if res.best else 0,
        "variants": variants,
    }


def receive_signal(sig: Signal, out_dir: str | Path = "out",
                   truth_path: str | Path | None = None, plot: bool = True,
                   notch: bool = True) -> dict[str, Any]:
    """Run the full prototype chain on an in-memory Signal and write a JSON report."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    obs = describe(sig)
    coarse = detect_bursts(sig.x, sig.fs)

    intf = (detect_interferers_from_silence(sig.x, sig.fs, coarse) if notch else [])
    obs["narrowband_interferers"] = intf
    interferers = [p["freq_hz"] for p in intf]
    widths = [max(2.0 * p.get("width_hz", 1000.0), 1000.0) for p in intf]
    x = notch_interferers(sig.x, sig.fs, interferers, widths) if interferers else sig.x

    bursts = detect_bursts(x, sig.fs)
    if plot:
        plot_observation(sig, out_dir / "observation.png", segments=bursts)

    truth = {}
    if truth_path:
        truth = json.loads(Path(truth_path).read_text(encoding="utf-8"))

    segments_out = []
    for i, b in enumerate(bursts):
        seg = trim_active(x[b["start"]:b["end"]], sig.fs)
        if len(seg) < 64:
            continue
        feat = extract_features(seg, sig.fs)
        mod, scores = classify(feat)
        sr0 = estimate_symbol_rate(seg, sig.fs, mod)
        if mod == "ASK":
            sr = refine_symbol_rate(seg, sig.fs, mod, sr0)
            sr = refine_symbol_rate(seg, sig.fs, mod, sr, span=0.02, n=21)
        elif mod == "FSK":
            sr = refine_symbol_rate(seg, sig.fs, mod, sr0)
        else:
            sr = sr0
        res = demodulate(seg, sig.fs, mod, sr)
        summary = _result_summary(res)
        summary["symbol_rate_initial_hz"] = sr0
        summary.update({
            "index": i,
            "start_s": b["start"] / sig.fs,
            "end_s": b["end"] / sig.fs,
            "duration_s": b["duration_s"],
            "classifier_scores": scores,
            "features": feat.to_dict(),
        })

        if truth.get("segments"):
            ts = min(truth["segments"], key=lambda s: abs(
                (s["start"] + s["end"]) / 2 / truth["fs"] - (b["start"] + b["end"]) / 2 / sig.fs))
            tbits = np.asarray(ts["bits"], dtype=np.uint8)
            best = (1.0, 0, 0, "")
            for v in res.variants:
                ber, shift, inv = _ber_vs_truth(v.bits, tbits)
                if ber < best[0]:
                    best = (ber, shift, inv, v.name)
            summary["truth"] = {
                "modulation": ts["modulation"], "payload": ts["payload"],
                "symbol_rate_hz": ts["symbol_rate"],
                "mod_correct": mod == ts["modulation"],
                "best_ber": best[0], "ber_shift": best[1],
                "ber_inverted": bool(best[2]), "ber_variant": best[3],
            }
        segments_out.append(summary)

    report = {
        "file": sig.path or "<memory>",
        "observation": obs,
        "interference": {"notched_hz": interferers, "widths_hz": widths,
                         "details": intf},
        "n_segments": len(segments_out),
        "segments": segments_out,
    }
    (out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def receive_file(path: str | Path, fs: float | None = None, out_dir: str | Path = "out",
                 truth_path: str | Path | None = None, plot: bool = True,
                 notch: bool = True) -> dict[str, Any]:
    """Load a signal file and run the receive chain."""
    return receive_signal(load_signal(path, fs=fs), out_dir=out_dir,
                          truth_path=truth_path, plot=plot, notch=notch)
