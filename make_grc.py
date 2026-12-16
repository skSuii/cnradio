"""Generate the complete GNU Radio Companion flowgraphs for the receiver lab.

Usage:  gnuradio-env\\python.exe make_grc.py

Outputs
  rx_digital_receiver.grc           GUI flowgraph: full lab, 100+ blocks
  rx_digital_receiver_headless.grc  no-GUI flowgraph that runs to completion

The generator builds every block from the block templates shipped with the
installed GNU Radio (gnuradio/grc/blocks/*.block.yml), so parameter names and
defaults always match the running GNU Radio version.
"""

from __future__ import annotations

from pathlib import Path

import yaml

BLOCK_DIRS = [
    Path("gnuradio-env/Library/share/gnuradio/grc/blocks"),
    Path("gnuradio-env/Lib/site-packages/gnuradio/grc/blocks"),
]
OUT = Path(".")
SIG_FILE = "sim/sim_signal.cfile"

EPY_SOURCE = '''import os
import queue
import sys
import threading

# Make the rxproto package importable when GRC runs this file.
_here = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
for _p in (_here, os.path.dirname(_here), os.getcwd()):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
from gnuradio import gr
from rxproto.signal_io import Signal
from rxproto.pipeline import receive_signal

# The GNU Radio worker thread has a small native stack; scipy/numpy inside
# receive_signal needs a deeper one, so the heavy work runs on this thread.
_WORKER_STACK = 64 * 1024 * 1024


class blk(gr.sync_block):
    """数字接收系统: 观测 -> 干扰抑制 -> 分段 -> 识别 -> 解调 -> 报文恢复."""

    def __init__(self, fs=1000000.0, sig_file='sim/sim_signal.cfile',
                 truth_file='', out_dir='out_grc'):
        gr.sync_block.__init__(
            self, name='数字接收机', in_sig=[np.complex64], out_sig=None)
        self.fs = float(fs)
        self.sig_file = sig_file
        self.truth_file = truth_file or None
        self.out_dir = out_dir
        self.buf = np.empty(0, dtype=np.complex64)
        self.done = False
        try:
            self.expected = os.path.getsize(sig_file) // 8   # complex64
        except OSError:
            self.expected = 0
        self._jobs = queue.Queue()
        old = threading.stack_size()
        try:
            threading.stack_size(_WORKER_STACK)
        except (ValueError, RuntimeError):
            pass
        self._worker = threading.Thread(target=self._worker_main, name='rx-worker',
                                        daemon=True)
        self._worker.start()
        threading.stack_size(old)

    def _worker_main(self):
        while True:
            job, done = self._jobs.get()
            if job is None:
                return
            try:
                self._process(job)
            except Exception as exc:  # never leave work() waiting forever
                print('[rx] processing error: %s' % exc)
            finally:
                done.set()

    def _submit_and_wait(self, samples):
        done = threading.Event()
        self._jobs.put((samples, done))
        done.wait()

    def _process(self, samples):
        if len(samples) < 512:
            return
        rep = receive_signal(
            Signal(np.asarray(samples, dtype=np.complex64), self.fs),
            out_dir=self.out_dir, truth_path=self.truth_file, plot=False)
        lines = []
        for s in rep['segments']:
            t = s.get('truth', {})
            lines.append('[接收机] %-4s 符号率=%8.1f Hz 识别正确=%s BER=%s 报文=%r' % (
                s['modulation'], s['symbol_rate_hz'], t.get('mod_correct', '?'),
                t.get('best_ber', '?'), s['best_text']))
            # ASCII-safe console line (Windows consoles are often GBK)
            print('[rx] %-4s sr=%8.1f Hz mod_ok=%s ber=%s text=%r' % (
                s['modulation'], s['symbol_rate_hz'], t.get('mod_correct', 'n/a'),
                t.get('best_ber', 'n/a'),
                str(s['best_text']).encode('ascii', 'backslashreplace').decode('ascii')))
        lines.append('[接收机] 窄带干扰(Hz): %s' % rep['interference']['notched_hz'])
        text = '\\n'.join(lines)
        print('[rx] notched interferers (Hz): %s' % rep['interference']['notched_hz'])
        os.makedirs(self.out_dir, exist_ok=True)
        path = os.path.join(self.out_dir, 'recovered_messages.txt')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text + '\\n')

    def work(self, input_items, output_items):
        x = input_items[0]
        if self.done:
            return len(x)
        self.buf = np.concatenate([self.buf, x])
        if self.expected and len(self.buf) >= self.expected:
            self._submit_and_wait(self.buf[:self.expected])
            self.done = True
            self.buf = np.empty(0, dtype=np.complex64)
        return len(x)

    def stop(self):
        if not self.done:
            self._submit_and_wait(self.buf)
            self.done = True
        self._jobs.put((None, None))
        self._worker.join(timeout=5.0)
'''


