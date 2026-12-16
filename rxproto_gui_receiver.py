import os
import sys

# Make the rxproto package importable when GRC validates this block.
_here = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
for _p in (_here, os.path.dirname(_here), os.getcwd()):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
from gnuradio import gr
from rxproto.signal_io import Signal
from rxproto.pipeline import receive_signal


class blk(gr.sync_block):
    """Runs the rxproto digital receiver on a buffered IQ stream."""

    def __init__(self, fs=1000000.0, block_size=20000, out_dir='out_grc'):
        gr.sync_block.__init__(
            self,
            name='rxproto receiver',
            in_sig=[np.complex64],
            out_sig=None,
        )
        self.fs = float(fs)
        self.block_size = int(block_size)
        self.out_dir = out_dir
        self.buf = np.empty(0, dtype=np.complex64)
        self.done = False

    def _process(self, samples):
        if len(samples) < 512:
            return
        rep = receive_signal(
            Signal(np.asarray(samples, dtype=np.complex64), self.fs),
            out_dir=self.out_dir, plot=False)
        for s in rep['segments']:
            t = s.get('truth', {})
            text = s['best_text'][:40].encode('ascii', 'replace').decode('ascii')
            print('[rxproto] %-4s sr=%8.0f Hz mod_ok=%s ber=%s text=%r' % (
                s['modulation'], s['symbol_rate_hz'], t.get('mod_correct', '?'),
                t.get('best_ber', '?'), text))

    def work(self, input_items, output_items):
        x = input_items[0]
        self.buf = np.concatenate([self.buf, x])
        while not self.done and len(self.buf) >= self.block_size:
            self._process(self.buf[:self.block_size])
            self.buf = self.buf[self.block_size:]
            self.done = True
        self.buf = self.buf[-self.block_size:]
        return len(x)

    def stop(self):
        if not self.done:
            self._process(self.buf)
            self.done = True
