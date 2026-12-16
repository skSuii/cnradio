"""Demodulators for ASK, FSK, BPSK and QPSK with timing/carrier recovery."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import signal as sps


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------

def rrc_taps(fs: float, sr: float, beta: float = 0.35, span: int = 6) -> np.ndarray:
    """Root-raised-cosine taps sampled at fs for symbol rate sr."""
    sps_ = fs / sr
    n = int(span * sps_)
    t = np.arange(-n // 2, n // 2 + 1) / fs
    Ts = 1.0 / sr
    h = np.empty_like(t, dtype=np.float64)
    for i, ti in enumerate(t):
        if abs(ti) < 1e-12:
            h[i] = (1.0 + beta * (4.0 / np.pi - 1.0)) / Ts
        elif beta > 0 and abs(abs(4 * beta * ti / Ts) - 1.0) < 1e-9:
            h[i] = (beta / (Ts * np.sqrt(2))) * (
                (1 + 2 / np.pi) * np.sin(np.pi / (4 * beta))
                + (1 - 2 / np.pi) * np.cos(np.pi / (4 * beta)))
        else:
            x = ti / Ts
            h[i] = (1.0 / Ts) * (
                (np.sin(np.pi * x * (1 - beta))
                 + 4 * beta * x * np.cos(np.pi * x * (1 + beta)))
                / (np.pi * x * (1 - (4 * beta * x) ** 2)))
    h /= np.sqrt(np.sum(h ** 2)) + 1e-30
    return h


def _interp_complex(x: np.ndarray, pos: np.ndarray) -> np.ndarray:
    idx = np.arange(len(x))
    pos = np.clip(pos, 0, len(x) - 1.001)
    return (np.interp(pos, idx, x.real) + 1j * np.interp(pos, idx, x.imag)).astype(np.complex64)


def _lowpass(x: np.ndarray, fs: float, cutoff: float, order: int = 4) -> np.ndarray:
    cutoff = float(np.clip(cutoff, 1.0, 0.49 * fs))
    b, a = sps.butter(order, cutoff / (fs / 2), btype="low")
    return sps.filtfilt(b, a, x.astype(np.complex128)).astype(np.complex64)


def _otsu_threshold(v: np.ndarray) -> float:
    v = np.asarray(v, dtype=np.float64)
    hist, edges = np.histogram(v, bins=64)
    centers = (edges[:-1] + edges[1:]) / 2
    total = hist.sum()
    if total == 0:
        return float(np.mean(v))
    w0 = np.cumsum(hist)
    w1 = total - w0
    m0 = np.cumsum(hist * centers)
    mt = m0[-1]
    valid = (w0 > 0) & (w1 > 0)
    if not valid.any():
        return float(np.median(v))
    between = np.zeros_like(centers)
    between[valid] = (mt * w0[valid] / total - m0[valid]) ** 2 / (w0[valid] * w1[valid])
    return float(centers[np.argmax(between)])


def find_timing(x: np.ndarray, fs: float, sr: float, mod: str,
                n_offsets: int = 32) -> tuple[float, np.ndarray]:
    """Choose the sampling offset that maximizes a modulation-specific criterion."""
    sps_ = fs / sr
    nsym = int(len(x) / sps_)
    if nsym < 8:
        return 0.0, _interp_complex(x, np.arange(0, len(x), sps_))
    best_off, best_score, best_y = 0.0, -np.inf, None
    for off in np.linspace(0, sps_, n_offsets, endpoint=False):
        pos = off + np.arange(nsym) * sps_
        y = _interp_complex(x, pos)
        if mod == "ASK":
            score = float(np.var(np.abs(y)))
        elif mod == "FSK":
            score = float(np.median(np.abs(y.real)))
        elif mod == "BPSK":
            score = float(np.percentile(np.abs(y.real), 20))
        else:  # QPSK
            score = float(np.percentile(
                np.minimum(np.abs(y.real), np.abs(y.imag)), 20))
        if score > best_score:
            best_off, best_score, best_y = float(off), score, y
    return best_off, best_y


def track_timing(y: np.ndarray, fs: float, sr: float, mod: str,
                 block: int = 64) -> np.ndarray:
    """Per-block timing selection so slow sample-clock drift cannot accumulate."""
    sps_ = fs / sr
    nsym = int(len(y) / sps_)
    if nsym < 2 * block:
        return find_timing(y, fs, sr, mod)[1]
    out = []
    for start in range(0, nsym, block):
        n = min(block, nsym - start)
        lo = int(start * sps_)
        hi = min(len(y), int((start + n) * sps_) + 2)
        _, ys = find_timing(y[lo:hi], fs, sr, mod)
        out.append(ys[:n])
    return np.concatenate(out)


def _otsu_ratio(v: np.ndarray) -> float:
    """Between-class variance ratio for a two-level signal."""
    v = np.asarray(v, dtype=np.float64)
    hist, edges = np.histogram(v, bins=48)
    centers = (edges[:-1] + edges[1:]) / 2
    total = hist.sum()
    if total == 0:
        return 0.0
    w0 = np.cumsum(hist)
    w1 = total - w0
    m0 = np.cumsum(hist * centers)
    mt = m0[-1]
    valid = (w0 > 0) & (w1 > 0)
    if not valid.any():
        return 0.0
    between = np.zeros_like(centers)
    between[valid] = (mt * w0[valid] / total - m0[valid]) ** 2 / (w0[valid] * w1[valid])
    var = np.var(v) + 1e-30
    return float(np.max(between) / var)


def refine_symbol_rate(x: np.ndarray, fs: float, mod: str, sr0: float,
                       span: float = 0.15, n: int = 25) -> float:
    """Refine a coarse symbol-rate estimate by maximizing the eye opening."""
    span = 0.03 if mod in ("BPSK", "QPSK") else span
    best = (-1.0, sr0)
    for sr in np.linspace((1 - span) * sr0, (1 + span) * sr0, n):
        if sr <= 0 or fs / sr < 2:
            continue
        if mod in ("BPSK", "QPSK"):
            y = np.convolve(x, rrc_taps(fs, sr), mode="same").astype(np.complex64)
        elif mod == "ASK":
            env = np.abs(x).astype(np.float64)
            env = sps.filtfilt(*sps.butter(4, min(0.9 * sr / (fs / 2), 0.9)), env)
            y = env.astype(np.complex64)
        else:
            d = np.angle(x[1:] * np.conj(x[:-1])).astype(np.float64) / (2 * np.pi) * fs
            d = sps.filtfilt(*sps.butter(4, min(0.9 * sr / (fs / 2), 0.9)), d)
            y = d.astype(np.complex64)
        _, ys = find_timing(y, fs, sr, mod)
        if mod == "ASK":
            q = _otsu_ratio(np.abs(ys))
        elif mod == "FSK":
            v = ys.real
            thr = (np.percentile(v, 25) + np.percentile(v, 75)) / 2
            model = 2 * (v > thr).astype(np.float64) - 1
            q = float(abs(np.corrcoef(v, model)[0, 1])) if v.std() > 0 else 0.0
        elif mod == "BPSK":
            q = float(np.percentile(np.abs(ys.real), 20))
        else:
            q = float(np.percentile(np.minimum(np.abs(ys.real), np.abs(ys.imag)), 20))
        if q > best[0]:
            best = (q, float(sr))
    return best[1]


def estimate_cfo(y: np.ndarray, mod: str) -> float:
    """Carrier offset in cycles/symbol from the M-th power spectrum."""
    M = 2 if mod == "BPSK" else 4
    z = y ** M
    z = z - z.mean()
    nfft = 1 << int(np.ceil(np.log2(max(16, len(z)))))
    Z = np.abs(np.fft.fftshift(np.fft.fft(z, nfft)))
    freqs = np.fft.fftshift(np.fft.fftfreq(nfft))
    return float(freqs[np.argmax(Z)] / M)


def cfo_candidates(y: np.ndarray, mod: str, top: int = 5) -> list[float]:
    """Several CFO hypotheses from the strongest M-th power spectral peaks."""
    M = 2 if mod == "BPSK" else 4
    z = y ** M
    z = z - z.mean()
    nfft = 1 << int(np.ceil(np.log2(max(16, len(z)))))
    Z = np.abs(np.fft.fftshift(np.fft.fft(z, nfft)))
    freqs = np.fft.fftshift(np.fft.fftfreq(nfft))
    pk, _ = sps.find_peaks(Z, distance=max(2, nfft // 1000))
    if len(pk) == 0:
        return [0.0]
    order = np.argsort(Z[pk])[::-1][:top]
    out = []
    for i in order:
        f = float(freqs[pk[i]] / M)
        if all(abs(f - g) > 1e-4 for g in out):
            out.append(f)
    return out


def _psk_phase_correct(y: np.ndarray, mod: str, mu: float = 0.05,
                       passes: int = 4) -> np.ndarray:
    M = 2 if mod == "BPSK" else 4
    z = y.copy()
    phase = float(np.angle(np.mean(z ** M)) / M)
    z = z * np.exp(-1j * phase)
    for _ in range(passes):
        if mod == "BPSK":
            d = np.sign(z.real) + 0j
        else:
            d = (np.sign(z.real) + 1j * np.sign(z.imag)) / np.sqrt(2)
        err = np.imag(z * np.conj(d))
        phase = mu * err
        z = z * np.exp(-1j * phase)
    return z


# ----------------------------------------------------------------------------
# bit packing / text scoring
# ----------------------------------------------------------------------------

MAGIC = {
    b"\x89PNG": "PNG", b"\xff\xd8\xff": "JPEG", b"GIF8": "GIF",
    b"%PDF": "PDF", b"PK\x03\x04": "ZIP", b"\x1f\x8b": "GZIP",
    b"SDR": "SDR", b"GNU": "GNU Radio",
}

SYNC = bytes.fromhex("1ACFFC1D")


def find_payload(data: bytes, window: int = 16) -> bytes | None:
    """Locate the sync word (normal or inverted) and return the bytes after it."""
    for pat in (SYNC, bytes(b ^ 0xFF for b in SYNC)):
        i = data.find(pat, 0, window)
        if i >= 0:
            return data[i + len(SYNC):]
    return None


def pack_bits(bits: np.ndarray, offset: int = 0) -> bytes:
    b = np.asarray(bits, dtype=np.uint8)[offset:]
    n = (len(b) // 8) * 8
    return np.packbits(b[:n], bitorder="big").tobytes()


def text_score(bits: np.ndarray) -> tuple[float, bytes, str, int]:
    """Best printable-ASCII / magic-header score over bit offset and inversion."""
    best = (-1.0, b"", "", 0)
    for invert in (False, True):
        b = 1 - np.asarray(bits, dtype=np.uint8) if invert else np.asarray(bits, dtype=np.uint8)
        for off in range(8):
            data = pack_bits(b, off)
            if not data:
                continue
            printable = float(np.mean([(32 <= c <= 126) or c in (9, 10, 13) for c in data[:512]]))
            magic_bonus = 0.0
            for sig, name in MAGIC.items():
                if data.startswith(sig):
                    magic_bonus = 1.0
                    break
            sync_bonus = 2.0 if find_payload(data) is not None else 0.0
            score = printable + magic_bonus + sync_bonus
            text = data[:200].decode("latin-1")
            if score > best[0]:
                best = (score, data, text, off)
    return best


@dataclass
class BitVariant:
    name: str
    bits: np.ndarray


@dataclass
class DemodResult:
    modulation: str
    symbol_rate: float
    cfo: float = 0.0
    variants: list[BitVariant] = field(default_factory=list)
    best: BitVariant | None = None
    best_text: str = ""
    best_bytes: bytes = b""
    best_score: float = 0.0

    def choose_best(self) -> None:
        best = (-1.0, None, b"", "", 0)
        for v in self.variants:
            score, data, text, _ = text_score(v.bits)
            if score > best[0]:
                best = (score, v, data, text, 0)
        self.best_score = best[0]
        self.best = best[1]
        self.best_bytes = best[2]
        self.best_text = best[3]
        payload = find_payload(best[2]) if best[2] else None
        if payload is not None:
            txt = payload.decode("latin-1")
            cut = len(txt)
            for i, ch in enumerate(txt):
                if not ((32 <= ord(ch) <= 126) or ch in "\t\r\n"):
                    cut = i
                    break
            self.best_text = txt[:cut]


# ----------------------------------------------------------------------------
# demodulators
# ----------------------------------------------------------------------------

def demod_ask(x: np.ndarray, fs: float, sr: float) -> DemodResult:
    env = np.abs(x).astype(np.float64)
    env = sps.filtfilt(*sps.butter(4, min(0.9 * sr / (fs / 2), 0.9)), env)
    y = track_timing(env.astype(np.complex64), fs, sr, "ASK")
    a = np.abs(y)
    thr = _otsu_threshold(a)
    bits = (a > thr).astype(np.uint8)
    res = DemodResult("ASK", sr, variants=[BitVariant("ask", bits),
                                           BitVariant("ask_inv", 1 - bits)])
    res.choose_best()
    return res


def demod_fsk(x: np.ndarray, fs: float, sr: float) -> DemodResult:
    d = np.angle(x[1:] * np.conj(x[:-1])).astype(np.float64) / (2 * np.pi) * fs
    d = sps.filtfilt(*sps.butter(4, min(0.9 * sr / (fs / 2), 0.9)), d)
    _, y = find_timing(d.astype(np.complex64), fs, sr, "FSK")
    f = np.real(y)
    # two-cluster threshold (mark/space)
    lo = np.percentile(f, 25)
    hi = np.percentile(f, 75)
    thr = (lo + hi) / 2
    bits = (f > thr).astype(np.uint8)
    res = DemodResult("FSK", sr, variants=[BitVariant("fsk", bits),
                                           BitVariant("fsk_inv", 1 - bits)])
    res.choose_best()
    return res


def demod_psk(x: np.ndarray, fs: float, sr: float, mod: str) -> DemodResult:
    h = rrc_taps(fs, sr)
    y = np.convolve(x, h, mode="same").astype(np.complex64)
    # Coarse carrier removal at sample rate, so the timing metric is not washed out.
    # Several hypotheses are scored because ISI can create stronger image peaks.
    M = 2 if mod == "BPSK" else 4
    n = np.arange(len(y))
    coarse = (-1.0, 0.0, y)
    for c in cfo_candidates(y, mod):
        yy = y * np.exp(-2j * np.pi * c * n)
        off, ys = find_timing(yy, fs, sr, mod)
        q = float(abs(np.mean(ys ** M)) / (np.mean(np.abs(ys) ** 2) + 1e-30))
        if q > coarse[0]:
            coarse = (q, c, ys)
    _, cfo_s, y = coarse
    k = np.arange(len(y))
    cfo0 = estimate_cfo(y, mod)
    cands = list(np.linspace(cfo0 - 0.02, cfo0 + 0.02, 41))
    cands += [cfo0 + m / M for m in (-2, -1, 1, 2)]
    best = (-1.0, 0.0, y)
    for cand in cands:
        if abs(cand) >= 0.5:
            continue
        z = y * np.exp(-2j * np.pi * cand * k)
        quality = float(abs(np.mean(z ** M)) / (np.mean(np.abs(z) ** 2) + 1e-30))
        if quality > best[0]:
            best = (quality, cand, z)
    _, cfo, y = best
    cfo += cfo_s * (fs / sr)
    # Resolve the phase ambiguity by maximizing the eye opening, not by the
    # M-th power phase (which can land 45 degrees off for QPSK).
    best_ph = (-1.0, 0.0, y)
    for ph in np.linspace(0, np.pi / M, 4 * M, endpoint=False):
        z = y * np.exp(-1j * ph)
        if mod == "BPSK":
            score = float(np.percentile(np.abs(z.real), 20))
        else:
            score = float(np.percentile(np.minimum(np.abs(z.real), np.abs(z.imag)), 20))
        if score > best_ph[0]:
            best_ph = (score, ph, z)
    _, _, y = best_ph
    variants: list[BitVariant] = []
    for rot in range(M):
        z = y * np.exp(1j * 2 * np.pi * rot / M)
        if mod == "BPSK":
            bits = (z.real > 0).astype(np.uint8)
            variants.append(BitVariant(f"bpsk_rot{rot}", bits))
        else:
            b0 = (z.real > 0).astype(np.uint8)
            b1 = (z.imag > 0).astype(np.uint8)
            variants.append(BitVariant(f"qpsk_iq_rot{rot}", np.column_stack([b0, b1]).ravel()))
            variants.append(BitVariant(f"qpsk_gray_rot{rot}",
                                       np.column_stack([b0, b0 ^ b1]).ravel()))

    # differential variants (robust to phase ambiguity)
    dph = np.angle(y[1:] * np.conj(y[:-1]))
    if mod == "BPSK":
        variants.append(BitVariant("bpsk_diff", (dph > 0).astype(np.uint8)))
    else:
        q = (np.round(dph / (np.pi / 2)).astype(int) % 4)
        variants.append(BitVariant("qpsk_diff_q", np.column_stack([
            (q & 1).astype(np.uint8), (q >> 1).astype(np.uint8)]).ravel()))

    res = DemodResult(mod, sr, cfo=cfo, variants=variants)
    res.choose_best()
    return res


def demodulate(x: np.ndarray, fs: float, mod: str, sr: float) -> DemodResult:
    if mod == "ASK":
        return demod_ask(x, fs, sr)
    if mod == "FSK":
        return demod_fsk(x, fs, sr)
    if mod in ("BPSK", "QPSK"):
        return demod_psk(x, fs, sr, mod)
    raise ValueError(mod)