def load_catalog() -> dict[str, dict]:
    """Index every installed GRC block template by its block id."""
    catalog: dict[str, dict] = {}
    for directory in BLOCK_DIRS:
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.block.yml")):
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            if isinstance(data, dict) and "id" in data:
                catalog.setdefault(data["id"], data)
    return catalog


CATALOG = load_catalog()


class Flowgraph:
    """Collects blocks and connections for one .grc file."""

    def __init__(self, gui: bool, out_name: str, title: str):
        self.gui = gui
        self.out_name = out_name
        self.title = title
        self.blocks: list[dict] = []
        self.connections: list[list[str]] = []
        self._next_y: dict[int, int] = {}

    # ------------------------------------------------------------------ layout
    def _coord(self, col: int) -> list[int]:
        y = self._next_y.get(col, 80)
        self._next_y[col] = y + 110
        return [60 + col * 380, y]

    # ------------------------------------------------------------------ blocks
    def add(self, block: dict) -> None:
        self.blocks.append(block)

    def tpl(self, block_id: str, bname: str, col: int = 0, alias: str | None = None,
            coord: list[int] | None = None, **params) -> None:
        """Instantiate an installed block template with overridden parameters."""
        tpl = CATALOG[block_id]
        values: dict = {}
        for par in tpl.get("parameters") or []:
            if "default" in par:
                values[par["id"]] = par["default"]
        values.update(params)
        if alias is not None:
            values["alias"] = alias
        self.add({
            "name": bname,
            "id": block_id,
            "parameters": values,
            "states": {
                "bus_sink": False, "bus_source": False, "bus_structure": None,
                "coordinate": coord or self._coord(col), "rotation": 0,
                "state": "enabled",
            },
        })

    def var(self, name: str, value, col: int = 0, comment: str = "") -> None:
        self.add({
            "name": name, "id": "variable",
            "parameters": {"comment": comment, "value": value},
            "states": {
                "bus_sink": False, "bus_source": False, "bus_structure": None,
                "coordinate": self._coord(col), "rotation": 0, "state": "enabled",
            },
        })

    def epy(self, name: str, col: int, alias: str, out_dir_expr: str) -> None:
        self.add({
            "name": name, "id": "epy_block",
            "parameters": {
                "_source_code": EPY_SOURCE,
                "affinity": "", "alias": alias, "comment": "",
                "fs": "samp_rate",
                "sig_file": "sig_file",
                "truth_file": "truth_file",
                "out_dir": out_dir_expr,
                "maxoutbuf": "0", "minoutbuf": "0",
            },
            "states": {
                "_io_cache": "",
                "bus_sink": False, "bus_source": False, "bus_structure": None,
                "coordinate": self._coord(col), "rotation": 0, "state": True,
            },
        })

    # -------------------------------------------------------------- connections
    def connect(self, src: str, dst: str, sport: int = 0, dport: int = 0) -> None:
        self.connections.append([src, str(sport), dst, str(dport)])

    # -------------------------------------------------------------------- output
    def to_dict(self) -> dict:
        opts = {
            "parameters": {
                "author": "", "catch_exceptions": "True", "category": "[GRC Hier Blocks]",
                "cmake_opt": "", "comment": "", "copyright": "", "description": "",
                "gen_cmake": "On", "gen_linking": "dynamic",
                "generate_options": "qt_gui" if self.gui else "no_gui",
                "hier_block_src_path": ".:", "id": self.out_name.removesuffix(".grc"),
                "max_nouts": "0", "output_language": "python", "placement": "(0,0)",
                "qt_qss_theme": "", "realtime_scheduling": "", "run": "True",
                "run_command": "{python} -u {filename}",
                "run_options": "prompt" if self.gui else "run",
                "sizing_mode": "fixed", "thread_safe_setters": "",
                "title": self.title, "window_size": "(1600,1000)",
            },
            "states": {
                "bus_sink": False, "bus_source": False, "bus_structure": None,
                "coordinate": [8, 8], "rotation": 0, "state": "enabled",
            },
        }
        return {
            "options": opts,
            "blocks": self.blocks,
            "connections": self.connections,
            "metadata": {"file_format": 1, "grc_version": "3.10.12.0"},
        }


# --------------------------------------------------------------------------- #
#  Reusable parameter sets
# --------------------------------------------------------------------------- #

