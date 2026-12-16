"""Minimal MCP stdio server exposing the local signal corpus.

No third-party dependencies: it speaks JSON-RPC 2.0 over stdin/stdout and
implements the subset of MCP used here (initialize, tools, resources).

Tools
  list_signals     scan the corpus for IQ files
  signal_info      observation summary (PSD peaks, bandwidth, fs, ...)
  read_samples     statistics + preview of a slice of IQ samples
  receive_signal   run the full receive chain and return the JSON report
  generate_signal  regenerate the synthetic multi-modulation recording

Resources
  signal://corpus                     JSON index of the corpus
  signal://sim/sim_truth.json         ground truth
  signal://sim/overview.png           overview figure (image/png)
  signal://sim/constellations.png     per-burst figure (image/png)
"""

from __future__ import annotations

import base64
import json
import sys
import traceback
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

PROTOCOL_VERSION = "2025-06-18"
SERVER_INFO = {"name": "signal-corpus", "version": "1.0.0"}

SIGNAL_EXTENSIONS = {".cfile", ".npy", ".iq", ".bin", ".dat", ".sigmf-data"}
SKIP_DIRS = {"gnuradio-env", "mamba-root", "tools", "__pycache__", ".git",
             "node_modules", "out", "out_grc", "out_mcp"}

TOOLS = [
    {
        "name": "list_signals",
        "description": "列出信号库中的 IQ 信号文件（名称、采样率、样点数、时长、格式）。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "signal_info",
        "description": "对一个信号文件做观测分析：采样率、带宽、频谱峰、干扰、RMS 等。",
        "inputSchema": {
            "type": "object",
            "properties": {"file": {"type": "string",
                                    "description": "相对或绝对路径，例如 sim/sim_signal.cfile"}},
            "required": ["file"],
        },
    },
    {
        "name": "read_samples",
        "description": "读取 IQ 样本切片：返回区间统计量与少量样点预览（不返回全部数据）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "offset": {"type": "integer", "default": 0},
                "count": {"type": "integer", "default": 256},
            },
            "required": ["file"],
        },
    },
    {
        "name": "receive_signal",
        "description": "运行完整接收链（干扰抑制→分段→调制识别→解调→报文恢复），返回报告。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "truth": {"type": "string",
                          "description": "可选的真值 JSON 路径，用于 BER 评估"},
                "out_dir": {"type": "string", "default": "out_mcp"},
            },
            "required": ["file"],
        },
    },
    {
        "name": "generate_signal",
        "description": "重新生成合成的 ASK/FSK/BPSK/QPSK + 干扰信号文件（含真值与图表）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "out_dir": {"type": "string", "default": "sim"},
                "seed": {"type": "integer", "default": 2026},
            },
        },
    },
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _resolve(rel: str) -> Path:
    p = Path(rel)
    p = (BASE_DIR / p).resolve() if not p.is_absolute() else p.resolve()
    if BASE_DIR not in p.parents and p != BASE_DIR:
        raise ValueError(f"path escapes the workspace: {rel}")
    return p


def _corpus() -> list[dict[str, Any]]:
    import numpy as np
    from rxproto.signal_io import load_signal

    entries = []
    for p in sorted(BASE_DIR.rglob("*")):
        if p.suffix.lower() not in SIGNAL_EXTENSIONS or not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(BASE_DIR).parts[:-1]):
            continue
        try:
            sig = load_signal(p)
        except Exception:
            continue
        entries.append({
            "name": str(p.relative_to(BASE_DIR)).replace("\\", "/"),
            "path": str(p),
            "fs": sig.fs,
            "n_samples": int(len(sig.x)),
            "duration_s": round(float(len(sig.x) / sig.fs), 6) if sig.fs else None,
            "dtype": "complex64",
            "bytes": p.stat().st_size,
        })
    return entries


def _tool_list_signals(args: dict) -> Any:
    return {"signals": _corpus(), "root": str(BASE_DIR)}


def _tool_signal_info(args: dict) -> Any:
    from rxproto.observe import describe
    from rxproto.signal_io import load_signal

    sig = load_signal(_resolve(args["file"]))
    rep = describe(sig)
    rep["path"] = str(sig.path)
    return rep


def _tool_read_samples(args: dict) -> Any:
    import numpy as np
    from rxproto.signal_io import load_signal

    offset = int(args.get("offset") or 0)
    count = max(1, min(int(args.get("count") or 256), 65536))
    sig = load_signal(_resolve(args["file"]), offset=offset, count=count)
    x = sig.x
    mag = np.abs(x)
    preview = [{"i": round(float(v.real), 6), "q": round(float(v.imag), 6)}
               for v in x[:16]]
    return {
        "file": args["file"], "fs": sig.fs, "offset": offset, "count": int(len(x)),
        "mean": {"i": float(x.real.mean()), "q": float(x.imag.mean())},
        "rms": float(np.sqrt(np.mean(mag ** 2))),
        "min_abs": float(mag.min()), "max_abs": float(mag.max()),
        "preview": preview,
    }


