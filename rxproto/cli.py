"""Command line interface for the receiver prototype."""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np

from .observe import describe
from .pipeline import receive_file
from .signal_io import load_signal
from .simulate import simulate


def _print_report(report: dict) -> None:
    obs = report["observation"]
    print(f"file: {report['file']}")
    print(f"fs: {obs['fs']:.0f} Hz   duration: {obs['duration_s']*1e3:.2f} ms   "
          f"occupied BW: {obs['occupied_bw_hz']:.0f} Hz")
    print(f"notched interferers: {report['interference']['notched_hz']}")
    print(f"segments: {report['n_segments']}")
    header = f"{'#':>2} {'t_start':>8} {'dur':>7} {'mod':>5} {'truth':>5} {'sr':>9} {'BER':>7}  text"
    print(header)
    print("-" * len(header))
    for s in report["segments"]:
        t = s.get("truth", {})
        ber = f"{t.get('best_ber', float('nan')):.3f}" if t else "-"
        text = s["best_text"][:40].encode("ascii", "replace").decode("ascii")
        print(f"{s['index']:>2} {s['start_s']*1e3:>7.2f}m {s['duration_s']*1e3:>6.2f}m "
              f"{s['modulation']:>5} {t.get('modulation', '-'):>5} "
              f"{s['symbol_rate_hz']/1e3:>7.1f}k {ber:>7}  {text!r}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rxproto", description="Digital receiver prototype")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_sim = sub.add_parser("simulate", help="generate a synthetic multi-modulation test signal")
    p_sim.add_argument("--out", default="sim")
    p_sim.add_argument("--seed", type=int, default=2026)

    p_rx = sub.add_parser("receive", help="analyse and demodulate a signal file")
    p_rx.add_argument("file")
    p_rx.add_argument("--fs", type=float, default=None, help="sample rate (Hz) if no sidecar")
    p_rx.add_argument("--out", default="out")
    p_rx.add_argument("--truth", default=None, help="ground-truth JSON for BER evaluation")
    p_rx.add_argument("--no-plot", action="store_true")
    p_rx.add_argument("--no-notch", action="store_true")

    p_info = sub.add_parser("info", help="print observation summary for a signal file")
    p_info.add_argument("file")
    p_info.add_argument("--fs", type=float, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "simulate":
        info = simulate(args.out, args.seed)
        print(f"wrote {info['signal']}  ({info['n_samples']} samples, fs={info['fs']:.0f})")
        return 0
    if args.cmd == "receive":
        report = receive_file(args.file, fs=args.fs, out_dir=args.out,
                              truth_path=args.truth, plot=not args.no_plot,
                              notch=not args.no_notch)
        _print_report(report)
        print(f"\nreport: {args.out}/report.json")
        return 0
    if args.cmd == "info":
        sig = load_signal(args.file, fs=args.fs)
        print(json.dumps(describe(sig), indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