def base_variables(fg: Flowgraph) -> None:
    fg.var("samp_rate", "1000000", comment="采样率 1 MS/s")
    fg.var("sig_file", f"'{SIG_FILE}'", comment="赛题信号文件 complex64 IQ")
    fg.var("truth_file", "'sim/sim_truth.json'", comment="真值（BER 评估）")
    fg.var("out_dir", "'out_grc'" if fg.gui else "'out_grc_headless'",
           comment="输出目录")
    fg.var("rf_gain", "1.0", comment="前端增益")
    fg.var("noise_amp", "0.01", comment="附加高斯噪声幅度")
    fg.var("tone_amp", "0.03", comment="窄带单音干扰幅度")
    fg.var("tone1_freq", "120e3", comment="干扰 1 (+120 kHz)")
    fg.var("tone2_freq", "-210e3", comment="干扰 2 (-210 kHz)")
    fg.var("tone3_freq", "310e3", comment="干扰 3 (+310 kHz)")
    fg.var("chan_cfo", "0.0", comment="信道载波频偏 Hz")
    fg.var("chan_eps", "1.0", comment="信道采样偏差 (epsilon)")
    fg.var("chan_noise", "0.002", comment="信道噪声电压")
    fg.var("chan_taps", "[1.0 + 0.0j, 0.15 - 0.05j, -0.05 + 0.02j]", comment="多径信道抽头")
    fg.var("lpf_cutoff", "250e3", comment="接收低通截止频率")
    fg.var("lpf_trans", "100e3", comment="低通过渡带")
    fg.var("lpf_taps", "firdes.low_pass(1.0, samp_rate, lpf_cutoff, lpf_trans)",
           comment="接收低通抽头")
    fg.var("fsk_dev", "25e3", comment="FSK 频偏")
    fg.var("fsk_gain", "samp_rate/(2*3.141592653589793*fsk_dev)",
           comment="正交鉴频增益")
    fg.var("sps", "8", comment="每符号样点数（估计值）")
    fg.var("costas_bw", "6.28/100.0", comment="Costas 环带宽")
    fg.var("sync_bw", "0.045", comment="符号同步环带宽")
    fg.var("access_code", "'10101010101010101010101010101010'",
           comment="同步字（32 bit）")
    fg.var("constellation_bpsk", "digital.constellation_bpsk()", comment="BPSK 星座")
    fg.var("constellation_qpsk", "digital.constellation_qpsk()", comment="QPSK 星座")
    fg.var("bit_file_ask", "out_dir + '/ask_bits.bin'", comment="ASK 恢复比特")
    fg.var("bit_file_fsk", "out_dir + '/fsk_bits.bin'", comment="FSK 恢复比特")
    fg.var("bit_file_bpsk", "out_dir + '/bpsk_bits.bin'", comment="BPSK 恢复比特")
    fg.var("bit_file_qpsk", "out_dir + '/qpsk_bits.bin'", comment="QPSK 恢复比特")


def source_section(fg: Flowgraph) -> None:
    """File source + synthesized interferers + noise + channel model + AGC + LPF."""
    fg.tpl("blocks_file_source", "file_source", 1,
           file="sig_file", type="complex",
           repeat="True" if fg.gui else "False", vlen=1,
           begin_tag="pmt.PMT_NIL", offset=0, length=0)
    fg.tpl("blocks_throttle2", "throttle", 1,
           type="complex", samples_per_second="samp_rate", vlen=1,
           ignoretag="True", limit="auto", maximum=0.1)

    for i in (1, 2, 3):
        fg.tpl("analog_sig_source_x", f"tone{i}", 1,
               type="complex", samp_rate="samp_rate",
               waveform="analog.GR_COS_WAVE",
               freq=f"tone{i}_freq", amp="tone_amp", offset=0, phase=0,
               showports="False")
    fg.tpl("analog_noise_source_x", "noise_src", 1,
           type="complex", noise_type="analog.GR_GAUSSIAN", amp="noise_amp", seed=42)

    for name in ("add_tones1", "add_tones2", "add_noise", "add_signal"):
        fg.tpl("blocks_add_xx", name, 1, type="cc", num_inputs=2, vlen=1)

    fg.tpl("channels_channel_model", "channel", 1,
           noise_voltage="chan_noise", freq_offset="chan_cfo", epsilon="chan_eps",
           taps="chan_taps", seed=7, block_tags="False")
    fg.tpl("analog_agc2_xx", "agc_rx", 1,
           type="complex", attack_rate=0.1, decay_rate=0.01,
           reference=1.0, gain=1.0, max_gain=65536)
    fg.tpl("blocks_multiply_const_vxx", "gain_rx", 1,
           type="complex", const="gain_slider" if fg.gui else "rf_gain", vlen=1)
    fg.tpl("fir_filter_xxx", "lpf_rx", 1,
           type="ccf", decim=1, taps="lpf_taps", samp_delay=0)

    fg.connect("file_source", "throttle")
    fg.connect("throttle", "add_signal")
    fg.connect("tone1", "add_tones1")
    fg.connect("tone2", "add_tones1", dport=1)
    fg.connect("add_tones1", "add_tones2")
    fg.connect("tone3", "add_tones2", dport=1)
    fg.connect("add_tones2", "add_noise")
    fg.connect("noise_src", "add_noise", dport=1)
    fg.connect("add_noise", "add_signal", dport=1)
    fg.connect("add_signal", "channel")
    fg.connect("channel", "agc_rx")
    fg.connect("agc_rx", "gain_rx")
    fg.connect("gain_rx", "lpf_rx")
    fg.epy("receiver", 1, "数字接收机", "out_dir")
    # The receiver consumes the untouched stream; the impairment/DSP lab below
    # runs in parallel so the end-to-end result is not degraded by the demo chain.
    fg.connect("throttle", "receiver")


