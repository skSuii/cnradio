#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: 数字接收系统 · 全功能实验平台
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from PyQt5 import QtCore
from gnuradio import analog
import math
from gnuradio import blocks
import pmt
from gnuradio import blocks, gr
from gnuradio import channels
from gnuradio.filter import firdes
from gnuradio import digital
from gnuradio import filter
from gnuradio import fec
from gnuradio import gr
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import pdu
import pmt, numpy as np
import rx_digital_receiver_receiver as receiver  # embedded python block
import sip
import threading



class rx_digital_receiver(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "数字接收系统 · 全功能实验平台", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("数字接收系统 · 全功能实验平台")
        qtgui.util.check_set_qss()
        try:
            self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
        except BaseException as exc:
            print(f"Qt GUI: Could not set Icon: {str(exc)}", file=sys.stderr)
        self.top_scroll_layout = Qt.QVBoxLayout()
        self.setLayout(self.top_scroll_layout)
        self.top_scroll = Qt.QScrollArea()
        self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
        self.top_scroll_layout.addWidget(self.top_scroll)
        self.top_scroll.setWidgetResizable(True)
        self.top_widget = Qt.QWidget()
        self.top_scroll.setWidget(self.top_widget)
        self.top_layout = Qt.QVBoxLayout(self.top_widget)
        self.top_grid_layout = Qt.QGridLayout()
        self.top_layout.addLayout(self.top_grid_layout)

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "rx_digital_receiver")

        try:
            geometry = self.settings.value("geometry")
            if geometry:
                self.restoreGeometry(geometry)
        except BaseException as exc:
            print(f"Qt GUI: Could not restore geometry: {str(exc)}", file=sys.stderr)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.tone_amp = tone_amp = 0.03
        self.samp_rate = samp_rate = 1000000
        self.rf_gain = rf_gain = 1.0
        self.out_dir = out_dir = 'out_grc'
        self.noise_amp = noise_amp = 0.01
        self.lpf_trans = lpf_trans = 100e3
        self.lpf_cutoff = lpf_cutoff = 250e3
        self.fsk_dev = fsk_dev = 25e3
        self.truth_file = truth_file = 'sim/sim_truth.json'
        self.tone_slider = tone_slider = tone_amp
        self.tone3_freq = tone3_freq = 310e3
        self.tone2_freq = tone2_freq = -210e3
        self.tone1_freq = tone1_freq = 120e3
        self.sync_bw = sync_bw = 0.045
        self.sps = sps = 8
        self.sig_file = sig_file = 'sim/sim_signal.cfile'
        self.noise_slider = noise_slider = noise_amp
        self.lpf_taps = lpf_taps = firdes.low_pass(1.0, samp_rate, lpf_cutoff, lpf_trans)
        self.gain_slider = gain_slider = rf_gain
        self.fsk_gain = fsk_gain = samp_rate/(2*3.141592653589793*fsk_dev)
        self.costas_bw = costas_bw = 6.28/100.0
        self.constellation_qpsk = constellation_qpsk = digital.constellation_qpsk()
        self.constellation_bpsk = constellation_bpsk = digital.constellation_bpsk()
        self.chan_taps = chan_taps = [1.0 + 0.0j, 0.15 - 0.05j, -0.05 + 0.02j]
        self.chan_noise = chan_noise = 0.002
        self.chan_eps = chan_eps = 1.0
        self.chan_cfo = chan_cfo = 0.0
        self.bit_file_qpsk = bit_file_qpsk = out_dir + '/qpsk_bits.bin'
        self.bit_file_fsk = bit_file_fsk = out_dir + '/fsk_bits.bin'
        self.bit_file_bpsk = bit_file_bpsk = out_dir + '/bpsk_bits.bin'
        self.bit_file_ask = bit_file_ask = out_dir + '/ask_bits.bin'
        self.access_code = access_code = '10101010101010101010101010101010'

        ##################################################
        # Blocks
        ##################################################

        self._gain_slider_range = qtgui.Range(0, 2, 0.01, rf_gain, 200)
        self._gain_slider_win = qtgui.RangeWidget(self._gain_slider_range, self.set_gain_slider, "RF 增益", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._gain_slider_win)
        self.waterfall_rx = qtgui.waterfall_sink_c(
            1024, #size
            window.WIN_BLACKMAN_hARRIS, #wintype
            0, #fc
            samp_rate, #bw
            '瀑布图', #name
            1, #number of inputs
            None # parent
        )
        self.waterfall_rx.set_update_time(0.1)
        self.waterfall_rx.enable_grid(True)
        self.waterfall_rx.enable_axis_labels(True)



        labels = ['', '', '', '', '',
                  '', '', '', '', '']
        colors = [0, 0, 0, 0, 0,
                  0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
                  1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.waterfall_rx.set_line_label(i, "Data {0}".format(i))
            else:
                self.waterfall_rx.set_line_label(i, labels[i])
            self.waterfall_rx.set_color_map(i, colors[i])
            self.waterfall_rx.set_line_alpha(i, alphas[i])

        self.waterfall_rx.set_intensity_range(-120, 0)

        self._waterfall_rx_win = sip.wrapinstance(self.waterfall_rx.qwidget(), Qt.QWidget)

        self.top_grid_layout.addWidget(self._waterfall_rx_win, 6, 0, 1, 2)
        for r in range(6, 7):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.vec_iq = blocks.vector_sink_c(1, 1024)
        self._tone_slider_range = qtgui.Range(0, 0.2, 0.001, tone_amp, 200)
        self._tone_slider_win = qtgui.RangeWidget(self._tone_slider_range, self.set_tone_slider, "干扰幅度", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._tone_slider_win)
        self.tone3 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, tone3_freq, tone_amp, 0, 0)
        self.tone2 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, tone2_freq, tone_amp, 0, 0)
        self.tone1 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, tone1_freq, tone_amp, 0, 0)
        self.time_rx = qtgui.time_sink_c(
            1024, #size
            samp_rate, #samp_rate
            '原始 IQ', #name
            1, #number of inputs
            None # parent
        )
        self.time_rx.set_update_time(0.1)
        self.time_rx.set_y_axis(-1.5, 1.5)

        self.time_rx.set_y_label('Amplitude', "")

        self.time_rx.enable_tags(True)
        self.time_rx.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.time_rx.enable_autoscale(False)
        self.time_rx.enable_grid(True)
        self.time_rx.enable_axis_labels(True)
        self.time_rx.enable_control_panel(False)
        self.time_rx.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(2):
            if len(labels[i]) == 0:
                if (i % 2 == 0):
                    self.time_rx.set_line_label(i, "Re{{Data {0}}}".format(i/2))
                else:
                    self.time_rx.set_line_label(i, "Im{{Data {0}}}".format(i/2))
            else:
                self.time_rx.set_line_label(i, labels[i])
            self.time_rx.set_line_width(i, widths[i])
            self.time_rx.set_line_color(i, colors[i])
            self.time_rx.set_line_style(i, styles[i])
            self.time_rx.set_line_marker(i, markers[i])
            self.time_rx.set_line_alpha(i, alphas[i])

        self._time_rx_win = sip.wrapinstance(self.time_rx.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._time_rx_win, 5, 0, 1, 2)
        for r in range(5, 6):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.throttle = blocks.throttle( gr.sizeof_gr_complex*1, samp_rate, True, 0 if "auto" == "auto" else max( int(float(0.1) * samp_rate) if "auto" == "time" else int(0.1), 1) )
        self.tag_src = blocks.tag_debug(gr.sizeof_gr_complex*1, '源信号标签', "")
        self.tag_src.set_display(True)
        self.receiver = receiver.blk(fs=samp_rate, sig_file=sig_file, truth_file=truth_file, out_dir=out_dir)
        self.receiver.set_block_alias("数字接收机")
        self.raster_rx = qtgui.time_raster_sink_f(
            samp_rate,
            256,
            256,
            [],
            [],
            '时间栅格',
            1,
            None
        )

        self.raster_rx.set_update_time(0.1)
        self.raster_rx.set_intensity_range(0, 1)
        self.raster_rx.enable_grid(True)
        self.raster_rx.enable_axis_labels(True)
        self.raster_rx.set_x_label("")
        self.raster_rx.set_x_range(0.0, 0.0)
        self.raster_rx.set_y_label("")
        self.raster_rx.set_y_range(0.0, 0.0)

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        colors = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.raster_rx.set_line_label(i, "Data {0}".format(i))
            else:
                self.raster_rx.set_line_label(i, labels[i])
            self.raster_rx.set_color_map(i, colors[i])
            self.raster_rx.set_line_alpha(i, alphas[i])

        self._raster_rx_win = sip.wrapinstance(self.raster_rx.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._raster_rx_win, 7, 0, 1, 2)
        for r in range(7, 8):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.qpsk_unpack = blocks.unpack_k_bits_bb(2)
        self.qpsk_time = qtgui.time_sink_c(
            1024, #size
            samp_rate, #samp_rate
            'QPSK 定时恢复', #name
            1, #number of inputs
            None # parent
        )
        self.qpsk_time.set_update_time(0.1)
        self.qpsk_time.set_y_axis(-2, 2)

        self.qpsk_time.set_y_label('Amplitude', "")

        self.qpsk_time.enable_tags(True)
        self.qpsk_time.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.qpsk_time.enable_autoscale(True)
        self.qpsk_time.enable_grid(True)
        self.qpsk_time.enable_axis_labels(True)
        self.qpsk_time.enable_control_panel(False)
        self.qpsk_time.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(2):
            if len(labels[i]) == 0:
                if (i % 2 == 0):
                    self.qpsk_time.set_line_label(i, "Re{{Data {0}}}".format(i/2))
                else:
                    self.qpsk_time.set_line_label(i, "Im{{Data {0}}}".format(i/2))
            else:
                self.qpsk_time.set_line_label(i, labels[i])
            self.qpsk_time.set_line_width(i, widths[i])
            self.qpsk_time.set_line_color(i, colors[i])
            self.qpsk_time.set_line_style(i, styles[i])
            self.qpsk_time.set_line_marker(i, markers[i])
            self.qpsk_time.set_line_alpha(i, alphas[i])

        self._qpsk_time_win = sip.wrapinstance(self.qpsk_time.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qpsk_time_win, 3, 1, 1, 2)
        for r in range(3, 4):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(1, 3):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.qpsk_sync = digital.symbol_sync_cc(
            digital.TED_MUELLER_AND_MULLER,
            sps,
            sync_bw,
            1.0,
            1.0,
            1.5,
            1,
            constellation_qpsk.base(),
            digital.IR_MMSE_8TAP,
            32,
            [])
        self.qpsk_pack = blocks.pack_k_bits_bb(8)
        self.qpsk_file = blocks.file_sink(gr.sizeof_char*1, bit_file_qpsk, False)
        self.qpsk_file.set_unbuffered(False)
        self.qpsk_diff = digital.diff_decoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.qpsk_dec = digital.constellation_decoder_cb(constellation_qpsk)
        self.qpsk_costas = digital.costas_loop_cc(costas_bw, 4, False)
        self.qpsk_corr = digital.correlate_access_code_tag_bb(access_code, 0, 'sync')
        self.qpsk_const = qtgui.const_sink_c(
            1024, #size
            'QPSK 星座', #name
            1, #number of inputs
            None # parent
        )
        self.qpsk_const.set_update_time(0.1)
        self.qpsk_const.set_y_axis((-2), 2)
        self.qpsk_const.set_x_axis((-2), 2)
        self.qpsk_const.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.qpsk_const.enable_autoscale(True)
        self.qpsk_const.enable_grid(True)
        self.qpsk_const.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.qpsk_const.set_line_label(i, "Data {0}".format(i))
            else:
                self.qpsk_const.set_line_label(i, labels[i])
            self.qpsk_const.set_line_width(i, widths[i])
            self.qpsk_const.set_line_color(i, colors[i])
            self.qpsk_const.set_line_style(i, styles[i])
            self.qpsk_const.set_line_marker(i, markers[i])
            self.qpsk_const.set_line_alpha(i, alphas[i])

        self._qpsk_const_win = sip.wrapinstance(self.qpsk_const.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qpsk_const_win, 3, 0, 1, 1)
        for r in range(3, 4):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 1):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.pdu_tags = pdu.tags_to_pdu_b(pmt.intern('sync'), pmt.intern('sync'), 1024, samp_rate, [], False, 0, 0.0)
        self.pdu_tags.set_eob_parameters(1, 0)
        self.pdu_tags.enable_time_debug(False)
        self.pdu_lam = pdu.pdu_lambda(lambda x: x, "META", pmt.intern("key"))
        self.number_power = qtgui.number_sink(
            gr.sizeof_float,
            0.0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.number_power.set_update_time(0.1)
        self.number_power.set_title('瞬时幅度')

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.number_power.set_min(i, 0)
            self.number_power.set_max(i, 2)
            self.number_power.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.number_power.set_label(i, "Data {0}".format(i))
            else:
                self.number_power.set_label(i, labels[i])
            self.number_power.set_unit(i, units[i])
            self.number_power.set_factor(i, factor[i])

        self.number_power.enable_autoscale(True)
        self._number_power_win = sip.wrapinstance(self.number_power.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._number_power_win, 8, 2, 1, 1)
        for r in range(8, 9):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 3):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.noise_src = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, 42)
        self._noise_slider_range = qtgui.Range(0, 0.2, 0.001, noise_amp, 200)
        self._noise_slider_win = qtgui.RangeWidget(self._noise_slider_range, self.set_noise_slider, "噪声幅度", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._noise_slider_win)
        self.msg_debug = blocks.message_debug(True, gr.log_levels.info)
        self.mag_rx = blocks.complex_to_mag(1)
        self.lpf_rx = filter.fir_filter_ccf(1, lpf_taps)
        self.lpf_rx.declare_sample_delay(0)
        self.hist_rx = qtgui.histogram_sink_f(
            1024,
            100,
            (-1),
            1,
            '幅度分布',
            1,
            None # parent
        )

        self.hist_rx.set_update_time(0.1)
        self.hist_rx.enable_autoscale(True)
        self.hist_rx.enable_accumulate(False)
        self.hist_rx.enable_grid(True)
        self.hist_rx.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers= [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.hist_rx.set_line_label(i, "Data {0}".format(i))
            else:
                self.hist_rx.set_line_label(i, labels[i])
            self.hist_rx.set_line_width(i, widths[i])
            self.hist_rx.set_line_color(i, colors[i])
            self.hist_rx.set_line_style(i, styles[i])
            self.hist_rx.set_line_marker(i, markers[i])
            self.hist_rx.set_line_alpha(i, alphas[i])

        self._hist_rx_win = sip.wrapinstance(self.hist_rx.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._hist_rx_win, 7, 2, 1, 2)
        for r in range(7, 8):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 4):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.gain_rx = blocks.multiply_const_cc(gain_slider)
        self.fsk_time = qtgui.time_sink_f(
            1024, #size
            samp_rate, #samp_rate
            'FSK 鉴频输出', #name
            1, #number of inputs
            None # parent
        )
        self.fsk_time.set_update_time(0.1)
        self.fsk_time.set_y_axis(-1, 1)

        self.fsk_time.set_y_label('Amplitude', "")

        self.fsk_time.enable_tags(True)
        self.fsk_time.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.fsk_time.enable_autoscale(True)
        self.fsk_time.enable_grid(True)
        self.fsk_time.enable_axis_labels(True)
        self.fsk_time.enable_control_panel(False)
        self.fsk_time.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.fsk_time.set_line_label(i, "Data {0}".format(i))
            else:
                self.fsk_time.set_line_label(i, labels[i])
            self.fsk_time.set_line_width(i, widths[i])
            self.fsk_time.set_line_color(i, colors[i])
            self.fsk_time.set_line_style(i, styles[i])
            self.fsk_time.set_line_marker(i, markers[i])
            self.fsk_time.set_line_alpha(i, alphas[i])

        self._fsk_time_win = sip.wrapinstance(self.fsk_time.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._fsk_time_win, 1, 0, 1, 2)
        for r in range(1, 2):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.fsk_sync = digital.symbol_sync_ff(
            digital.TED_MUELLER_AND_MULLER,
            sps,
            sync_bw,
            1.0,
            1.0,
            1.5,
            1,
            constellation_bpsk.base(),
            digital.IR_MMSE_8TAP,
            32,
            [])
        self.fsk_slicer2 = digital.binary_slicer_fb()
        self.fsk_slicer = digital.binary_slicer_fb()
        self.fsk_pack = blocks.pack_k_bits_bb(8)
        self.fsk_number = qtgui.number_sink(
            gr.sizeof_float,
            0.0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.fsk_number.set_update_time(0.1)
        self.fsk_number.set_title('FSK 软符号')

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.fsk_number.set_min(i, -2)
            self.fsk_number.set_max(i, 2)
            self.fsk_number.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.fsk_number.set_label(i, "Data {0}".format(i))
            else:
                self.fsk_number.set_label(i, labels[i])
            self.fsk_number.set_unit(i, units[i])
            self.fsk_number.set_factor(i, factor[i])

        self.fsk_number.enable_autoscale(True)
        self._fsk_number_win = sip.wrapinstance(self.fsk_number.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._fsk_number_win, 1, 2, 1, 1)
        for r in range(1, 2):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 3):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.fsk_lpf = filter.fir_filter_fff(1, firdes.low_pass(1.0, samp_rate, 80e3, 30e3))
        self.fsk_lpf.declare_sample_delay(0)
        self.fsk_file = blocks.file_sink(gr.sizeof_char*1, bit_file_fsk, False)
        self.fsk_file.set_unbuffered(False)
        self.fsk_demod = analog.quadrature_demod_cf(fsk_gain)
        self.fsk_corr = digital.correlate_access_code_tag_bb(access_code, 0, 'sync')
        self.fsk_b2f = blocks.char_to_float(1, 1.0)
        self.fsk_agc = analog.agc_ff(0.0001, 1.0, 1.0, 65536)
        self.freq_rx = qtgui.freq_sink_c(
            1024, #size
            window.WIN_BLACKMAN_hARRIS, #wintype
            0, #fc
            samp_rate, #bw
            '频谱', #name
            1,
            None # parent
        )
        self.freq_rx.set_update_time(0.1)
        self.freq_rx.set_y_axis((-140), 10)
        self.freq_rx.set_y_label('Relative Gain', 'dB')
        self.freq_rx.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
        self.freq_rx.enable_autoscale(False)
        self.freq_rx.enable_grid(True)
        self.freq_rx.set_fft_average(1.0)
        self.freq_rx.enable_axis_labels(True)
        self.freq_rx.enable_control_panel(False)
        self.freq_rx.set_fft_window_normalized(False)



        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.freq_rx.set_line_label(i, "Data {0}".format(i))
            else:
                self.freq_rx.set_line_label(i, labels[i])
            self.freq_rx.set_line_width(i, widths[i])
            self.freq_rx.set_line_color(i, colors[i])
            self.freq_rx.set_line_alpha(i, alphas[i])

        self._freq_rx_win = sip.wrapinstance(self.freq_rx.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._freq_rx_win, 5, 2, 1, 2)
        for r in range(5, 6):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 4):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.file_source = blocks.file_source(gr.sizeof_gr_complex*1, sig_file, True, 0, 0)
        self.file_source.set_begin_tag(pmt.PMT_NIL)
        self.file_iq = blocks.file_sink(gr.sizeof_gr_complex*1, out_dir + '/lab_filtered.cfile', False)
        self.file_iq.set_unbuffered(False)
        self.fec_time = qtgui.time_sink_f(
            1024, #size
            samp_rate, #samp_rate
            'FEC 译码输出', #name
            1, #number of inputs
            None # parent
        )
        self.fec_time.set_update_time(0.1)
        self.fec_time.set_y_axis(-1, 2)

        self.fec_time.set_y_label('Bit', "")

        self.fec_time.enable_tags(True)
        self.fec_time.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.fec_time.enable_autoscale(True)
        self.fec_time.enable_grid(True)
        self.fec_time.enable_axis_labels(True)
        self.fec_time.enable_control_panel(False)
        self.fec_time.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.fec_time.set_line_label(i, "Data {0}".format(i))
            else:
                self.fec_time.set_line_label(i, labels[i])
            self.fec_time.set_line_width(i, widths[i])
            self.fec_time.set_line_color(i, colors[i])
            self.fec_time.set_line_style(i, styles[i])
            self.fec_time.set_line_marker(i, markers[i])
            self.fec_time.set_line_alpha(i, alphas[i])

        self._fec_time_win = sip.wrapinstance(self.fec_time.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._fec_time_win, 4, 0, 1, 2)
        for r in range(4, 5):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.fec_ref_file = blocks.file_sink(gr.sizeof_char*1, out_dir + '/fec_reference.bin', False)
        self.fec_ref_file.set_unbuffered(False)
        self.fec_enc = fec.encode_ccsds_27_bb()
        self.fec_dec_file = blocks.file_sink(gr.sizeof_char*1, out_dir + '/fec_decoded.bin', False)
        self.fec_dec_file.set_unbuffered(False)
        self.fec_dec = fec.decode_ccsds_27_fb()
        self.fec_data = blocks.vector_source_b([1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0], False, 1, [])
        self.fec_c2f2 = blocks.char_to_float(1, 1.0)
        self.fec_c2f = blocks.char_to_float(1, 1.0)
        self.eye_rx = qtgui.eye_sink_f(
            1024, #size
            samp_rate, #samp_rate
            1, #number of inputs
            None
        )
        self.eye_rx.set_update_time(0.1)
        self.eye_rx.set_samp_per_symbol(sps)
        self.eye_rx.set_y_axis(-1, 1)

        self.eye_rx.set_y_label('Amplitude', "")

        self.eye_rx.enable_tags(True)
        self.eye_rx.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.eye_rx.enable_autoscale(False)
        self.eye_rx.enable_grid(True)
        self.eye_rx.enable_axis_labels(True)
        self.eye_rx.enable_control_panel(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'blue', 'blue', 'blue', 'blue',
            'blue', 'blue', 'blue', 'blue', 'blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.eye_rx.set_line_label(i, "Eye[Data {0}]".format(i))
            else:
                self.eye_rx.set_line_label(i, labels[i])
            self.eye_rx.set_line_width(i, widths[i])
            self.eye_rx.set_line_color(i, colors[i])
            self.eye_rx.set_line_style(i, styles[i])
            self.eye_rx.set_line_marker(i, markers[i])
            self.eye_rx.set_line_alpha(i, alphas[i])

        self._eye_rx_win = sip.wrapinstance(self.eye_rx.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._eye_rx_win, 8, 0, 1, 2)
        for r in range(8, 9):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.const_rx = qtgui.const_sink_c(
            1024, #size
            '接收星座', #name
            1, #number of inputs
            None # parent
        )
        self.const_rx.set_update_time(0.1)
        self.const_rx.set_y_axis((-2), 2)
        self.const_rx.set_x_axis((-2), 2)
        self.const_rx.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.const_rx.enable_autoscale(True)
        self.const_rx.enable_grid(True)
        self.const_rx.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.const_rx.set_line_label(i, "Data {0}".format(i))
            else:
                self.const_rx.set_line_label(i, labels[i])
            self.const_rx.set_line_width(i, widths[i])
            self.const_rx.set_line_color(i, colors[i])
            self.const_rx.set_line_style(i, styles[i])
            self.const_rx.set_line_marker(i, markers[i])
            self.const_rx.set_line_alpha(i, alphas[i])

        self._const_rx_win = sip.wrapinstance(self.const_rx.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._const_rx_win, 6, 2, 1, 1)
        for r in range(6, 7):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 3):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.channel = channels.channel_model(
            noise_voltage=chan_noise,
            frequency_offset=chan_cfo,
            epsilon=chan_eps,
            taps=chan_taps,
            noise_seed=7,
            block_tags=False)
        self.bpsk_time = qtgui.time_sink_c(
            1024, #size
            samp_rate, #samp_rate
            'BPSK 定时恢复', #name
            1, #number of inputs
            None # parent
        )
        self.bpsk_time.set_update_time(0.1)
        self.bpsk_time.set_y_axis(-2, 2)

        self.bpsk_time.set_y_label('Amplitude', "")

        self.bpsk_time.enable_tags(True)
        self.bpsk_time.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.bpsk_time.enable_autoscale(True)
        self.bpsk_time.enable_grid(True)
        self.bpsk_time.enable_axis_labels(True)
        self.bpsk_time.enable_control_panel(False)
        self.bpsk_time.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(2):
            if len(labels[i]) == 0:
                if (i % 2 == 0):
                    self.bpsk_time.set_line_label(i, "Re{{Data {0}}}".format(i/2))
                else:
                    self.bpsk_time.set_line_label(i, "Im{{Data {0}}}".format(i/2))
            else:
                self.bpsk_time.set_line_label(i, labels[i])
            self.bpsk_time.set_line_width(i, widths[i])
            self.bpsk_time.set_line_color(i, colors[i])
            self.bpsk_time.set_line_style(i, styles[i])
            self.bpsk_time.set_line_marker(i, markers[i])
            self.bpsk_time.set_line_alpha(i, alphas[i])

        self._bpsk_time_win = sip.wrapinstance(self.bpsk_time.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._bpsk_time_win, 2, 1, 1, 2)
        for r in range(2, 3):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(1, 3):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.bpsk_sync = digital.symbol_sync_cc(
            digital.TED_MUELLER_AND_MULLER,
            sps,
            sync_bw,
            1.0,
            1.0,
            1.5,
            1,
            constellation_bpsk.base(),
            digital.IR_MMSE_8TAP,
            32,
            [])
        self.bpsk_pack = blocks.pack_k_bits_bb(8)
        self.bpsk_file = blocks.file_sink(gr.sizeof_char*1, bit_file_bpsk, False)
        self.bpsk_file.set_unbuffered(False)
        self.bpsk_diff = digital.diff_decoder_bb(2, digital.DIFF_DIFFERENTIAL)
        self.bpsk_dec = digital.constellation_decoder_cb(constellation_bpsk)
        self.bpsk_costas = digital.costas_loop_cc(costas_bw, 2, False)
        self.bpsk_corr = digital.correlate_access_code_tag_bb(access_code, 0, 'sync')
        self.bpsk_const = qtgui.const_sink_c(
            1024, #size
            'BPSK 星座', #name
            1, #number of inputs
            None # parent
        )
        self.bpsk_const.set_update_time(0.1)
        self.bpsk_const.set_y_axis((-2), 2)
        self.bpsk_const.set_x_axis((-2), 2)
        self.bpsk_const.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.bpsk_const.enable_autoscale(True)
        self.bpsk_const.enable_grid(True)
        self.bpsk_const.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.bpsk_const.set_line_label(i, "Data {0}".format(i))
            else:
                self.bpsk_const.set_line_label(i, labels[i])
            self.bpsk_const.set_line_width(i, widths[i])
            self.bpsk_const.set_line_color(i, colors[i])
            self.bpsk_const.set_line_style(i, styles[i])
            self.bpsk_const.set_line_marker(i, markers[i])
            self.bpsk_const.set_line_alpha(i, alphas[i])

        self._bpsk_const_win = sip.wrapinstance(self.bpsk_const.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._bpsk_const_win, 2, 0, 1, 1)
        for r in range(2, 3):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 1):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.ask_time = qtgui.time_sink_f(
            1024, #size
            samp_rate, #samp_rate
            'ASK 包络', #name
            1, #number of inputs
            None # parent
        )
        self.ask_time.set_update_time(0.1)
        self.ask_time.set_y_axis(-1, 1)

        self.ask_time.set_y_label('Amplitude', "")

        self.ask_time.enable_tags(True)
        self.ask_time.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.ask_time.enable_autoscale(False)
        self.ask_time.enable_grid(True)
        self.ask_time.enable_axis_labels(True)
        self.ask_time.enable_control_panel(False)
        self.ask_time.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.ask_time.set_line_label(i, "Data {0}".format(i))
            else:
                self.ask_time.set_line_label(i, labels[i])
            self.ask_time.set_line_width(i, widths[i])
            self.ask_time.set_line_color(i, colors[i])
            self.ask_time.set_line_style(i, styles[i])
            self.ask_time.set_line_marker(i, markers[i])
            self.ask_time.set_line_alpha(i, alphas[i])

        self._ask_time_win = sip.wrapinstance(self.ask_time.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._ask_time_win, 0, 0, 1, 2)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.ask_sync = digital.symbol_sync_ff(
            digital.TED_MUELLER_AND_MULLER,
            sps,
            sync_bw,
            1.0,
            1.0,
            1.5,
            1,
            constellation_bpsk.base(),
            digital.IR_MMSE_8TAP,
            32,
            [])
        self.ask_slicer2 = digital.binary_slicer_fb()
        self.ask_slicer = digital.binary_slicer_fb()
        self.ask_pack = blocks.pack_k_bits_bb(8)
        self.ask_number = qtgui.number_sink(
            gr.sizeof_float,
            0.0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.ask_number.set_update_time(0.1)
        self.ask_number.set_title('ASK 软符号')

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.ask_number.set_min(i, -2)
            self.ask_number.set_max(i, 2)
            self.ask_number.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.ask_number.set_label(i, "Data {0}".format(i))
            else:
                self.ask_number.set_label(i, labels[i])
            self.ask_number.set_unit(i, units[i])
            self.ask_number.set_factor(i, factor[i])

        self.ask_number.enable_autoscale(True)
        self._ask_number_win = sip.wrapinstance(self.ask_number.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._ask_number_win, 0, 4, 1, 1)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(4, 5):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.ask_mag = blocks.complex_to_mag(1)
        self.ask_lpf = filter.fir_filter_fff(1, firdes.low_pass(1.0, samp_rate, 60e3, 20e3))
        self.ask_lpf.declare_sample_delay(0)
        self.ask_hist = qtgui.histogram_sink_f(
            1024,
            100,
            (-1),
            1,
            'ASK 幅度直方图',
            1,
            None # parent
        )

        self.ask_hist.set_update_time(0.1)
        self.ask_hist.enable_autoscale(True)
        self.ask_hist.enable_accumulate(False)
        self.ask_hist.enable_grid(True)
        self.ask_hist.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers= [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.ask_hist.set_line_label(i, "Data {0}".format(i))
            else:
                self.ask_hist.set_line_label(i, labels[i])
            self.ask_hist.set_line_width(i, widths[i])
            self.ask_hist.set_line_color(i, colors[i])
            self.ask_hist.set_line_style(i, styles[i])
            self.ask_hist.set_line_marker(i, markers[i])
            self.ask_hist.set_line_alpha(i, alphas[i])

        self._ask_hist_win = sip.wrapinstance(self.ask_hist.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._ask_hist_win, 0, 2, 1, 2)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 4):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.ask_file = blocks.file_sink(gr.sizeof_char*1, bit_file_ask, False)
        self.ask_file.set_unbuffered(False)
        self.ask_corr = digital.correlate_access_code_tag_bb(access_code, 0, 'sync')
        self.ask_b2f = blocks.char_to_float(1, 1.0)
        self.ask_agc = analog.agc_ff(0.0001, 1.0, 1.0, 65536)
        self.agc_rx = analog.agc2_cc(0.1, 0.01, 1.0, 1.0, 65536)
        self.add_tones2 = blocks.add_vcc(1)
        self.add_tones1 = blocks.add_vcc(1)
        self.add_signal = blocks.add_vcc(1)
        self.add_noise = blocks.add_vcc(1)


        ##################################################
        # Connections
        ##################################################
        self.msg_connect((self.pdu_lam, 'pdu'), (self.msg_debug, 'print'))
        self.msg_connect((self.pdu_tags, 'pdus'), (self.pdu_lam, 'pdu'))
        self.connect((self.add_noise, 0), (self.add_signal, 1))
        self.connect((self.add_signal, 0), (self.channel, 0))
        self.connect((self.add_tones1, 0), (self.add_tones2, 0))
        self.connect((self.add_tones2, 0), (self.add_noise, 0))
        self.connect((self.agc_rx, 0), (self.gain_rx, 0))
        self.connect((self.ask_agc, 0), (self.ask_lpf, 0))
        self.connect((self.ask_b2f, 0), (self.ask_sync, 0))
        self.connect((self.ask_corr, 0), (self.ask_pack, 0))
        self.connect((self.ask_corr, 0), (self.pdu_tags, 0))
        self.connect((self.ask_lpf, 0), (self.ask_slicer, 0))
        self.connect((self.ask_mag, 0), (self.ask_agc, 0))
        self.connect((self.ask_mag, 0), (self.ask_hist, 0))
        self.connect((self.ask_mag, 0), (self.ask_time, 0))
        self.connect((self.ask_pack, 0), (self.ask_file, 0))
        self.connect((self.ask_slicer, 0), (self.ask_b2f, 0))
        self.connect((self.ask_slicer2, 0), (self.ask_corr, 0))
        self.connect((self.ask_sync, 0), (self.ask_number, 0))
        self.connect((self.ask_sync, 0), (self.ask_slicer2, 0))
        self.connect((self.bpsk_corr, 0), (self.bpsk_pack, 0))
        self.connect((self.bpsk_costas, 0), (self.bpsk_const, 0))
        self.connect((self.bpsk_costas, 0), (self.bpsk_sync, 0))
        self.connect((self.bpsk_dec, 0), (self.bpsk_diff, 0))
        self.connect((self.bpsk_diff, 0), (self.bpsk_corr, 0))
        self.connect((self.bpsk_pack, 0), (self.bpsk_file, 0))
        self.connect((self.bpsk_sync, 0), (self.bpsk_dec, 0))
        self.connect((self.bpsk_sync, 0), (self.bpsk_time, 0))
        self.connect((self.channel, 0), (self.agc_rx, 0))
        self.connect((self.fec_c2f, 0), (self.fec_dec, 0))
        self.connect((self.fec_c2f2, 0), (self.fec_time, 0))
        self.connect((self.fec_data, 0), (self.fec_enc, 0))
        self.connect((self.fec_data, 0), (self.fec_ref_file, 0))
        self.connect((self.fec_dec, 0), (self.fec_c2f2, 0))
        self.connect((self.fec_dec, 0), (self.fec_dec_file, 0))
        self.connect((self.fec_enc, 0), (self.fec_c2f, 0))
        self.connect((self.file_source, 0), (self.tag_src, 0))
        self.connect((self.file_source, 0), (self.throttle, 0))
        self.connect((self.fsk_agc, 0), (self.fsk_slicer, 0))
        self.connect((self.fsk_b2f, 0), (self.fsk_sync, 0))
        self.connect((self.fsk_corr, 0), (self.fsk_pack, 0))
        self.connect((self.fsk_demod, 0), (self.fsk_lpf, 0))
        self.connect((self.fsk_lpf, 0), (self.fsk_agc, 0))
        self.connect((self.fsk_lpf, 0), (self.fsk_time, 0))
        self.connect((self.fsk_pack, 0), (self.fsk_file, 0))
        self.connect((self.fsk_slicer, 0), (self.fsk_b2f, 0))
        self.connect((self.fsk_slicer2, 0), (self.fsk_corr, 0))
        self.connect((self.fsk_sync, 0), (self.fsk_number, 0))
        self.connect((self.fsk_sync, 0), (self.fsk_slicer2, 0))
        self.connect((self.gain_rx, 0), (self.lpf_rx, 0))
        self.connect((self.lpf_rx, 0), (self.ask_mag, 0))
        self.connect((self.lpf_rx, 0), (self.bpsk_costas, 0))
        self.connect((self.lpf_rx, 0), (self.const_rx, 0))
        self.connect((self.lpf_rx, 0), (self.file_iq, 0))
        self.connect((self.lpf_rx, 0), (self.freq_rx, 0))
        self.connect((self.lpf_rx, 0), (self.fsk_demod, 0))
        self.connect((self.lpf_rx, 0), (self.mag_rx, 0))
        self.connect((self.lpf_rx, 0), (self.qpsk_costas, 0))
        self.connect((self.lpf_rx, 0), (self.time_rx, 0))
        self.connect((self.lpf_rx, 0), (self.vec_iq, 0))
        self.connect((self.lpf_rx, 0), (self.waterfall_rx, 0))
        self.connect((self.mag_rx, 0), (self.eye_rx, 0))
        self.connect((self.mag_rx, 0), (self.hist_rx, 0))
        self.connect((self.mag_rx, 0), (self.number_power, 0))
        self.connect((self.mag_rx, 0), (self.raster_rx, 0))
        self.connect((self.noise_src, 0), (self.add_noise, 1))
        self.connect((self.qpsk_corr, 0), (self.qpsk_pack, 0))
        self.connect((self.qpsk_costas, 0), (self.qpsk_const, 0))
        self.connect((self.qpsk_costas, 0), (self.qpsk_sync, 0))
        self.connect((self.qpsk_dec, 0), (self.qpsk_diff, 0))
        self.connect((self.qpsk_diff, 0), (self.qpsk_unpack, 0))
        self.connect((self.qpsk_pack, 0), (self.qpsk_file, 0))
        self.connect((self.qpsk_sync, 0), (self.qpsk_dec, 0))
        self.connect((self.qpsk_sync, 0), (self.qpsk_time, 0))
        self.connect((self.qpsk_unpack, 0), (self.qpsk_corr, 0))
        self.connect((self.throttle, 0), (self.add_signal, 0))
        self.connect((self.throttle, 0), (self.receiver, 0))
        self.connect((self.tone1, 0), (self.add_tones1, 0))
        self.connect((self.tone2, 0), (self.add_tones1, 1))
        self.connect((self.tone3, 0), (self.add_tones2, 1))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "rx_digital_receiver")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

    def get_tone_amp(self):
        return self.tone_amp

    def set_tone_amp(self, tone_amp):
        self.tone_amp = tone_amp
        self.tone1.set_amplitude(self.tone_amp)
        self.tone2.set_amplitude(self.tone_amp)
        self.tone3.set_amplitude(self.tone_amp)
        self.set_tone_slider(self.tone_amp)

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.set_lpf_taps(firdes.low_pass(1.0, self.samp_rate, self.lpf_cutoff, self.lpf_trans))
        self.set_fsk_gain(self.samp_rate/(2*3.141592653589793*self.fsk_dev))
        self.throttle.set_sample_rate(self.samp_rate)
        self.tone1.set_sampling_freq(self.samp_rate)
        self.tone2.set_sampling_freq(self.samp_rate)
        self.tone3.set_sampling_freq(self.samp_rate)
        self.receiver.fs = self.samp_rate
        self.ask_lpf.set_taps(firdes.low_pass(1.0, self.samp_rate, 60e3, 20e3))
        self.ask_time.set_samp_rate(self.samp_rate)
        self.fsk_lpf.set_taps(firdes.low_pass(1.0, self.samp_rate, 80e3, 30e3))
        self.fsk_time.set_samp_rate(self.samp_rate)
        self.bpsk_time.set_samp_rate(self.samp_rate)
        self.qpsk_time.set_samp_rate(self.samp_rate)
        self.fec_time.set_samp_rate(self.samp_rate)
        self.pdu_tags.set_rate(self.samp_rate)
        self.time_rx.set_samp_rate(self.samp_rate)
        self.freq_rx.set_frequency_range(0, self.samp_rate)
        self.waterfall_rx.set_frequency_range(0, self.samp_rate)
        self.eye_rx.set_samp_rate(self.samp_rate)

    def get_rf_gain(self):
        return self.rf_gain

    def set_rf_gain(self, rf_gain):
        self.rf_gain = rf_gain
        self.set_gain_slider(self.rf_gain)

    def get_out_dir(self):
        return self.out_dir

    def set_out_dir(self, out_dir):
        self.out_dir = out_dir
        self.set_bit_file_ask(self.out_dir + '/ask_bits.bin')
        self.set_bit_file_fsk(self.out_dir + '/fsk_bits.bin')
        self.set_bit_file_bpsk(self.out_dir + '/bpsk_bits.bin')
        self.set_bit_file_qpsk(self.out_dir + '/qpsk_bits.bin')
        self.receiver.out_dir = self.out_dir
        self.fec_dec_file.open(self.out_dir + '/fec_decoded.bin')
        self.fec_ref_file.open(self.out_dir + '/fec_reference.bin')
        self.file_iq.open(self.out_dir + '/lab_filtered.cfile')

    def get_noise_amp(self):
        return self.noise_amp

    def set_noise_amp(self, noise_amp):
        self.noise_amp = noise_amp
        self.noise_src.set_amplitude(self.noise_amp)
        self.set_noise_slider(self.noise_amp)

    def get_lpf_trans(self):
        return self.lpf_trans

    def set_lpf_trans(self, lpf_trans):
        self.lpf_trans = lpf_trans
        self.set_lpf_taps(firdes.low_pass(1.0, self.samp_rate, self.lpf_cutoff, self.lpf_trans))

    def get_lpf_cutoff(self):
        return self.lpf_cutoff

    def set_lpf_cutoff(self, lpf_cutoff):
        self.lpf_cutoff = lpf_cutoff
        self.set_lpf_taps(firdes.low_pass(1.0, self.samp_rate, self.lpf_cutoff, self.lpf_trans))

    def get_fsk_dev(self):
        return self.fsk_dev

    def set_fsk_dev(self, fsk_dev):
        self.fsk_dev = fsk_dev
        self.set_fsk_gain(self.samp_rate/(2*3.141592653589793*self.fsk_dev))

    def get_truth_file(self):
        return self.truth_file

    def set_truth_file(self, truth_file):
        self.truth_file = truth_file
        self.receiver.truth_file = self.truth_file

    def get_tone_slider(self):
        return self.tone_slider

    def set_tone_slider(self, tone_slider):
        self.tone_slider = tone_slider

    def get_tone3_freq(self):
        return self.tone3_freq

    def set_tone3_freq(self, tone3_freq):
        self.tone3_freq = tone3_freq
        self.tone3.set_frequency(self.tone3_freq)

    def get_tone2_freq(self):
        return self.tone2_freq

    def set_tone2_freq(self, tone2_freq):
        self.tone2_freq = tone2_freq
        self.tone2.set_frequency(self.tone2_freq)

    def get_tone1_freq(self):
        return self.tone1_freq

    def set_tone1_freq(self, tone1_freq):
        self.tone1_freq = tone1_freq
        self.tone1.set_frequency(self.tone1_freq)

    def get_sync_bw(self):
        return self.sync_bw

    def set_sync_bw(self, sync_bw):
        self.sync_bw = sync_bw
        self.ask_sync.set_loop_bandwidth(self.sync_bw)
        self.fsk_sync.set_loop_bandwidth(self.sync_bw)
        self.bpsk_sync.set_loop_bandwidth(self.sync_bw)
        self.qpsk_sync.set_loop_bandwidth(self.sync_bw)

    def get_sps(self):
        return self.sps

    def set_sps(self, sps):
        self.sps = sps
        self.ask_sync.set_sps(self.sps)
        self.fsk_sync.set_sps(self.sps)
        self.bpsk_sync.set_sps(self.sps)
        self.qpsk_sync.set_sps(self.sps)
        self.eye_rx.set_samp_per_symbol(self.sps)

    def get_sig_file(self):
        return self.sig_file

    def set_sig_file(self, sig_file):
        self.sig_file = sig_file
        self.file_source.open(self.sig_file, True)
        self.receiver.sig_file = self.sig_file

    def get_noise_slider(self):
        return self.noise_slider

    def set_noise_slider(self, noise_slider):
        self.noise_slider = noise_slider

    def get_lpf_taps(self):
        return self.lpf_taps

    def set_lpf_taps(self, lpf_taps):
        self.lpf_taps = lpf_taps
        self.lpf_rx.set_taps(self.lpf_taps)

    def get_gain_slider(self):
        return self.gain_slider

    def set_gain_slider(self, gain_slider):
        self.gain_slider = gain_slider
        self.gain_rx.set_k(self.gain_slider)

    def get_fsk_gain(self):
        return self.fsk_gain

    def set_fsk_gain(self, fsk_gain):
        self.fsk_gain = fsk_gain
        self.fsk_demod.set_gain(self.fsk_gain)

    def get_costas_bw(self):
        return self.costas_bw

    def set_costas_bw(self, costas_bw):
        self.costas_bw = costas_bw
        self.bpsk_costas.set_loop_bandwidth(self.costas_bw)
        self.qpsk_costas.set_loop_bandwidth(self.costas_bw)

    def get_constellation_qpsk(self):
        return self.constellation_qpsk

    def set_constellation_qpsk(self, constellation_qpsk):
        self.constellation_qpsk = constellation_qpsk
        self.qpsk_dec.set_constellation(self.constellation_qpsk)

    def get_constellation_bpsk(self):
        return self.constellation_bpsk

    def set_constellation_bpsk(self, constellation_bpsk):
        self.constellation_bpsk = constellation_bpsk
        self.bpsk_dec.set_constellation(self.constellation_bpsk)

    def get_chan_taps(self):
        return self.chan_taps

    def set_chan_taps(self, chan_taps):
        self.chan_taps = chan_taps
        self.channel.set_taps(self.chan_taps)

    def get_chan_noise(self):
        return self.chan_noise

    def set_chan_noise(self, chan_noise):
        self.chan_noise = chan_noise
        self.channel.set_noise_voltage(self.chan_noise)

    def get_chan_eps(self):
        return self.chan_eps

    def set_chan_eps(self, chan_eps):
        self.chan_eps = chan_eps
        self.channel.set_timing_offset(self.chan_eps)

    def get_chan_cfo(self):
        return self.chan_cfo

    def set_chan_cfo(self, chan_cfo):
        self.chan_cfo = chan_cfo
        self.channel.set_frequency_offset(self.chan_cfo)

    def get_bit_file_qpsk(self):
        return self.bit_file_qpsk

    def set_bit_file_qpsk(self, bit_file_qpsk):
        self.bit_file_qpsk = bit_file_qpsk
        self.qpsk_file.open(self.bit_file_qpsk)

    def get_bit_file_fsk(self):
        return self.bit_file_fsk

    def set_bit_file_fsk(self, bit_file_fsk):
        self.bit_file_fsk = bit_file_fsk
        self.fsk_file.open(self.bit_file_fsk)

    def get_bit_file_bpsk(self):
        return self.bit_file_bpsk

    def set_bit_file_bpsk(self, bit_file_bpsk):
        self.bit_file_bpsk = bit_file_bpsk
        self.bpsk_file.open(self.bit_file_bpsk)

    def get_bit_file_ask(self):
        return self.bit_file_ask

    def set_bit_file_ask(self, bit_file_ask):
        self.bit_file_ask = bit_file_ask
        self.ask_file.open(self.bit_file_ask)

    def get_access_code(self):
        return self.access_code

    def set_access_code(self, access_code):
        self.access_code = access_code
        self.ask_corr.set_access_code(self.access_code)
        self.fsk_corr.set_access_code(self.access_code)
        self.bpsk_corr.set_access_code(self.access_code)
        self.qpsk_corr.set_access_code(self.access_code)




def main(top_block_cls=rx_digital_receiver, options=None):

    qapp = Qt.QApplication(sys.argv)

    tb = top_block_cls()

    tb.start()
    tb.flowgraph_started.set()

    tb.show()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        Qt.QApplication.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    qapp.exec_()

if __name__ == '__main__':
    main()
