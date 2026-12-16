"""Synthetic test signal: ASK, FSK, BPSK and QPSK bursts plus interference.

Each burst carries a readable ASCII message framed by a 0x1ACFFC1D sync word,
so the receive chain can demonstrate both bit recovery (BER) and message
recovery.  Narrowband tones and AWGN are added on top to exercise the
interference-excision stage.

The real competition signal file is not required to exercise the prototype:
this generator produces an IQ recording with known ground truth.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .demod import rrc_taps
from .present import plot_overview, plot_segments
from .signal_io import Signal, save_signal

SYNC_BYTES = bytes.fromhex("1ACFFC1D")


def _bits_from_text(text: str) -> np.ndarray:
    return np.unpackbits(np.frombuffer(text.encode("ascii"), dtype=np.uint8))


def _upsample(symbols: np.ndarray, sps: int) -> np.ndarray:
    symbols = np.asarray(symbols)
    out = np.zeros(len(symbols) * sps, dtype=np.result_type(symbols.dtype, np.float64))
    out[::sps] = symbols
    return out


def _shape(x: np.ndarray, fs: float, sr: float, beta: float = 0.35) -> np.ndarray:
    h = rrc_taps(fs, sr, beta)
    return np.convolve(x, h, mode="same")


def frame_bits(text: str) -> np.ndarray:
    """Guard ones + sync word + ASCII payload + guard ones."""
    sync = np.unpackbits(np.frombuffer(SYNC_BYTES, dtype=np.uint8))
    payload = _bits_from_text(text)
    return np.concatenate([np.ones(8, dtype=np.uint8), sync, payload,
                           np.ones(8, dtype=np.uint8)])


def _burst(kind: str, bits: np.ndarray, fs: float, sr: float,
           carrier: float, sps: int) -> np.ndarray:
    if kind == "ASK":
        env = _shape(_upsample(bits.astype(np.float64), sps), fs, sr)
        env = np.clip(env / (np.max(np.abs(env)) + 1e-12), 0, 1)  # unipolar OOK
        base = env.astype(np.complex128)
    elif kind == "FSK":
        fdev = 0.8 * sr
        f = np.repeat(2 * bits.astype(np.float64) - 1, sps) * fdev
        phi = 2 * np.pi * np.cumsum(f + carrier) / fs
        return np.exp(1j * phi).astype(np.complex64)
    elif kind == "BPSK":
        sym = 1 - 2 * bits.astype(np.float64)
        base = _shape(_upsample(sym, sps), fs, sr).astype(np.complex128)
    elif kind == "QPSK":
        b0, b1 = bits[0::2].astype(np.float64), bits[1::2].astype(np.float64)
        sym = (1 - 2 * b0) + 1j * (1 - 2 * b1)
        base = _shape(_upsample(sym, sps), fs, sr).astype(np.complex128)
    else:
        raise ValueError(kind)
    t = np.arange(len(base)) / fs
    return (base * np.exp(2j * np.pi * carrier * t)).astype(np.complex64)


def simulate(out_dir: str | Path = "sim", seed: int = 2026,
             plots: bool = True) -> dict:
    rng = np.random.default_rng(seed)
    fs = 1_000_000.0
    gap = int(2e-3 * fs)
    specs = [
        ("ASK", 100_000.0, 20_000.0, "ASK:HELLO-RADIO-2026"),
        ("FSK", 50_000.0, 0.0, "FSK:HELLO-RADIO-2026"),
        ("BPSK", 100_000.0, -15_000.0, "BPSK:HELLO-RADIO-2026"),
        ("QPSK", 100_000.0, 12_000.0, "QPSK:HELLO-RADIO-2026"),
    ]
    parts: list[np.ndarray] = [np.zeros(gap, dtype=np.complex64)]
    segments = []
    for kind, sr, carrier, text in specs:
        sps = int(round(fs / sr))
        bits = frame_bits(text)
        if kind == "QPSK" and len(bits) % 2:
            bits = np.concatenate([bits, np.ones(1, dtype=np.uint8)])
        b = _burst(kind, bits, fs, sr, carrier, sps)
        start = sum(len(p) for p in parts)
        parts.append(b)
        parts.append(np.zeros(gap, dtype=np.complex64))
        segments.append({
            "modulation": kind, "symbol_rate": sr, "carrier_hz": carrier,
            "start": int(start), "end": int(start + len(b)),
            "n_bits": int(len(bits)), "payload": text,
            "sync_bytes_hex": SYNC_BYTES.hex(),
            "bits": bits.astype(int).tolist(),
        })
    x = np.concatenate(parts)

    t = np.arange(len(x)) / fs
    # Narrowband interferers + AWGN: the "interference" part of the task.
    interferers = [120_000.0, -210_000.0, 310_000.0]
    x = x + 0.25 * np.exp(2j * np.pi * interferers[0] * t)
    x = x + 0.12 * np.exp(2j * np.pi * interferers[1] * t + 0.7)
    x = x + 0.05 * np.exp(2j * np.pi * interferers[2] * t + 1.9)
    x = x + (rng.normal(0, 0.06, len(x)) + 1j * rng.normal(0, 0.06, len(x)))
    x = (x / np.max(np.abs(x)) * 0.95).astype(np.complex64)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sig_path = out_dir / "sim_signal.npy"
    save_signal(sig_path, x, fs, center_freq=0.0, source="rxproto.simulate")
    # Raw interleaved complex64 for GNU Radio's File Source block.
    x.astype(np.complex64).tofile(out_dir / "sim_signal.cfile")
    truth = {"fs": fs, "n_samples": len(x), "segments": segments,
             "interferers_hz": interferers,
             "noise_sigma": 0.06}
    (out_dir / "sim_truth.json").write_text(json.dumps(truth, indent=2),
                                           encoding="utf-8")

    plots_out = {}
    if plots:
        sig = Signal(x=x, fs=fs, path=str(sig_path))
        plots_out["overview"] = str(plot_overview(sig, truth, out_dir / "overview.png"))
        plots_out["constellations"] = str(plot_segments(
            sig, truth, out_dir / "constellations.png"))
    return {"signal": str(sig_path), "truth": str(out_dir / "sim_truth.json"),
            "fs": fs, "n_samples": len(x), "segments": segments,
            "plots": plots_out}