def gui_ranges(fg: Flowgraph) -> None:
    if not fg.gui:
        return
    specs = [
        ("gain_slider", "RF 增益", "rf_gain", 0, 2, 0.01),
        ("noise_slider", "噪声幅度", "noise_amp", 0, 0.2, 0.001),
        ("tone_slider", "干扰幅度", "tone_amp", 0, 0.2, 0.001),
    ]
    for name, label, value, start, stop, step in specs:
        fg.tpl("variable_qtgui_range", name, 1,
               label=label, rangeType='"float"', value=value,
               start=start, stop=stop, step=step,
               widget="counter_slider", orient="QtCore.Qt.Horizontal",
               min_len=200, gui_hint="")


def ask_section(fg: Flowgraph) -> None:
    fg.tpl("blocks_complex_to_mag", "ask_mag", 2, vlen=1)
    fg.tpl("analog_agc_xx", "ask_agc", 2,
           type="float", rate=1e-4, reference=1.0, gain=1.0, max_gain=65536)
    fg.tpl("fir_filter_xxx", "ask_lpf", 2,
           type="fff", decim=1,
           taps="firdes.low_pass(1.0, samp_rate, 60e3, 20e3)", samp_delay=0)
    fg.tpl("digital_binary_slicer_fb", "ask_slicer", 2)
    fg.tpl("blocks_char_to_float", "ask_b2f", 2, vlen=1, scale=1.0)
    fg.tpl("digital_symbol_sync_xx", "ask_sync", 2,
           type="ff", ted_type="digital.TED_MUELLER_AND_MULLER",
           constellation="constellation_bpsk.base()",
           sps="sps", ted_gain=1.0, loop_bw="sync_bw", damping=1.0,
           max_dev=1.5, osps=1, resamp_type="digital.IR_MMSE_8TAP",
           nfilters=32, pfb_mf_taps="[]")
    fg.tpl("digital_binary_slicer_fb", "ask_slicer2", 2)
    fg.tpl("digital_correlate_access_code_tag_xx", "ask_corr", 2,
           type="byte", access_code="access_code", threshold=0, tagname="sync")
    fg.tpl("blocks_pack_k_bits_bb", "ask_pack", 2, k=8)
    fg.tpl("blocks_file_sink", "ask_file", 2,
           file="bit_file_ask", type="byte", vlen=1,
           unbuffered="False", append="False")

    fg.connect("lpf_rx", "ask_mag")
    fg.connect("ask_mag", "ask_agc")
    fg.connect("ask_agc", "ask_lpf")
    fg.connect("ask_lpf", "ask_slicer")
    fg.connect("ask_slicer", "ask_b2f")
    fg.connect("ask_b2f", "ask_sync")
    fg.connect("ask_sync", "ask_slicer2")
    fg.connect("ask_slicer2", "ask_corr")
    fg.connect("ask_corr", "ask_pack")
    fg.connect("ask_pack", "ask_file")

    if fg.gui:
        fg.tpl("qtgui_time_sink_x", "ask_time", 2,
               type="float", name="ASK 包络", ylabel="Amplitude", yunit='""',
               size=1024, srate="samp_rate", grid="True", autoscale="False",
               ymin=-1, ymax=1, nconnections=1, update_time=0.1, entags="True",
               gui_hint="0,0,1,2", tr_mode="qtgui.TRIG_MODE_FREE",
               tr_slope="qtgui.TRIG_MODE_POS", tr_level=0.0, tr_delay=0,
               tr_chan=0, tr_tag='""', ctrlpanel="False", legend="True",
               axislabels="True", stemplot="False")
        fg.tpl("qtgui_histogram_sink_x", "ask_hist", 2,
               type="float", name="ASK 幅度直方图", size=1024, bins=100,
               grid="True", autoscale="True", accum="False", xmin=-1, xmax=1,
               nconnections=1, update_time=0.1, gui_hint="0,2,1,2")
        fg.tpl("qtgui_number_sink", "ask_number", 2,
               name="ASK 软符号", type="float", autoscale="True", avg=0.0,
               graph_type="Number", nconnections=1, min=-2, max=2,
               update_time=0.1, gui_hint="0,4,1,1")
        fg.connect("ask_mag", "ask_time")
        fg.connect("ask_mag", "ask_hist")
        fg.connect("ask_sync", "ask_number")
    else:
        fg.tpl("blocks_probe_signal_x", "ask_probe", 2, type="float")
        fg.tpl("blocks_file_sink", "ask_soft_file", 2,
               file="out_dir + '/ask_soft.f32'", type="float", vlen=1,
               unbuffered="False", append="False")
        fg.tpl("blocks_vector_sink_x", "ask_vec", 2, type="float", vlen=1,
               reserve_items=1024)
        fg.connect("ask_lpf", "ask_probe")
        fg.connect("ask_sync", "ask_soft_file")
        fg.connect("ask_lpf", "ask_vec")


