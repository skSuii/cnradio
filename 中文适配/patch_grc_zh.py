# -*- coding: utf-8 -*-
"""把 GRC Qt 界面中写死的英文字符串改为可翻译 (``_()``)，并翻译长文本。
可重复运行：已打过补丁的条目会被跳过。"""
import pathlib
import re

SRC = pathlib.Path(
    r"C:\Users\14853\Documents\radio\gnuradio-env\Lib\site-packages\gnuradio\grc\gui_qt"
)

HELP_ZH = '''message = """\\
<b>使用提示</b>
<br>
<u>添加模块</u>：在左侧模块库中拖拽模块，或双击模块。
<u>旋转模块</u>：选中模块后按键盘左/右方向键。
<u>更改类型</u>：选中模块后按键盘上/下方向键。
<u>编辑参数</u>：在流图中双击模块。
<u>建立连接</u>：点击一个模块的输出端口，再点击另一个模块的输入端口。
<u>删除连接</u>：选中连线后按 Delete 键，或直接拖动连线。
<br>
*按 Ctrl+K 或查看菜单中的“快捷键”。
"""'''

KEYS_ZH = '''message = """\\
<b>键盘快捷键</b>
<br><br>
<u>Ctrl+N</u>：新建流图。<br>
<u>Ctrl+O</u>：打开已有流图。<br>
<u>Ctrl+S</u>：保存当前流图（新文件则另存为）。<br>
<u>Ctrl+W</u>：关闭当前流图。<br>
<u>Ctrl+Z</u>：撤销。<br>
<u>Ctrl+Y</u>：重做。<br>
<u>Ctrl+A</u>：全选模块和连线。<br>
<u>Ctrl+P</u>：流图截图。<br>
<u>Ctrl+Shift+P</u>：将控制台输出保存到文件。<br>
<u>Ctrl+L</u>：清空控制台。<br>
<u>Ctrl+E</u>：显示变量编辑器。<br>
<u>Ctrl+F</u>：按名称搜索模块。<br>
<u>Ctrl+Q</u>：退出。<br>
<u>F1</u>：帮助菜单。<br>
<u>F5</u>：生成流图。<br>
<u>F6</u>：运行流图。<br>
<u>F7</u>：停止流图。<br>
<u>Ctrl+Shift+S</u>：流图另存为。<br>
<u>Ctrl+Shift+D</u>：复制当前流图。<br>
<br>
<u>Ctrl+X/C/V</u>：剪切/复制/粘贴。<br>
<u>Ctrl+D/B/R</u>：显示/隐藏 被禁用的模块或连线/模块树/控制台。<br>
<u>Shift+T/M/B/L/C/R</u>：对选中模块进行 垂直顶部/中部/底部对齐、水平左/中/右对齐。<br>
<u>Ctrl+0</u>：重置缩放<br>
<u>Ctrl++/-</u>：放大/缩小<br>
"""'''

INVOLVED_ZH = '''"""\\
<b>欢迎加入 GNU Radio 社区！</b><br/><br/>
更多关于为 GNU Radio 做贡献和参与社区活动的信息，请访问<a href="https://wiki.gnuradio.org/index.php/HowToGetInvolved">这里</a>。<br/><br/>
你也可以加入我们的<a href="https://chat.gnuradio.org/">Matrix 聊天服务器</a>、IRC 频道（#gnuradio），或通过<a href="https://lists.gnu.org/mailman/listinfo/discuss-gnuradio">邮件列表（discuss-gnuradio）</a>联系我们。
"""'''


