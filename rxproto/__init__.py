"""rxproto - prototype digital receiver for multi-modulation signal files."""

from .signal_io import Signal, load_signal, save_signal
from .observe import describe, detect_bursts, plot_observation, spectral_peaks, welch_psd
from .classify import classify, estimate_symbol_rate, extract_features
from .demod import demodulate
from .pipeline import receive_file, receive_signal, notch_interferers
from .simulate import simulate

__all__ = [
    "Signal", "load_signal", "save_signal",
    "describe", "detect_bursts", "plot_observation", "spectral_peaks", "welch_psd",
    "classify", "estimate_symbol_rate", "extract_features",
    "demodulate", "receive_file", "receive_signal", "notch_interferers", "simulate",
]