def fsk_section(fg: Flowgraph) -> None:
    fg.tpl("analog_quadrature_demod_cf", "fsk_demod", 3, gain="fsk_gain")
    fg.tpl("fir_filter_xxx", "fsk_lpf", 3,
           type="fff", decim=1,
           taps="firdes.low_pass(1.0, samp_rate, 80e3, 30e3)", samp_delay=0)
    fg.tpl("analog_agc_xx", "fsk_agc", 3,
           type="float", rate=1e-4, reference=1.0, gain=1.0, max_gain=65536)
    fg.tpl("digital_binary_slicer_fb", "fsk_slicer", 3)
    fg.tpl("blocks_char_to_float", "fsk_b2f", 3, vlen=1, scale=1.0)
    fg.tpl("digital_symbol_sync_xx", "fsk_sync", 3,
           type="ff", ted_type="digital.TED_MUELLER_AND_MULLER",
           constellation="constellation_bpsk.base()",
           sps="sps", ted_gain=1.0, loop_bw="sync_bw", damping=1.0,
           max_dev=1.5, osps=1, resamp_type="digital.IR_MMSE_8TAP",
           nfilters=32, pfb_mf_taps="[]")
    fg.tpl("digital_binary_slicer_fb", "fsk_slicer2", 3)
    fg.tpl("digital_correlate_access_code_tag_xx", "fsk_corr", 3,
           type="byte", access_code="access_code", threshold=0, tagname="sync")
    fg.tpl("blocks_pack_k_bits_bb", "fsk_pack", 3, k=8)
    fg.tpl("blocks_file_sink", "fsk_file", 3,
           file="bit_file_fsk", type="byte", vlen=1,
           unbuffered="False", append="False")

    fg.connect("lpf_rx", "fsk_demod")
    fg.connect("fsk_demod", "fsk_lpf")
    fg.connect("fsk_lpf", "fsk_agc")
    fg.connect("fsk_agc", "fsk_slicer")
    fg.connect("fsk_slicer", "fsk_b2f")
    fg.connect("fsk_b2f", "fsk_sync")
    fg.connect("fsk_sync", "fsk_slicer2")
    fg.connect("fsk_slicer2", "fsk_corr")
    fg.connect("fsk_corr", "fsk_pack")
    fg.connect("fsk_pack", "fsk_file")

    if fg.gui:
        fg.tpl("qtgui_time_sink_x", "fsk_time", 3,
               type="float", name="FSK 鉴频输出", ylabel="Amplitude", yunit='""',
               size=1024, srate="samp_rate", grid="True", autoscale="True",
               ymin=-1, ymax=1, nconnections=1, update_time=0.1, entags="True",
               gui_hint="1,0,1,2")
        fg.tpl("qtgui_number_sink", "fsk_number", 3,
               name="FSK 软符号", type="float", autoscale="True", avg=0.0,
               graph_type="Number", nconnections=1, min=-2, max=2,
               update_time=0.1, gui_hint="1,2,1,1")
        fg.connect("fsk_lpf", "fsk_time")
        fg.connect("fsk_sync", "fsk_number")
    else:
        fg.tpl("blocks_probe_signal_x", "fsk_probe", 3, type="float")
        fg.tpl("blocks_file_sink", "fsk_disc_file", 3,
               file="out_dir + '/fsk_disc.f32'", type="float", vlen=1,
               unbuffered="False", append="False")
        fg.tpl("blocks_vector_sink_x", "fsk_vec", 3, type="float", vlen=1,
               reserve_items=1024)
        fg.connect("fsk_lpf", "fsk_probe")
        fg.connect("fsk_lpf", "fsk_disc_file")
        fg.connect("fsk_lpf", "fsk_vec")


