# -*- coding: utf-8 -*-
"""翻译 GRC 首选项界面 (available_preferences.yml) 中的显示文字。"""
import pathlib
import shutil

P = pathlib.Path(
    r"C:\Users\14853\Documents\radio\gnuradio-env\Lib\site-packages\gnuradio\grc\gui_qt\resources\available_preferences.yml"
)
BACKUP = pathlib.Path(r"C:\Users\14853\Documents\radio\中文适配\backup\resources_available_preferences.yml")

REPL = [
    ("    name: Appearance\n", "    name: 外观\n"),
    ("        name: Editor\n", "        name: 编辑器\n"),
    ("        tooltip: Choose the editor\n", "        tooltip: 选择编辑器\n"),
    ("        name: Terminal\n", "        name: 终端\n"),
    ("        tooltip: Choose the Terminal app\n", "        tooltip: 选择终端程序\n"),
    ("        name: Hide variables\n", "        name: 隐藏变量\n"),
    ("        name: Show parameter expressions in block\n", "        name: 在模块上显示参数表达式\n"),
    ("        name: Show parameter value in block\n", "        name: 在模块上显示参数值\n"),
    ("        name: Hide disabled blocks\n", "        name: 隐藏被禁用的模块\n"),
    ("        name: Auto-hide port labels\n", "        name: 自动隐藏端口标签\n"),
    ("        name: Snap to grid\n", "        name: 吸附到网格\n"),
    ("        name: Show block comments\n", "        name: 显示模块注释\n"),
    ("        name: Show all block IDs\n", "        name: 显示所有模块 ID\n"),
    ("        name: Generated code preview\n", "        name: 显示生成代码预览\n"),
    ("        name: Show flowgraph complexity\n", "        name: 显示流图复杂度\n"),
    ("        name: Custom block paths\n", "        name: 自定义模块路径\n"),
    ("        name: Default GRC version\n", "        name: 默认 GRC 界面\n"),
    ("        name: Expand blocklibrary on startup\n", "        name: 启动时展开模块库\n"),
    ("        name: Console log level (Requires restart)\n", "        name: 控制台日志级别（需重启）\n"),
    ("          - Info\n", "          - 信息\n"),
    ("          - Debug\n", "          - 调试\n"),
    ("        name: Config file path\n", "        name: 配置文件路径\n"),
    ("        name: Theme (requires restart)\n", "        name: 主题（需重启）\n"),
    ("        tooltip: Choose the theme\n", "        tooltip: 选择主题\n"),
    ("          - Light\n", "          - 浅色\n"),
    ("          - Dark\n", "          - 深色\n"),
    ("        name: Connection style\n", "        name: 连线样式\n"),
    ("          - Curved\n", "          - 曲线\n"),
    ("          - Angular\n", "          - 折线\n"),
    ("        name: Line width factor (relative to 1)\n", "        name: 线宽系数（相对于 1）\n"),
    ("        name: Qt scale factor (experimental, requires restart)\n", "        name: Qt 缩放系数（实验性，需重启）\n"),
    ("        tooltip: Scaling factor of Qt GUI elements. Note that the effective device pixel ratio will be a product of this value and the native device pixel ratio.\n",
     "        tooltip: Qt 界面元素的缩放系数。实际设备像素比等于此值与系统设备像素比的乘积。\n"),
    ("        name: Maximum number of recently opened files in list\n", "        name: 最近打开文件列表的最大数量\n"),
    ("        name: Debug file\n", "        name: 调试输出文件\n"),
    ("        name: Debug level\n", "        name: 调试级别\n"),
    ("        name: Log file\n", "        name: 日志文件\n"),
    ("        name: Log level\n", "        name: 日志级别\n"),
    ("        name: Perfcounters clock\n", "        name: 性能计数器时钟\n"),
    ("        name: Perfcounters export\n", "        name: 导出性能计数器\n"),
    ("        name: Perfcounters enabled\n", "        name: 启用性能计数器\n"),
    ("        name: Controlport edges list\n", "        name: Controlport 边列表\n"),
    ("        name: Controlport enabled\n", "        name: 启用 Controlport\n"),
    ("        name: Max messages\n", "        name: 最大消息数\n"),
    ("        name: Verbose\n", "        name: 详细输出\n"),
]

if not BACKUP.exists():
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(P, BACKUP)

s = P.read_text(encoding="utf-8")
changed = 0
for old, new in REPL:
    if old in s:
        assert s.count(old) == 1, f"多处匹配: {old!r}"
        s = s.replace(old, new)
        changed += 1
    elif new in s:
        pass  # 已翻译
    else:
        raise SystemExit(f"未找到: {old!r}")
P.write_text(s, encoding="utf-8")
print(f"首选项翻译完成，本次修改 {changed} 条")