def _tool_receive_signal(args: dict) -> Any:
    from rxproto.pipeline import receive_file

    file = _resolve(args["file"])
    truth = _resolve(args["truth"]) if args.get("truth") else None
    out_dir = _resolve(args.get("out_dir") or "out_mcp")
    report = receive_file(file, out_dir=out_dir, truth_path=truth,
                          plot=False, notch=True)
    # Keep the MCP payload small: drop bulky per-variant bit dumps.
    for seg in report.get("segments", []):
        seg.pop("variants", None)
        seg.pop("features", None)
    return report


def _tool_generate_signal(args: dict) -> Any:
    from rxproto.simulate import simulate

    out_dir = _resolve(args.get("out_dir") or "sim")
    info = simulate(out_dir, seed=int(args.get("seed") or 2026), plots=False)
    info["segments"] = [
        {k: v for k, v in s.items() if k != "bits"} for s in info["segments"]
    ]
    return info


TOOL_HANDLERS = {
    "list_signals": _tool_list_signals,
    "signal_info": _tool_signal_info,
    "read_samples": _tool_read_samples,
    "receive_signal": _tool_receive_signal,
    "generate_signal": _tool_generate_signal,
}


def _resources() -> list[dict[str, Any]]:
    res = [{"uri": "signal://corpus", "name": "Signal corpus index",
            "description": "JSON index of every IQ file in the workspace",
            "mimeType": "application/json"}]
    for rel, desc, mime in (
        ("sim/sim_truth.json", "Ground truth for the synthetic recording", "application/json"),
        ("sim/overview.png", "Envelope / PSD / spectrogram overview", "image/png"),
        ("sim/constellations.png", "Per-burst time / spectrum / demodulation view", "image/png"),
    ):
        if (BASE_DIR / rel).exists():
            res.append({"uri": f"signal://{rel}", "name": rel,
                        "description": desc, "mimeType": mime})
    return res


def _read_resource(uri: str) -> dict[str, Any]:
    if uri == "signal://corpus":
        return {"uri": uri, "mimeType": "application/json",
                "text": json.dumps(_corpus(), ensure_ascii=False, indent=2)}
    if not uri.startswith("signal://"):
        raise ValueError(f"unknown resource: {uri}")
    path = _resolve(uri[len("signal://"):])
    if not path.is_file():
        raise FileNotFoundError(uri)
    if path.suffix.lower() == ".png":
        return {"uri": uri, "mimeType": "image/png",
                "blob": base64.b64encode(path.read_bytes()).decode("ascii")}
    return {"uri": uri, "mimeType": "application/json",
            "text": path.read_text(encoding="utf-8")}


# ---------------------------------------------------------------------------
# JSON-RPC plumbing
# ---------------------------------------------------------------------------

def _handle(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    params = req.get("params") or {}
    rid = req.get("id")
    is_request = rid is not None

    if method == "initialize":
        requested = params.get("protocolVersion") or PROTOCOL_VERSION
        known = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
        version = requested if requested in known else PROTOCOL_VERSION
        result = {
            "protocolVersion": version,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
            },
            "serverInfo": SERVER_INFO,
            "instructions": ("Signal corpus server. Use list_signals to discover IQ "
                             "recordings and receive_signal to run the receiver."),
        }
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    if method in ("notifications/initialized", "notifications/cancelled"):
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32602, "message": f"unknown tool: {name}"}}
        try:
            result = handler(args)
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text",
                             "text": json.dumps(result, ensure_ascii=False, default=str)}],
                "isError": False,
            }}
        except Exception as exc:  # report tool errors in-band, per MCP
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                "isError": True,
            }}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"resources": _resources()}}

    if method == "resources/read":
        try:
            content = _read_resource(params.get("uri", ""))
            return {"jsonrpc": "2.0", "id": rid,
                    "result": {"contents": [content]}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32002, "message": str(exc)}}

    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"prompts": []}}

    if not is_request:
        return None
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": f"method not found: {method}"}}


def _iter_messages():
    stream = sys.stdin.buffer
    while True:
        line = stream.readline()
        if not line:
            return
        line = line.strip()
        if not line:
            continue
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1].strip())
            while True:  # consume remaining headers
                header = stream.readline()
                if header in (b"\r\n", b"\n", b""):
                    break
            body = stream.read(length)
            if not body:
                return
            yield json.loads(body.decode("utf-8"))
        else:
            yield json.loads(line.decode("utf-8"))


def main() -> int:
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    for msg in _iter_messages():
        batch = msg if isinstance(msg, list) else [msg]
        replies = []
        for req in batch:
            if not isinstance(req, dict):
                continue
            try:
                reply = _handle(req)
            except Exception:
                traceback.print_exc(file=sys.stderr)
                reply = {"jsonrpc": "2.0", "id": req.get("id"),
                         "error": {"code": -32603, "message": "internal error"}}
            if reply is not None:
                replies.append(reply)
        out = replies if isinstance(msg, list) else (replies[0] if replies else None)
        if out is not None:
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