def bpsk_section(fg: Flowgraph) -> None:
    fg.tpl("digital_costas_loop_cc", "bpsk_costas", 4,
           w="costas_bw", order=2, use_snr="False")
    fg.tpl("digital_symbol_sync_xx", "bpsk_sync", 4,
           type="cc", ted_type="digital.TED_MUELLER_AND_MULLER",
           constellation="constellation_bpsk.base()",
           sps="sps", ted_gain=1.0, loop_bw="sync_bw", damping=1.0,
           max_dev=1.5, osps=1, resamp_type="digital.IR_MMSE_8TAP",
           nfilters=32, pfb_mf_taps="[]")
    fg.tpl("digital_constellation_decoder_cb", "bpsk_dec", 4,
           constellation="constellation_bpsk")
    fg.tpl("digital_diff_decoder_bb", "bpsk_diff", 4,
           coding="digital.DIFF_DIFFERENTIAL", modulus=2)
    fg.tpl("digital_correlate_access_code_tag_xx", "bpsk_corr", 4,
           type="byte", access_code="access_code", threshold=0, tagname="sync")
    fg.tpl("blocks_pack_k_bits_bb", "bpsk_pack", 4, k=8)
    fg.tpl("blocks_file_sink", "bpsk_file", 4,
           file="bit_file_bpsk", type="byte", vlen=1,
           unbuffered="False", append="False")

    fg.connect("lpf_rx", "bpsk_costas")
    fg.connect("bpsk_costas", "bpsk_sync")
    fg.connect("bpsk_sync", "bpsk_dec")
    fg.connect("bpsk_dec", "bpsk_diff")
    fg.connect("bpsk_diff", "bpsk_corr")
    fg.connect("bpsk_corr", "bpsk_pack")
    fg.connect("bpsk_pack", "bpsk_file")

    if fg.gui:
        fg.tpl("qtgui_const_sink_x", "bpsk_const", 4,
               type="complex", name="BPSK 星座", size=1024, grid="True",
               autoscale="True", ymin=-2, ymax=2, xmin=-2, xmax=2,
               nconnections=1, update_time=0.1, gui_hint="2,0,1,1")
        fg.tpl("qtgui_time_sink_x", "bpsk_time", 4,
               type="complex", name="BPSK 定时恢复", ylabel="Amplitude",
               yunit='""', size=1024, srate="samp_rate", grid="True",
               autoscale="True", ymin=-2, ymax=2, nconnections=1,
               update_time=0.1, entags="True", gui_hint="2,1,1,2")
        fg.connect("bpsk_costas", "bpsk_const")
        fg.connect("bpsk_sync", "bpsk_time")
    else:
        fg.tpl("blocks_probe_signal_x", "bpsk_probe", 4, type="complex")
        fg.tpl("blocks_file_sink", "bpsk_sym_file", 4,
               file="out_dir + '/bpsk_symbols.cfile'", type="complex", vlen=1,
               unbuffered="False", append="False")
        fg.tpl("blocks_vector_sink_x", "bpsk_vec", 4, type="complex", vlen=1,
               reserve_items=1024)
        fg.connect("bpsk_costas", "bpsk_probe")
        fg.connect("bpsk_sync", "bpsk_sym_file")
        fg.connect("bpsk_sync", "bpsk_vec")


def qpsk_section(fg: Flowgraph) -> None:
    fg.tpl("digital_costas_loop_cc", "qpsk_costas", 5,
           w="costas_bw", order=4, use_snr="False")
    fg.tpl("digital_symbol_sync_xx", "qpsk_sync", 5,
           type="cc", ted_type="digital.TED_MUELLER_AND_MULLER",
           constellation="constellation_qpsk.base()",
           sps="sps", ted_gain=1.0, loop_bw="sync_bw", damping=1.0,
           max_dev=1.5, osps=1, resamp_type="digital.IR_MMSE_8TAP",
           nfilters=32, pfb_mf_taps="[]")
    fg.tpl("digital_constellation_decoder_cb", "qpsk_dec", 5,
           constellation="constellation_qpsk")
    fg.tpl("digital_diff_decoder_bb", "qpsk_diff", 5,
           coding="digital.DIFF_DIFFERENTIAL", modulus=4)
    fg.tpl("blocks_unpack_k_bits_bb", "qpsk_unpack", 5, k=2)
    fg.tpl("digital_correlate_access_code_tag_xx", "qpsk_corr", 5,
           type="byte", access_code="access_code", threshold=0, tagname="sync")
    fg.tpl("blocks_pack_k_bits_bb", "qpsk_pack", 5, k=8)
    fg.tpl("blocks_file_sink", "qpsk_file", 5,
           file="bit_file_qpsk", type="byte", vlen=1,
           unbuffered="False", append="False")

    fg.connect("lpf_rx", "qpsk_costas")
    fg.connect("qpsk_costas", "qpsk_sync")
    fg.connect("qpsk_sync", "qpsk_dec")
    fg.connect("qpsk_dec", "qpsk_diff")
    fg.connect("qpsk_diff", "qpsk_unpack")
    fg.connect("qpsk_unpack", "qpsk_corr")
    fg.connect("qpsk_corr", "qpsk_pack")
    fg.connect("qpsk_pack", "qpsk_file")

    if fg.gui:
        fg.tpl("qtgui_const_sink_x", "qpsk_const", 5,
               type="complex", name="QPSK 星座", size=1024, grid="True",
               autoscale="True", ymin=-2, ymax=2, xmin=-2, xmax=2,
               nconnections=1, update_time=0.1, gui_hint="3,0,1,1")
        fg.tpl("qtgui_time_sink_x", "qpsk_time", 5,
               type="complex", name="QPSK 定时恢复", ylabel="Amplitude",
               yunit='""', size=1024, srate="samp_rate", grid="True",
               autoscale="True", ymin=-2, ymax=2, nconnections=1,
               update_time=0.1, entags="True", gui_hint="3,1,1,2")
        fg.connect("qpsk_costas", "qpsk_const")
        fg.connect("qpsk_sync", "qpsk_time")
    else:
        fg.tpl("blocks_probe_signal_x", "qpsk_probe", 5, type="complex")
        fg.tpl("blocks_file_sink", "qpsk_sym_file", 5,
               file="out_dir + '/qpsk_symbols.cfile'", type="complex", vlen=1,
               unbuffered="False", append="False")
        fg.tpl("blocks_vector_sink_x", "qpsk_vec", 5, type="complex", vlen=1,
               reserve_items=1024)
        fg.connect("qpsk_costas", "qpsk_probe")
        fg.connect("qpsk_sync", "qpsk_sym_file")
        fg.connect("qpsk_sync", "qpsk_vec")


