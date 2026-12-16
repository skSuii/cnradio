# -*- coding: utf-8 -*-
"""构建 GRC 简体中文语言包 (grc.mo) 并安装到 GNU Radio 环境。"""
import struct
import pathlib

from block_zh import BLOCK_LABELS, CATEGORIES
from param_zh import (
    PARAM_CATEGORIES,
    PORT_LABELS,
    OPTION_LABELS,
    translate_param_label,
)

DEST_LANG_DIR = pathlib.Path(
    r"C:\Users\14853\Documents\radio\gnuradio-env\Lib\site-packages\gnuradio\grc\gui_qt\resources\language"
)
BLOCKS_DIR = pathlib.Path(
    r"C:\Users\14853\Documents\radio\gnuradio-env\Library\share\gnuradio\grc\blocks"
)
OUT_DIR = pathlib.Path(__file__).parent

MESSAGES = {
    # ==== GRC 自带的可翻译键（101 个） ====
    '&Filter Design Tool': '滤波器设计工具(&F)',
    '&Get Involved': '参与贡献(&G)',
    '&Keys': '快捷键(&K)',
    '&OOT Module Browser': 'OOT 模块浏览器(&O)',
    '&Types': '数据类型(&T)',
    'O&riginal size': '原始大小(&R)',
    'Select None': '全不选',
    'Start profiler': '开始性能分析',
    'Stop profiler': '停止性能分析',
    'Zoom &in': '放大(&I)',
    'Zoom &out': '缩小(&O)',
    'about': '关于(&A)',
    'about-qt': '关于 Qt(&Q)',
    'about-tooltip': '显示关于窗口',
    'auto-scroll': '自动滚动',
    'block_dec_type': '减小模块类型',
    'block_inc_type': '增大模块类型',
    'bypass': '旁路',
    'clear': '清空',
    'clear-tooltip': '清空控制台',
    'close': '关闭(&C)',
    'close-tooltip': '关闭当前流图',
    'close_all': '全部关闭(&L)',
    'close_all-tooltip': '关闭所有已打开的流图',
    'copy': '复制(&C)',
    'copy-tooltip': '复制所选内容到剪贴板',
    'create_hier_block': '创建层次化模块',
    'cut': '剪切(&T)',
    'cut-tooltip': '剪切所选内容到剪贴板',
    'delete': '删除(&D)',
    'delete-tooltip': '删除选中的模块',
    'disable': '禁用',
    'enable': '启用',
    'errors': '错误(&E)',
    'errors-tooltip': '查看当前流图中的错误',
    'example_browser': '示例(&E)...',
    'example_browser-tooltip': '打开示例浏览器',
    'exit': '退出(&X)',
    'exit-tooltip': '退出 GNU Radio Companion',
    'find': '查找模块(&F)',
    'find-tooltip': '按名称（或关键字）搜索模块',
    'flowgraph-properties': '属性',
    'flowgraph-properties-tooltip': '显示流图属性',
    'help': '帮助(&H)',
    'help-tooltip': '显示帮助窗口',
    'horizontal_align_center': '水平居中对齐',
    'horizontal_align_left': '水平左对齐',
    'horizontal_align_right': '水平右对齐',
    'new': '新建(&N)',
    'new-tooltip': '创建新的流图',
    'open': '打开(&O)...',
    'open-tooltip': '打开已有的流图',
    'open_hier_block': '打开层次化模块',
    'paste': '粘贴(&P)',
    'paste-tooltip': '将剪贴板内容粘贴到当前位置',
    'preferences': '首选项(&P)',
    'preferences-tooltip': '显示 GRC 首选项',
    'process-execute': '运行(&E)',
    'process-execute-tooltip': '运行 Python 流图',
    'process-generate': '生成(&G)',
    'process-generate-tooltip': '生成 Python 流图代码',
    'process-kill': '停止(&K)',
    'process-kill-tooltip': '停止当前流图',
    'ready-message': '就绪',
    'redo': '重做',
    'redo-tooltip': '重做上一次更改',
    'rotate_ccw': '逆时针旋转',
    'rotate_ccw-tooltip': '将选中的模块逆时针旋转 90 度',
    'rotate_cw': '顺时针旋转',
    'rotate_cw-tooltip': '将选中的模块顺时针旋转 90 度',
    'save': '保存(&S)',
    'save-tooltip': '保存当前流图',
    'save_as': '另存为(&A)...',
    'save_as-tooltip': '以新名称保存当前流图',
    'save_copy': '保存副本(&Y)',
    'screen_capture': '屏幕截图(&P)',
    'screen_capture-tooltip': '为当前流图创建截图',
    'select_all': '全选',
    'select_all-tooltip': '选中画布上的所有项目',
    'show-level': '显示消息级别',
    'toggle_grid': '显示/隐藏网格',
    'toggle_grid-tooltip': '切换画布网格',
    'toggle_sink_bus': '切换汇聚总线',
    'toggle_source_bus': '切换源总线',
    'undo': '撤销',
    'undo-tooltip': '撤销上一次更改',
    'variable_editor_add_import': '添加导入(&I)',
    'variable_editor_add_variable': '添加变量(&V)',
    'variable_editor_delete': '删除(&L)',
    'variable_editor_disable': '禁用(&D)',
    'variable_editor_enable': '启用(&E)',
    'variable_editor_properties': '属性(&P)...',
    'vertical_align_bottom': '垂直底部对齐',
    'vertical_align_middle': '垂直居中对齐',
    'vertical_align_top': '垂直顶部对齐',
    'window-title': 'GNU Radio Companion',
    'reload': '重新加载',
    'reload-tooltip': '重新加载模块库',
    'open_recent': '最近打开',
    'open-recent-file': '打开最近使用的文件',
    'select_none-tooltip': '取消选择画布上的所有项目',

    # ==== 主窗口 / 菜单 / 工具栏 ====
    'Open recent file': '最近打开的文件',
    'View undo stack': '查看撤销历史',
    'Undo stack': '撤销历史',
    '&File': '文件(&F)',
    '&Edit': '编辑(&E)',
    '&Align': '对齐(&A)',
    '&More': '更多(&M)',
    '&Panels': '面板(&P)',
    '&Toolbars': '工具栏(&T)',
    '&View': '视图(&V)',
    '&Build': '生成(&B)',
    '&Tools': '工具(&T)',
    '&Help': '帮助(&H)',
    'File': '文件',
    'Edit': '编辑',
    'Run': '运行',
    'Misc': '其他',
    'Untitled': '未命名',
    'Save flowgraph?': '保存流图吗？',
    'Save changes to {filename} before closing? Your changes will be lost otherwise.':
        '关闭前要保存对 {filename} 的更改吗？否则更改将会丢失。',
    'This flowgraph has not been saved': '此流图尚未保存',
    'Get Involved Instructions': '参与贡献说明',
    'About GNU Radio': '关于 GNU Radio',
    'Help': '帮助',
    'Stream Types': '数据类型',
    'Keyboard shortcuts': '快捷键',
    'GRC: No examples found': 'GRC：未找到示例',
    'GRC did not find any examples. Please ensure that the example path in grc.conf is correct.':
        'GRC 没有找到任何示例。请确认 grc.conf 中的示例路径是否正确。',
    'GRC: No examples': 'GRC：没有示例',
    'There are no examples for this block.': '此模块没有示例。',
    'GRC still indexing examples': 'GRC 仍在索引示例',
    'GRC is still indexing examples, please try again shortly.':
        'GRC 仍在索引示例，请稍后再试。',

    # ==== 各停靠面板 / 对话框 ====
    'Block Library': '模块库',
    'Find a block': '查找模块',
    'Add to flowgraph': '添加到流图',
    'Examples...': '示例...',
    'Console': '控制台',
    '&Console': '控制台(&C)',
    'Save reports not implemented': '保存报告功能尚未实现',
    'Variable Editor': '变量编辑器',
    'Properties': '属性',
    'Imports': '导入',
    'Variables': '变量',
    '<Open Properties>': '<打开属性>',
    'Wiki': 'Wiki',
    'GRC Examples': 'GRC 示例',
    'Errors and Warnings': '错误与警告',
    'Open in Editor': '在编辑器中打开',
    'Choose Editor': '选择编辑器',
    'GRC Preferences': 'GRC 首选项',
    'Runtime': '运行时',
    'GRC OOT Modules': 'GRC OOT 模块',
    'Not implemented': '未实现',
    'Could not apply dark theme. Is QDarkStyle installed?':
        '无法应用深色主题，是否已安装 QDarkStyle？',
    'Did not find QDarkstyle. Dark mode disabled':
        '未找到 QDarkStyle，深色模式已禁用',

    # ==== 撤销历史里的操作名称 ====
    'Rotate': '旋转',
    'Move': '移动',
    'Enable': '启用',
    'Disable': '禁用',
    'Bypass': '旁路',
    'New': '新建',
    'Delete': '删除',
    'block: Change properties': '模块：更改属性',
    'Toggle bus {direction}': '切换总线（{direction}）',
}