def read(p):
    with open(p, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


def patch(rel, ops):
    p = SRC / rel
    s = read(p)
    original = s
    for op in ops:
        if op[0] == "re":
            _, pattern, repl = op
            s2, n = re.subn(pattern, repl, s, count=1, flags=re.S | re.M)
            if n != 1:
                raise SystemExit(f"{rel}: 正则未匹配: {pattern!r}")
            s = s2
        else:
            old, new = op[0], op[1]
            expected = op[2] if len(op) > 2 else 1
            n = s.count(old)
            if n == expected:
                s = s.replace(old, new)
            elif n == 0 and new in s:
                pass  # 已经打过补丁
            else:
                raise SystemExit(f"{rel}: 期望 {expected} 处 {old!r}，实际 {n} 处")
    if s != original:
        write(p, s)
        print(f"已修改 {rel}")
    else:
        print(f"无需修改 {rel}")


# ---------------------------------------------------------------- window.py
window_ops = [
    ('actions["open_recent"].setText("Open recent file")',
     'actions["open_recent"].setText(_("Open recent file"))'),
    ('actions["view_undo_stack"] = Action("View undo stack", self)',
     'actions["view_undo_stack"] = Action(_("View undo stack"), self)'),
    ('open_recent = Menu("Open recent file")',
     'open_recent = Menu(_("Open recent file"))'),
    ('Menu("&File")', 'Menu(_("&File"))'),
    ('Menu("&Edit")', 'Menu(_("&Edit"))'),
    ('Menu("&Align")', 'Menu(_("&Align"))'),
    ('Menu("&More")', 'Menu(_("&More"))'),
    ('Menu("&Panels")', 'Menu(_("&Panels"))'),
    ('Menu("&Toolbars")', 'Menu(_("&Toolbars"))'),
    ('Menu("&View")', 'Menu(_("&View"))'),
    ('Menu("&Build")', 'Menu(_("&Build"))'),
    ('Menu("&Tools")', 'Menu(_("&Tools"))'),
    ('Menu("&Help")', 'Menu(_("&Help"))'),
    ('Toolbar("File")', 'Toolbar(_("File"))'),
    ('Toolbar("Edit")', 'Toolbar(_("Edit"))'),
    ('Toolbar("Run")', 'Toolbar(_("Run"))'),
    ('Toolbar("Misc")', 'Toolbar(_("Misc"))'),
    ('self.tabWidget.addTab(fg_view, "Untitled")',
     'self.tabWidget.addTab(fg_view, _("Untitled"))'),
    ('message = f"Save changes to {os.path.basename(file_path)} before closing? Your changes will be lost otherwise."',
     'message = _("Save changes to {filename} before closing? Your changes will be lost otherwise.").format(filename=os.path.basename(file_path))'),
    ('message = "This flowgraph has not been saved"  # TODO: Revise text',
     'message = _("This flowgraph has not been saved")  # TODO: Revise text'),
    ('"Save flowgraph?",', '_("Save flowgraph?"),'),
    ('self.undoView.setWindowTitle("Undo stack")',
     'self.undoView.setWindowTitle(_("Undo stack"))'),
    ('ad.setWindowTitle("Get Involved Instructions")',
     'ad.setWindowTitle(_("Get Involved Instructions"))'),
    ('self, "About GNU Radio",', 'self, _("About GNU Radio"),'),
    ('ad.setWindowTitle("Help")', 'ad.setWindowTitle(_("Help"))'),
    ('ad.setWindowTitle("Stream Types")', 'ad.setWindowTitle(_("Stream Types"))'),
    ('ad.setWindowTitle("Keyboard shortcuts")',
     'ad.setWindowTitle(_("Keyboard shortcuts"))'),
    ('ad.setWindowTitle("GRC: No examples found")',
     'ad.setWindowTitle(_("GRC: No examples found"))'),
    ('ad.setText("GRC did not find any examples. Please ensure that the example path in grc.conf is correct.")',
     'ad.setText(_("GRC did not find any examples. Please ensure that the example path in grc.conf is correct."))'),
    ('ad.setWindowTitle("GRC: No examples")',
     'ad.setWindowTitle(_("GRC: No examples"))'),
    ('ad.setText("There are no examples for this block.")',
     'ad.setText(_("There are no examples for this block."))'),
    ('ad.setWindowTitle("GRC still indexing examples")',
     'ad.setWindowTitle(_("GRC still indexing examples"))'),
    ('ad.setText("GRC is still indexing examples, please try again shortly.")',
     'ad.setText(_("GRC is still indexing examples, please try again shortly."))'),
    ('filter="Flow Graph Files (*.grc);;All files (*.*)"',
     'filter="流图文件 (*.grc);;所有文件 (*.*)"', 2),
    ("file_dialog.setNameFilter('Flow Graph Files (*.grc)')",
     "file_dialog.setNameFilter('流图文件 (*.grc)')", 2),
    ('filter="PDF files (*.pdf);;PNG files (*.png);;SVG files (*.svg)"',
     'filter="PDF 文件 (*.pdf);;PNG 文件 (*.png);;SVG 文件 (*.svg)"'),
    # 长文本：帮助
    ("re",
     r'(def show_help\(parent\):.*?)message = """\\.*?^\s*"""',
     r"\1" + HELP_ZH),
    # 长文本：快捷键
    ("re",
     r'(def keys_triggered\(self\):.*?)message = """\\.*?^\s*"""',
     r"\1" + KEYS_ZH),
    # 长文本：参与贡献
    ("re",
     r'(def get_involved_triggered\(self\):.*?ad\.setText\(\n\s*)"""\\.*?^\s*"""',
     r"\1" + INVOLVED_ZH),
]

patch("components/window.py", window_ops)

patch("components/block_library.py", [
    ('QAction("Examples...")', 'QAction(_("Examples..."))'),
    ('QAction("Add to flowgraph")', 'QAction(_("Add to flowgraph"))'),
    ('self.setWindowTitle("Block Library")', 'self.setWindowTitle(_("Block Library"))'),
    ('search_bar.setPlaceholderText("Find a block")',
     'search_bar.setPlaceholderText(_("Find a block"))'),
])

patch("components/console.py", [
    ("self.setWindowTitle('Console')", "self.setWindowTitle(_('Console'))"),
    ('QtWidgets.QMenu("&Console")', 'QtWidgets.QMenu(_("&Console"))'),
    ('log.warning("Save reports not implemented")',
     'log.warning(_("Save reports not implemented"))'),
])

patch("components/variable_editor.py", [
    ("self.setWindowTitle('Variable Editor')",
     "self.setWindowTitle(_('Variable Editor'))"),
    ('imports.setText(0, "Imports")', 'imports.setText(0, _("Imports"))', 2),
    ('variables.setText(0, "Variables")', 'variables.setText(0, _("Variables"))', 2),
    ("variable_.setText(1, '<Open Properties>')",
     "variable_.setText(1, _('<Open Properties>'))", 2),
])

patch("components/wiki_tab.py", [
    ("self.setWindowTitle('Wiki')", "self.setWindowTitle(_('Wiki'))"),
])

patch("components/example_browser.py", [
    ('self.setWindowTitle("GRC Examples")',
     'self.setWindowTitle(_("GRC Examples"))'),
])

patch("components/dialogs.py", [
    ('self.setWindowTitle("Errors and Warnings")',
     'self.setWindowTitle(_("Errors and Warnings"))'),
    ('QPushButton("Open in Editor")', 'QPushButton(_("Open in Editor"))'),
    ('QPushButton("Choose Editor")', 'QPushButton(_("Choose Editor"))'),
])

patch("components/preferences.py", [
    ('self.setWindowTitle("GRC Preferences")',
     'self.setWindowTitle(_("GRC Preferences"))'),
    ("self.tab_widget.addTab(rt_tab, 'Runtime')",
     "self.tab_widget.addTab(rt_tab, _('Runtime'))"),
])

patch("components/oot_browser.py", [
    ('self.setWindowTitle("GRC OOT Modules")',
     'self.setWindowTitle(_("GRC OOT Modules"))'),
])

patch("components/undoable_actions.py", [
    ("self.setText('Rotate')", "self.setText(_('Rotate'))"),
    ("self.setText('Move')", "self.setText(_('Move'))"),
    ("self.setText('Enable')", "self.setText(_('Enable'))"),
    ("self.setText('Disable')", "self.setText(_('Disable'))"),
    ("self.setText('Bypass')", "self.setText(_('Bypass'))"),
    ("self.setText('New')", "self.setText(_('New'))"),
    ("self.setText('Delete')", "self.setText(_('Delete'))"),
    ("self.setText(f'{c_block.name} block: Change properties')",
     "self.setText(f'{c_block.name} ' + _('block: Change properties'))"),
    ("self.setText(f'Toggle bus {direction}')",
     "self.setText(_('Toggle bus {direction}').format(direction=direction))"),
])

patch("components/canvas/block.py", [
    ('example_action = QAction("Examples...")',
     'example_action = QAction(_("Examples..."))'),
])

patch("grc.py", [
    ("import os\n", "import os\nimport sys\n"),
    ("        QtWidgets.QApplication.__init__(self, settings.argv)\n",
     "        QtWidgets.QApplication.__init__(self, settings.argv)\n\n"
     "        # Load Qt's own translation (standard buttons, file dialogs, ...)\n"
     "        self._qt_translator = QtCore.QTranslator()\n"
     "        _qt_tr_path = os.path.join(os.path.dirname(sys.executable),\n"
     "                                   'Library', 'translations')\n"
     "        if self._qt_translator.load(QtCore.QLocale.system(), 'qt', '_', _qt_tr_path):\n"
     "            self.installTranslator(self._qt_translator)\n"),
])

print("全部完成")