def fec_section(fg: Flowgraph) -> None:
    pattern = [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 1, 0, 1,
               0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0]
    fg.tpl("blocks_vector_source_x", "fec_data", 6,
           type="byte", vector=str(pattern), tags="[]", repeat="False", vlen=1)
    fg.tpl("fec_encode_ccsds_27_bb", "fec_enc", 6)
    fg.tpl("blocks_char_to_float", "fec_c2f", 6, vlen=1, scale=1.0)
    fg.tpl("fec_decode_ccsds_27_fb", "fec_dec", 6)
    fg.tpl("blocks_char_to_float", "fec_c2f2", 6, vlen=1, scale=1.0)
    fg.tpl("blocks_file_sink", "fec_dec_file", 6,
           file="out_dir + '/fec_decoded.bin'", type="byte", vlen=1,
           unbuffered="False", append="False")
    fg.tpl("blocks_file_sink", "fec_ref_file", 6,
           file="out_dir + '/fec_reference.bin'", type="byte", vlen=1,
           unbuffered="False", append="False")

    fg.connect("fec_data", "fec_enc")
    fg.connect("fec_enc", "fec_c2f")
    fg.connect("fec_c2f", "fec_dec")
    fg.connect("fec_dec", "fec_c2f2")
    fg.connect("fec_dec", "fec_dec_file")
    fg.connect("fec_data", "fec_ref_file")

    if fg.gui:
        fg.tpl("qtgui_time_sink_x", "fec_time", 6,
               type="float", name="FEC 译码输出", ylabel="Bit", yunit='""',
               size=1024, srate="samp_rate", grid="True", autoscale="True",
               ymin=-1, ymax=2, nconnections=1, update_time=0.1,
               entags="True", gui_hint="4,0,1,2")
        fg.connect("fec_c2f2", "fec_time")
    else:
        fg.tpl("blocks_vector_sink_x", "fec_vec", 6, type="float", vlen=1,
               reserve_items=1024)
        fg.connect("fec_c2f2", "fec_vec")


def pdu_section(fg: Flowgraph) -> None:
    fg.tpl("pdu_tags_to_pdu_x", "pdu_tags", 6,
           type="b", start_tag="sync", end_tag="sync", max_pdu_size=1024,
           rate="samp_rate", prepend="[]", cfg_port="False", pub_det="False",
           tail_size=0, eob_alignment=1, eob_offset=0, start_time=0.0,
           boost_time="False")
    fg.tpl("pdu_pdu_lambda", "pdu_lam", 6,
           fn="lambda x: x", metadict="Metadata", key='pmt.intern("key")')
    fg.tpl("blocks_message_debug", "msg_debug", 6,
           en_uvec="True", log_level="info")
    fg.tpl("blocks_tag_debug", "tag_src", 6,
           type="complex", name="源信号标签", filter='""', num_inputs=1,
           vlen=1, display="True")
    fg.connect("ask_corr", "pdu_tags")
    fg.connect("pdu_tags", "pdu_lam", sport="pdus", dport="pdu")
    fg.connect("pdu_lam", "msg_debug", sport="pdu", dport="print")
    fg.connect("file_source", "tag_src")


def extra_files_section(fg: Flowgraph) -> None:
    fg.tpl("blocks_file_sink", "file_iq", 7,
           file="out_dir + '/lab_filtered.cfile'", type="complex", vlen=1,
           unbuffered="False", append="False")
    fg.tpl("blocks_vector_sink_x", "vec_iq", 7, type="complex", vlen=1,
           reserve_items=1024)
    fg.connect("lpf_rx", "file_iq")
    fg.connect("lpf_rx", "vec_iq")


