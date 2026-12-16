import os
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
        text = '\n'.join(lines)
        print('[rx] notched interferers (Hz): %s' % rep['interference']['notched_hz'])
        os.makedirs(self.out_dir, exist_ok=True)
        path = os.path.join(self.out_dir, 'recovered_messages.txt')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text + '\n')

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