# 模块内部的参数标签（属性对话框、画布模块上的参数行）
def collect_param_labels():
    """扫描已安装模块的 YAML 定义，收集界面上会显示的参数标签。"""
    import yaml

    labels = set()
    for path in BLOCKS_DIR.glob("*.yml"):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for param in data.get("parameters") or []:
            if not isinstance(param, dict):
                continue
            param_id = str(param.get("id") or "")
            if param_id == "id":
                labels.add("ID")
                continue
            label = str(param.get("label") or "").strip()
            labels.add(label or param_id.title())
    return labels


PARAM_LABELS = {
    label: translate_param_label(label)
    for label in collect_param_labels()
}
PARAM_LABELS = {k: v for k, v in PARAM_LABELS.items() if k and v != k}

# 模块库的分类名与模块名（见 block_zh.py）、属性/端口/选项（见 param_zh.py）
MESSAGES = {
    **MESSAGES,
    **CATEGORIES,
    **BLOCK_LABELS,
    **PARAM_CATEGORIES,
    **PORT_LABELS,
    **OPTION_LABELS,
    **PARAM_LABELS,
}


MO_HEADER = (
    "Project-Id-Version: GNU Radio Companion\n"
    "Language: zh_CN\n"
    "MIME-Version: 1.0\n"
    "Content-Type: text/plain; charset=UTF-8\n"
    "Content-Transfer-Encoding: 8bit\n"
    "Plural-Forms: nplurals=1; plural=0;\n"
)