def observation_section(fg: Flowgraph) -> None:
    fg.tpl("blocks_complex_to_mag", "mag_rx", 7, vlen=1)
    fg.connect("lpf_rx", "mag_rx")
    if fg.gui:
        fg.tpl("qtgui_time_sink_x", "time_rx", 7,
               type="complex", name="原始 IQ", ylabel="Amplitude", yunit='""',
               size=1024, srate="samp_rate", grid="True", autoscale="False",
               ymin=-1.5, ymax=1.5, nconnections=1, update_time=0.1,
               entags="True", gui_hint="5,0,1,2")
        fg.tpl("qtgui_freq_sink_x", "freq_rx", 7,
               type="complex", name="频谱", fftsize=1024, freqhalf="True",
               wintype="window.WIN_BLACKMAN_hARRIS", norm_window="False",
               fc=0, bw="samp_rate", grid="True", autoscale="False",
               average="True", ymin=-140, ymax=10, label="Relative Gain",
               units="dB", nconnections=1, update_time=0.1,
               gui_hint="5,2,1,2")
        fg.tpl("qtgui_waterfall_sink_x", "waterfall_rx", 7,
               type="complex", name="瀑布图", fftsize=1024, freqhalf="True",
               wintype="window.WIN_BLACKMAN_hARRIS", fc=0, bw="samp_rate",
               int_min=-120, int_max=0, grid="True", nconnections=1,
               update_time=0.1, gui_hint="6,0,1,2")
        fg.tpl("qtgui_const_sink_x", "const_rx", 7,
               type="complex", name="接收星座", size=1024, grid="True",
               autoscale="True", ymin=-2, ymax=2, xmin=-2, xmax=2,
               nconnections=1, update_time=0.1, gui_hint="6,2,1,1")
        fg.tpl("qtgui_time_raster_sink_x", "raster_rx", 7,
               type="float", name="时间栅格", samp_rate="samp_rate",
               nrows=256, ncols=256, grid="True", zmin=0, zmax=1,
               mult="[]", offset="[]", nconnections=1, update_time=0.1,
               gui_hint="7,0,1,2")
        fg.tpl("qtgui_histogram_sink_x", "hist_rx", 7,
               type="float", name="幅度分布", size=1024, bins=100,
               grid="True", autoscale="True", accum="False", xmin=-1, xmax=1,
               nconnections=1, update_time=0.1, gui_hint="7,2,1,2")
        fg.tpl("qtgui_eye_sink_x", "eye_rx", 7,
               type="float", ylabel="Amplitude", yunit='""', size=1024,
               samp_per_symbol="sps", srate="samp_rate", grid="True",
               autoscale="False", ymin=-1, ymax=1, nconnections=1,
               update_time=0.1, entags="True", gui_hint="8,0,1,2")
        fg.tpl("qtgui_number_sink", "number_power", 7,
               name="瞬时幅度", type="float", autoscale="True", avg=0.0,
               graph_type="Number", nconnections=1, min=0, max=2,
               update_time=0.1, gui_hint="8,2,1,1")
        fg.connect("lpf_rx", "time_rx")
        fg.connect("lpf_rx", "freq_rx")
        fg.connect("lpf_rx", "waterfall_rx")
        fg.connect("lpf_rx", "const_rx")
        fg.connect("mag_rx", "raster_rx")
        fg.connect("mag_rx", "hist_rx")
        fg.connect("mag_rx", "eye_rx")
        fg.connect("mag_rx", "number_power")
    else:
        fg.tpl("blocks_file_sink", "mag_file", 7,
               file="out_dir + '/lab_mag.f32'", type="float", vlen=1,
               unbuffered="False", append="False")
        fg.tpl("blocks_probe_signal_x", "probe_mag", 7, type="float")
        fg.tpl("analog_probe_avg_mag_sqrd_x", "probe_avg", 7,
               type="float", threshold=0, alpha=0.1)
        fg.tpl("blocks_tag_debug", "tag_lpf", 7,
               type="complex", name="滤波后标签", filter='""', num_inputs=1,
               vlen=1, display="True")
        fg.connect("mag_rx", "mag_file")
        fg.connect("mag_rx", "probe_mag")
        fg.connect("lpf_rx", "probe_avg")
        fg.connect("lpf_rx", "tag_lpf")


def build(gui: bool, out_name: str) -> dict:
    title = ("数字接收系统 · 全功能实验平台" if gui
             else "数字接收系统 · 全功能实验平台 (headless)")
    fg = Flowgraph(gui, out_name, title)
    base_variables(fg)
    source_section(fg)
    gui_ranges(fg)
    ask_section(fg)
    fsk_section(fg)
    bpsk_section(fg)
    qpsk_section(fg)
    fec_section(fg)
    pdu_section(fg)
    observation_section(fg)
    extra_files_section(fg)
    return fg.to_dict()


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for gui, name in ((True, "rx_digital_receiver.grc"),
                      (False, "rx_digital_receiver_headless.grc")):
        data = build(gui, name)
        path = OUT / name
        path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
                        encoding="utf-8")
        print(f"wrote {path}  ({len(data['blocks'])} blocks, "
              f"{len(data['connections'])} connections)")


if __name__ == "__main__":
    main()
