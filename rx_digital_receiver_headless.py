#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: 数字接收系统 · 全功能实验平台 (headless)
# GNU Radio version: 3.10.12.0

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
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import pdu
import pmt, numpy as np
import rx_digital_receiver_headless_receiver as receiver  # embedded python block
import threading




class rx_digital_receiver_headless(gr.top_block):

    def __init__(self):
        gr.top_block.__init__(self, "数字接收系统 · 全功能实验平台 (headless)", catch_exceptions=True)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.samp_rate = samp_rate = 1000000
        self.out_dir = out_dir = 'out_grc_headless'
        self.lpf_trans = lpf_trans = 100e3
        self.lpf_cutoff = lpf_cutoff = 250e3
        self.fsk_dev = fsk_dev = 25e3
        self.truth_file = truth_file = 'sim/sim_truth.json'
        self.tone_amp = tone_amp = 0.03
        self.tone3_freq = tone3_freq = 310e3
        self.tone2_freq = tone2_freq = -210e3
        self.tone1_freq = tone1_freq = 120e3
        self.sync_bw = sync_bw = 0.045
        self.sps = sps = 8
        self.sig_file = sig_file = 'sim/sim_signal.cfile'
        self.rf_gain = rf_gain = 1.0
        self.noise_amp = noise_amp = 0.01
        self.lpf_taps = lpf_taps = firdes.low_pass(1.0, samp_rate, lpf_cutoff, lpf_trans)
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

        self.vec_iq = blocks.vector_sink_c(1, 1024)
        self.tone3 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, tone3_freq, tone_amp, 0, 0)
        self.tone2 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, tone2_freq, tone_amp, 0, 0)
        self.tone1 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, tone1_freq, tone_amp, 0, 0)
        self.throttle = blocks.throttle( gr.sizeof_gr_complex*1, samp_rate, True, 0 if "auto" == "auto" else max( int(float(0.1) * samp_rate) if "auto" == "time" else int(0.1), 1) )
        self.tag_src = blocks.tag_debug(gr.sizeof_gr_complex*1, '源信号标签', "")
        self.tag_src.set_display(True)
        self.tag_lpf = blocks.tag_debug(gr.sizeof_gr_complex*1, '滤波后标签', "")
        self.tag_lpf.set_display(True)
        self.receiver = receiver.blk(fs=samp_rate, sig_file=sig_file, truth_file=truth_file, out_dir=out_dir)
        self.receiver.set_block_alias("数字接收机")
        self.qpsk_vec = blocks.vector_sink_c(1, 1024)
        self.qpsk_unpack = blocks.unpack_k_bits_bb(2)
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
        self.qpsk_sym_file = blocks.file_sink(gr.sizeof_gr_complex*1, out_dir + '/qpsk_symbols.cfile', False)
        self.qpsk_sym_file.set_unbuffered(False)
        self.qpsk_probe = blocks.probe_signal_c()
        self.qpsk_pack = blocks.pack_k_bits_bb(8)
        self.qpsk_file = blocks.file_sink(gr.sizeof_char*1, bit_file_qpsk, False)
        self.qpsk_file.set_unbuffered(False)
        self.qpsk_diff = digital.diff_decoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.qpsk_dec = digital.constellation_decoder_cb(constellation_qpsk)
        self.qpsk_costas = digital.costas_loop_cc(costas_bw, 4, False)
        self.qpsk_corr = digital.correlate_access_code_tag_bb(access_code, 0, 'sync')
        self.probe_mag = blocks.probe_signal_f()
        self.probe_avg = analog.probe_avg_mag_sqrd_c(0, 0.1)
        self.pdu_tags = pdu.tags_to_pdu_b(pmt.intern('sync'), pmt.intern('sync'), 1024, samp_rate, [], False, 0, 0.0)
        self.pdu_tags.set_eob_parameters(1, 0)
        self.pdu_tags.enable_time_debug(False)
        self.pdu_lam = pdu.pdu_lambda(lambda x: x, "META", pmt.intern("key"))
        self.noise_src = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, 42)
        self.msg_debug = blocks.message_debug(True, gr.log_levels.info)
        self.mag_rx = blocks.complex_to_mag(1)
        self.mag_file = blocks.file_sink(gr.sizeof_float*1, out_dir + '/lab_mag.f32', False)
        self.mag_file.set_unbuffered(False)
        self.lpf_rx = filter.fir_filter_ccf(1, lpf_taps)
        self.lpf_rx.declare_sample_delay(0)
        self.gain_rx = blocks.multiply_const_cc(rf_gain)
        self.fsk_vec = blocks.vector_sink_f(1, 1024)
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
        self.fsk_probe = blocks.probe_signal_f()
        self.fsk_pack = blocks.pack_k_bits_bb(8)
        self.fsk_lpf = filter.fir_filter_fff(1, firdes.low_pass(1.0, samp_rate, 80e3, 30e3))
        self.fsk_lpf.declare_sample_delay(0)
        self.fsk_file = blocks.file_sink(gr.sizeof_char*1, bit_file_fsk, False)
        self.fsk_file.set_unbuffered(False)
        self.fsk_disc_file = blocks.file_sink(gr.sizeof_float*1, out_dir + '/fsk_disc.f32', False)
        self.fsk_disc_file.set_unbuffered(False)
        self.fsk_demod = analog.quadrature_demod_cf(fsk_gain)
        self.fsk_corr = digital.correlate_access_code_tag_bb(access_code, 0, 'sync')
        self.fsk_b2f = blocks.char_to_float(1, 1.0)
        self.fsk_agc = analog.agc_ff(0.0001, 1.0, 1.0, 65536)
        self.file_source = blocks.file_source(gr.sizeof_gr_complex*1, sig_file, False, 0, 0)
        self.file_source.set_begin_tag(pmt.PMT_NIL)
        self.file_iq = blocks.file_sink(gr.sizeof_gr_complex*1, out_dir + '/lab_filtered.cfile', False)
        self.file_iq.set_unbuffered(False)
        self.fec_vec = blocks.vector_sink_f(1, 1024)
        self.fec_ref_file = blocks.file_sink(gr.sizeof_char*1, out_dir + '/fec_reference.bin', False)
        self.fec_ref_file.set_unbuffered(False)
        self.fec_enc = fec.encode_ccsds_27_bb()
        self.fec_dec_file = blocks.file_sink(gr.sizeof_char*1, out_dir + '/fec_decoded.bin', False)
        self.fec_dec_file.set_unbuffered(False)
        self.fec_dec = fec.decode_ccsds_27_fb()
        self.fec_data = blocks.vector_source_b([1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0], False, 1, [])
        self.fec_c2f2 = blocks.char_to_float(1, 1.0)
        self.fec_c2f = blocks.char_to_float(1, 1.0)
        self.channel = channels.channel_model(
            noise_voltage=chan_noise,
            frequency_offset=chan_cfo,
            epsilon=chan_eps,
            taps=chan_taps,
            noise_seed=7,
            block_tags=False)
        self.bpsk_vec = blocks.vector_sink_c(1, 1024)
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
        self.bpsk_sym_file = blocks.file_sink(gr.sizeof_gr_complex*1, out_dir + '/bpsk_symbols.cfile', False)
        self.bpsk_sym_file.set_unbuffered(False)
        self.bpsk_probe = blocks.probe_signal_c()
        self.bpsk_pack = blocks.pack_k_bits_bb(8)
        self.bpsk_file = blocks.file_sink(gr.sizeof_char*1, bit_file_bpsk, False)
        self.bpsk_file.set_unbuffered(False)
        self.bpsk_diff = digital.diff_decoder_bb(2, digital.DIFF_DIFFERENTIAL)
        self.bpsk_dec = digital.constellation_decoder_cb(constellation_bpsk)
        self.bpsk_costas = digital.costas_loop_cc(costas_bw, 2, False)
        self.bpsk_corr = digital.correlate_access_code_tag_bb(access_code, 0, 'sync')
        self.ask_vec = blocks.vector_sink_f(1, 1024)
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
        self.ask_soft_file = blocks.file_sink(gr.sizeof_float*1, out_dir + '/ask_soft.f32', False)
        self.ask_soft_file.set_unbuffered(False)
        self.ask_slicer2 = digital.binary_slicer_fb()
        self.ask_slicer = digital.binary_slicer_fb()
        self.ask_probe = blocks.probe_signal_f()
        self.ask_pack = blocks.pack_k_bits_bb(8)
        self.ask_mag = blocks.complex_to_mag(1)
        self.ask_lpf = filter.fir_filter_fff(1, firdes.low_pass(1.0, samp_rate, 60e3, 20e3))
        self.ask_lpf.declare_sample_delay(0)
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
        self.connect((self.ask_lpf, 0), (self.ask_probe, 0))
        self.connect((self.ask_lpf, 0), (self.ask_slicer, 0))
        self.connect((self.ask_lpf, 0), (self.ask_vec, 0))
        self.connect((self.ask_mag, 0), (self.ask_agc, 0))
        self.connect((self.ask_pack, 0), (self.ask_file, 0))
        self.connect((self.ask_slicer, 0), (self.ask_b2f, 0))
        self.connect((self.ask_slicer2, 0), (self.ask_corr, 0))
        self.connect((self.ask_sync, 0), (self.ask_slicer2, 0))
        self.connect((self.ask_sync, 0), (self.ask_soft_file, 0))
        self.connect((self.bpsk_corr, 0), (self.bpsk_pack, 0))
        self.connect((self.bpsk_costas, 0), (self.bpsk_probe, 0))
        self.connect((self.bpsk_costas, 0), (self.bpsk_sync, 0))
        self.connect((self.bpsk_dec, 0), (self.bpsk_diff, 0))
        self.connect((self.bpsk_diff, 0), (self.bpsk_corr, 0))
        self.connect((self.bpsk_pack, 0), (self.bpsk_file, 0))
        self.connect((self.bpsk_sync, 0), (self.bpsk_dec, 0))
        self.connect((self.bpsk_sync, 0), (self.bpsk_sym_file, 0))
        self.connect((self.bpsk_sync, 0), (self.bpsk_vec, 0))
        self.connect((self.channel, 0), (self.agc_rx, 0))
        self.connect((self.fec_c2f, 0), (self.fec_dec, 0))
        self.connect((self.fec_c2f2, 0), (self.fec_vec, 0))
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
        self.connect((self.fsk_lpf, 0), (self.fsk_disc_file, 0))
        self.connect((self.fsk_lpf, 0), (self.fsk_probe, 0))
        self.connect((self.fsk_lpf, 0), (self.fsk_vec, 0))
        self.connect((self.fsk_pack, 0), (self.fsk_file, 0))
        self.connect((self.fsk_slicer, 0), (self.fsk_b2f, 0))
        self.connect((self.fsk_slicer2, 0), (self.fsk_corr, 0))
        self.connect((self.fsk_sync, 0), (self.fsk_slicer2, 0))
        self.connect((self.gain_rx, 0), (self.lpf_rx, 0))
        self.connect((self.lpf_rx, 0), (self.ask_mag, 0))
        self.connect((self.lpf_rx, 0), (self.bpsk_costas, 0))
        self.connect((self.lpf_rx, 0), (self.file_iq, 0))
        self.connect((self.lpf_rx, 0), (self.fsk_demod, 0))
        self.connect((self.lpf_rx, 0), (self.mag_rx, 0))
        self.connect((self.lpf_rx, 0), (self.probe_avg, 0))
        self.connect((self.lpf_rx, 0), (self.qpsk_costas, 0))
        self.connect((self.lpf_rx, 0), (self.tag_lpf, 0))
        self.connect((self.lpf_rx, 0), (self.vec_iq, 0))
        self.connect((self.mag_rx, 0), (self.mag_file, 0))
        self.connect((self.mag_rx, 0), (self.probe_mag, 0))
        self.connect((self.noise_src, 0), (self.add_noise, 1))
        self.connect((self.qpsk_corr, 0), (self.qpsk_pack, 0))
        self.connect((self.qpsk_costas, 0), (self.qpsk_probe, 0))
        self.connect((self.qpsk_costas, 0), (self.qpsk_sync, 0))
        self.connect((self.qpsk_dec, 0), (self.qpsk_diff, 0))
        self.connect((self.qpsk_diff, 0), (self.qpsk_unpack, 0))
        self.connect((self.qpsk_pack, 0), (self.qpsk_file, 0))
        self.connect((self.qpsk_sync, 0), (self.qpsk_dec, 0))
        self.connect((self.qpsk_sync, 0), (self.qpsk_sym_file, 0))
        self.connect((self.qpsk_sync, 0), (self.qpsk_vec, 0))
        self.connect((self.qpsk_unpack, 0), (self.qpsk_corr, 0))
        self.connect((self.throttle, 0), (self.add_signal, 0))
        self.connect((self.throttle, 0), (self.receiver, 0))
        self.connect((self.tone1, 0), (self.add_tones1, 0))
        self.connect((self.tone2, 0), (self.add_tones1, 1))
        self.connect((self.tone3, 0), (self.add_tones2, 1))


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
        self.fsk_lpf.set_taps(firdes.low_pass(1.0, self.samp_rate, 80e3, 30e3))
        self.pdu_tags.set_rate(self.samp_rate)

    def get_out_dir(self):
        return self.out_dir

    def set_out_dir(self, out_dir):
        self.out_dir = out_dir
        self.set_bit_file_ask(self.out_dir + '/ask_bits.bin')
        self.set_bit_file_fsk(self.out_dir + '/fsk_bits.bin')
        self.set_bit_file_bpsk(self.out_dir + '/bpsk_bits.bin')
        self.set_bit_file_qpsk(self.out_dir + '/qpsk_bits.bin')
        self.receiver.out_dir = self.out_dir
        self.ask_soft_file.open(self.out_dir + '/ask_soft.f32')
        self.fsk_disc_file.open(self.out_dir + '/fsk_disc.f32')
        self.bpsk_sym_file.open(self.out_dir + '/bpsk_symbols.cfile')
        self.qpsk_sym_file.open(self.out_dir + '/qpsk_symbols.cfile')
        self.fec_dec_file.open(self.out_dir + '/fec_decoded.bin')
        self.fec_ref_file.open(self.out_dir + '/fec_reference.bin')
        self.mag_file.open(self.out_dir + '/lab_mag.f32')
        self.file_iq.open(self.out_dir + '/lab_filtered.cfile')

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

    def get_tone_amp(self):
        return self.tone_amp

    def set_tone_amp(self, tone_amp):
        self.tone_amp = tone_amp
        self.tone1.set_amplitude(self.tone_amp)
        self.tone2.set_amplitude(self.tone_amp)
        self.tone3.set_amplitude(self.tone_amp)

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

    def get_sig_file(self):
        return self.sig_file

    def set_sig_file(self, sig_file):
        self.sig_file = sig_file
        self.file_source.open(self.sig_file, False)
        self.receiver.sig_file = self.sig_file

    def get_rf_gain(self):
        return self.rf_gain

    def set_rf_gain(self, rf_gain):
        self.rf_gain = rf_gain
        self.gain_rx.set_k(self.rf_gain)

    def get_noise_amp(self):
        return self.noise_amp

    def set_noise_amp(self, noise_amp):
        self.noise_amp = noise_amp
        self.noise_src.set_amplitude(self.noise_amp)

    def get_lpf_taps(self):
        return self.lpf_taps

    def set_lpf_taps(self, lpf_taps):
        self.lpf_taps = lpf_taps
        self.lpf_rx.set_taps(self.lpf_taps)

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




def main(top_block_cls=rx_digital_receiver_headless, options=None):
    tb = top_block_cls()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        sys.exit(0)

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    tb.start()
    tb.flowgraph_started.set()

    tb.wait()


if __name__ == '__main__':
    main()
