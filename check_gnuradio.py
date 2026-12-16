"""GNU Radio 安装自检脚本：导入模块并跑一个最小流图。"""
import sys

import numpy as np
from gnuradio import blocks, gr

print(f"Python: {sys.version.split()[0]}")
print(f"GNU Radio: {gr.version()}")

# 最小流图：vector_source -> throttle -> vector_sink
tb = gr.top_block()
data = (np.sin(2 * np.pi * np.arange(1024) / 64) * 1000).astype(np.float32)
src = blocks.vector_source_f(data.tolist(), False)
throttle = blocks.throttle(gr.sizeof_float, 10000)
sink = blocks.vector_sink_f()
tb.connect(src, throttle, sink)
tb.run()

out = np.array(sink.data())
assert len(out) == len(data), "输出长度不匹配"
assert np.allclose(out, data), "输出数据不匹配"
print(f"流图测试通过：{len(out)} 个样本经 vector_source -> throttle -> vector_sink 正确传输")