def compile_mo(messages: dict) -> bytes:
    """把 {msgid: msgstr} 编译成 GNU gettext .mo 格式。"""
    messages = {"": MO_HEADER, **messages}
    keys = sorted(messages)
    offsets, ids, strs = [], b"", b""
    for k in keys:
        v = messages[k]
        kb, vb = k.encode("utf-8"), v.encode("utf-8")
        offsets.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\x00"
        strs += vb + b"\x00"
    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valuestart = keystart + len(ids)
    koffsets, voffsets = [], []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]
    output = struct.pack("Iiiiiii", 0x950412DE, 0, n, 7 * 4, 7 * 4 + n * 8, 0, 0)
    output += struct.pack("i" * len(koffsets), *koffsets)
    output += struct.pack("i" * len(voffsets), *voffsets)
    output += ids + strs
    return output


def write_po(messages: dict, path: pathlib.Path):
    def esc(s):
        return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    lines = [
        'msgid ""',
        'msgstr ""',
        '"Project-Id-Version: GNU Radio Companion\\n"',
        '"Language: zh_CN\\n"',
        '"MIME-Version: 1.0\\n"',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Content-Transfer-Encoding: 8bit\\n"',
        '"Plural-Forms: nplurals=1; plural=0;\\n"',
        "",
    ]
    for k in sorted(messages):
        lines += [f'msgid "{esc(k)}"', f'msgstr "{esc(messages[k])}"', ""]
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    write_po(MESSAGES, OUT_DIR / "grc-zh_CN.po")
    dest = DEST_LANG_DIR / "zh_CN" / "LC_MESSAGES"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "grc.mo").write_bytes(compile_mo(MESSAGES))
    print(f"已写入 {len(MESSAGES)} 条翻译 -> {dest / 'grc.mo'}")
