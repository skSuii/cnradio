"""Feature extraction, modulation classification and symbol-rate estimation."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
from scipy import signal as sps
from scipy import stats


MODULATIONS = ("ASK", "FSK", "BPSK", "QPSK")


@dataclass
class Features:
    amp_cv: float
    amp_kurt: float
    duty_low: float
    freq_rel: float
    freq_iqr_rel: float
    freq_kurt: float
    ph2: float
    ph4: float
    psk2: float
    psk4: float
    c40: float
    c42: float
    env_peak_hz: float
    env_line_db: float
    snr_db: float
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def trim_active(x: np.ndarray, fs: float) -> np.ndarray:
    """Trim leading/trailing silence using a smoothed envelope."""
    a = np.abs(x)
    if len(a) < 64:
        return x
    win = max(1, int(fs * 2e-4))
    env = np.convolve(a, np.ones(win) / win, mode="same")
    noise = float(np.percentile(env, 20))
    peak = float(np.percentile(env, 95))
    thr = noise + 0.15 * max(peak - noise, 0.0)
    idx = np.flatnonzero(env > thr)
    if len(idx) < 32:
        return x
    return x[idx[0]: idx[-1] + 1]


def _spectral_line(s: np.ndarray, fs: float, fmin: float, fmax: float) -> tuple[float, float]:
    """Strongest spectral line of s in [fmin, fmax]; returns (freq_hz, prominence_db)."""
    s = np.asarray(s, dtype=np.float64)
    s = s - s.mean()
    if len(s) < 16:
        return 0.0, 0.0
    nfft = 1 << int(np.ceil(np.log2(min(len(s), 1 << 16))))
    mag = np.abs(np.fft.rfft(s * np.hanning(len(s)), nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / fs)
    db = 20 * np.log10(mag + 1e-30)
    mask = (freqs >= fmin) & (freqs <= fmax)
    if not mask.any():
        return 0.0, 0.0
    idx = np.flatnonzero(mask)
    k = idx[np.argmax(db[idx])]
    return float(freqs[k]), float(db[k] - np.median(db[mask]))


def _tone_freq(z: np.ndarray, fs: float, div: int) -> float:
    z = z - z.mean()
    if len(z) < 16:
        return 0.0
    nfft = 1 << int(np.ceil(np.log2(len(z))))
    Z = np.abs(np.fft.fftshift(np.fft.fft(z, nfft)))
    fr = np.fft.fftshift(np.fft.fftfreq(nfft, 1.0 / fs))
    return float(fr[np.argmax(Z)] / div)


def estimate_snr(x: np.ndarray, fs: float) -> float:
    if len(x) < 64:
        return 0.0
    f, pxx = sps.welch(x, fs=fs, nperseg=min(1024, len(x)),
                       return_onesided=False, detrend=False)
    pxx = np.fft.fftshift(pxx)
    floor = np.median(pxx)
    sig = np.mean(np.maximum(pxx - floor, 0))
    return float(10 * np.log10((sig + 1e-30) / (floor + 1e-30)))


def extract_features(x: np.ndarray, fs: float) -> Features:
    x = np.asarray(x, dtype=np.complex64)
    x = x - x.mean()
    a = np.abs(x).astype(np.float64)
    p = float(np.mean(a ** 2)) + 1e-30
    amp_cv = float(a.std() / (a.mean() + 1e-30))
    amp_kurt = float(stats.kurtosis(a, fisher=False))
    duty_low = float(np.mean(a < 0.25 * np.percentile(a, 95)))

    good = a > 0.3 * np.median(a)
    u = x / (a + 1e-30)
    valid = good[1:] & good[:-1]
    dphi = np.angle(u[1:] * np.conj(u[:-1])).astype(np.float64)
    d = dphi[valid] if valid.any() else dphi
    psk2 = float(abs(np.mean(np.exp(1j * 2 * d))))
    psk4 = float(abs(np.mean(np.exp(1j * 4 * d))))

    phi = np.unwrap(np.angle(x.astype(np.complex64))).astype(np.float64)
    finst = np.diff(phi) / (2 * np.pi) * fs
    fv = finst[valid] if valid.any() else finst
    f_med = float(np.median(fv)) if len(fv) else 0.0
    dev = fv - f_med
    mad = float(np.median(np.abs(dev))) + 1e-12
    dev_c = np.clip(dev, -8 * mad, 8 * mad)
    freq_rel = float(np.median(np.abs(dev_c)) / fs)
    freq_iqr_rel = float((np.percentile(dev_c, 75) - np.percentile(dev_c, 25)) / fs)
    freq_kurt = float(stats.kurtosis(dev_c)) if len(dev_c) > 8 else 0.0

    tt = np.arange(len(x)) / fs
    f2 = _tone_freq(x ** 2, fs, 2)
    f4 = _tone_freq(x ** 4, fs, 4)
    ph2 = float(abs(np.mean(np.exp(2j * (phi[good] - 2 * np.pi * f2 * tt[good])))))
    ph4 = float(abs(np.mean(np.exp(4j * (phi[good] - 2 * np.pi * f4 * tt[good])))))

    z = (x / np.sqrt(p)).astype(np.complex64)
    m20 = np.mean(z * z)
    m40 = np.mean(z ** 4)
    m42 = np.mean(np.abs(z) ** 4)
    c40 = float(abs(m40 - 3 * m20 * m20))
    c42 = float(abs(m42 - abs(m20) ** 2 - 2))

    env = a - a.mean()
    env_peak, env_line = _spectral_line(env, fs, fs / 5000, fs / 8)

    return Features(
        amp_cv=amp_cv, amp_kurt=amp_kurt, duty_low=duty_low,
        freq_rel=freq_rel, freq_iqr_rel=freq_iqr_rel, freq_kurt=freq_kurt,
        ph2=ph2, ph4=ph4, psk2=psk2, psk4=psk4, c40=c40, c42=c42,
        env_peak_hz=env_peak, env_line_db=env_line, snr_db=estimate_snr(x, fs),
    )


def classify(feat: Features) -> tuple[str, dict[str, float]]:
    """Rule based classifier using envelope, frequency and phase statistics."""
    scores = {
        "ASK": (max(0.0, feat.duty_low - 0.15) * 8.0
                + max(0.0, feat.amp_cv - 0.5) * 5.0),
        "FSK": (max(0.0, 1.5 - feat.freq_kurt) * 3.0
                + (max(0.0, feat.freq_rel - 0.01) * 80.0
                   if feat.freq_kurt < 1.5 else 0.0)
                - max(0.0, feat.amp_cv - 0.4) * 10.0),
        "BPSK": (max(0.0, feat.ph2 - 0.3) * 5.0 - max(0.0, feat.duty_low - 0.25) * 5.0),
        "QPSK": (max(0.0, feat.ph4 - 0.2) * 3.0
                 + max(0.0, 0.4 - feat.ph2) * 3.0
                 - max(0.0, feat.duty_low - 0.25) * 5.0),
    }
    mod = max(scores, key=scores.get)
    return mod, {k: round(float(v), 3) for k, v in scores.items()}


def _bandwidth_mask(x: np.ndarray, fs: float) -> float:
    """Signal bandwidth from the contiguous PSD region above noise + 6 dB."""
    f, pxx = sps.welch(x, fs=fs, nperseg=min(1024, len(x)),
                       return_onesided=False, detrend=False)
    f = np.fft.fftshift(f)
    db = 10 * np.log10(np.fft.fftshift(pxx) + 1e-30)
    msk = db > np.median(db) + 6
    pk = int(np.argmax(db))
    lo = hi = pk
    while lo > 0 and msk[lo - 1]:
        lo -= 1
    while hi < len(msk) - 1 and msk[hi + 1]:
        hi += 1
    return float(f[hi] - f[lo])


def estimate_symbol_rate(x: np.ndarray, fs: float, mod: str,
                         rolloff: float = 0.35) -> float:
    """Symbol rate estimate: spectral line for FSK, occupied-bandwidth for others."""
    a = np.abs(x).astype(np.float64)
    if mod == "FSK":
        phi = np.unwrap(np.angle(x)).astype(np.float64)
        fi = np.diff(phi) / (2 * np.pi) * fs
        fi = sps.medfilt(fi, 5)
        b = fi > np.median(fi)
        edges = np.flatnonzero(np.diff(b.astype(np.int8)) != 0)
        if len(edges) >= 4:
            intervals = np.diff(edges).astype(float)
            best_T, best_score = 0.0, -1.0
            for T in np.geomspace(4.0, min(4000.0, len(x) / 2), 600):
                r = intervals / T
                m = r >= 0.5
                if m.sum() < 3:
                    continue
                score = float(np.mean(np.exp(-((r[m] - np.round(r[m])) / 0.15) ** 2))
                              * min(1.0, m.sum() / len(intervals)))
                if score > best_score:
                    best_T, best_score = T, score
            if best_T > 0:
                return float(fs / best_T)
        sr, _ = _spectral_line(a, fs, max(100.0, fs / 2000), fs / 8)
        return float(sr) if sr > 0 else fs / 10.0

    dphi = np.angle(x[1:] * np.conj(x[:-1])).astype(np.float64)
    sr_phi, prom_phi = _spectral_line(np.abs(dphi), fs, max(100.0, fs / 2000), fs / 8)
    if mod in ("BPSK", "QPSK") and sr_phi > 0:
        return float(sr_phi)
    bw = _bandwidth_mask(x, fs)
    sr_bw = bw / (1.0 + rolloff) if bw > 0 else fs / 10.0
    if sr_phi > 0 and sr_bw > 0 and abs(sr_phi - sr_bw) / sr_bw < 0.3:
        return float(sr_phi)
    return float(sr_bw)
