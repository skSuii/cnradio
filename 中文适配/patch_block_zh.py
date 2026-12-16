# -*- coding: utf-8 -*-
"""汉化模块库显示：

- 左侧模块库的分类名、模块名（中文为主，保留英文原名）
- 画布上模块方框里显示的名称
- 模块属性对话框的标题

可重复运行：已经打过补丁的条目会被跳过。
"""
import pathlib

SRC = pathlib.Path(
    r"C:\Users\14853\Documents\radio\gnuradio-env\Lib\site-packages\gnuradio\grc\gui_qt"
)

ZH_DISPLAY = '''# -*- coding: utf-8 -*-
"""模块库/属性/端口的显示辅助函数（中文为主，保留英文原名）。"""
import builtins


def translate(text):
    """用 GRC 已安装的 gettext 翻译；没有语言包时原样返回。"""
    func = getattr(builtins, "_", None)
    return func(text) if func else text


def block_label(name):
    """返回“中文 (English)”形式的模块名；没有译文时返回原名。"""
    translated = translate(name)
    if translated == name:
        return name
    return f"{translated} ({name})"


def category_label(name):
    """分类名只显示中文（没有译文时返回原名）。"""
    return translate(name)


def param_label(name):
    """参数（属性）名的显示文字。"""
    return translate(name)


def port_label(name):
    """画布上端口名的显示文字。"""
    return translate(name)


def option_label(label):
    """下拉框选项的显示文字。"""
    return translate(label)
'''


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
    for old, new in ops:
        if new in s:
            continue  # 已经打过补丁
        n = s.count(old)
        if n == 1:
            s = s.replace(old, new)
        else:
            raise SystemExit(f"{rel}: 期望 1 处 {old!r}，实际 {n} 处")
    if s != original:
        write(p, s)
        print(f"已修改 {rel}")
    else:
        print(f"无需修改 {rel}")


# ------------------------------------------------------------ 辅助模块
helper = SRC / "zh_display.py"
if not helper.exists() or read(helper) != ZH_DISPLAY:
    write(helper, ZH_DISPLAY)
    print("已写入 zh_display.py")
else:
    print("无需修改 zh_display.py")

# ------------------------------------------------------------ 模块库
patch("components/block_library.py", [
    ("from .. import base\nfrom .canvas.block import Block",
     "from .. import base\nfrom ..zh_display import block_label, category_label\nfrom .canvas.block import Block"),
    # Wiki 链接用英文原名，而不是界面上显示的中文名
    ("""        label = self.model().data(self.currentIndex())
        if label in self.parent().parent()._block_tree_flat:
            prefix = str(
                self.parent().parent().platform.config.wiki_block_docs_url_prefix
            )
            self.parent().parent().app.WikiTab.setURL(
                QUrl(prefix + label.replace(" ", "_"))
            )""",
     """        label = self.model().data(self.currentIndex())
        block = self.parent().parent()._block_tree_flat.get(label)
        if block:
            prefix = str(
                self.parent().parent().platform.config.wiki_block_docs_url_prefix
            )
            self.parent().parent().app.WikiTab.setURL(
                QUrl(prefix + block.label.replace(" ", "_"))
            )"""),
    # 中文显示名也加入搜索索引（搜索框支持中英文）
    ("""                sub_tree[block.label] = block
                self._block_tree_flat[block.label] = block""",
     """                sub_tree[block.label] = block
                self._block_tree_flat[block.label] = block
                display_label = block_label(block.label)
                if display_label != block.label:
                    self._block_tree_flat[display_label] = block"""),
    # 分类名与模块名按中文显示
    ("""                if type(obj) is dict:  # It's a category
                    child_item.setText(name)""",
     """                if type(obj) is dict:  # It's a category
                    child_item.setText(category_label(name))"""),
    ("""                    if v_blocks and not name in v_blocks:
                        continue
                    else:
                        found = True
                    child_item.setText(obj.label)""",
     """                    if v_blocks and not (name in v_blocks or block_label(name) in v_blocks):
                        continue
                    else:
                        found = True
                    child_item.setText(block_label(obj.label))
                    child_item.setToolTip(obj.label)"""),
])

def normalize_import(rel, prefix, anchor, desired):
    """把某个模块的导入统一成一行（可重复运行）。"""
    p = SRC / rel
    s = read(p)
    kept = [line for line in s.splitlines(keepends=True)
            if not line.startswith(prefix)]
    index = next((i for i, line in enumerate(kept) if line.startswith(anchor)), None)
    if index is None:
        raise SystemExit(f"{rel}: 找不到导入锚点 {anchor!r}")
    kept.insert(index + 1, desired + "\n")
    new = "".join(kept)
    if new != s:
        write(p, new)
        print(f"已更新导入 {rel}")


# ------------------------------------------------------------ 画布
normalize_import(
    "components/canvas/block.py",
    "from ...zh_display import",
    "from ... import Utils",
    "from ...zh_display import block_label, option_label, param_label",
)
patch("components/canvas/block.py", [
    ("largest_width = fm.width(self.core.label)",
     "largest_width = fm.width(block_label(self.core.label))"),
    ("""        painter.drawText(
            QRectF(0, 0 - self.height / 2 + 15, self.width, self.height),
            Qt.AlignCenter,
            self.core.label,
        )""",
     """        painter.drawText(
            QRectF(0, 0 - self.height / 2 + 15, self.width, self.height),
            Qt.AlignCenter,
            block_label(self.core.label),
        )"""),
    # 模块方框里的参数行
    ("""        for key, item in self.core.params.items():
            name = item.name
            value = item.value
            if (value is not None and item.hide == "none") or (item.dtype == 'id' and self.force_show_id):""",
     """        for key, item in self.core.params.items():
            name = param_label(item.name)
            value = item.value
            if (value is not None and item.hide == "none") or (item.dtype == 'id' and self.force_show_id):"""),
    ("                value_label = item.options[value] if value in item.options else value",
     "                value_label = option_label(item.options[value]) if value in item.options else value"),
    ("""        for key, item in self.core.params.items():
            name = item.name
            value = item.value
            is_evaluated = item.value != str(item.get_evaluated())""",
     """        for key, item in self.core.params.items():
            name = param_label(item.name)
            value = item.value
            is_evaluated = item.value != str(item.get_evaluated())"""),
    ("                display_value += item.options[value] if value in item.options else value  # TODO: pretty_print",
     "                display_value += option_label(item.options[value]) if value in item.options else value  # TODO: pretty_print"),
])

# ------------------------------------------------------------ 端口名
normalize_import(
    "components/canvas/port.py",
    "from ...zh_display import",
    "from ... import Constants",
    "from ...zh_display import port_label",
)
patch("components/canvas/port.py", [
    ("self.width = max(15, self.fm.width(self.core.name) * 1.5)",
     "self.width = max(15, self.fm.width(port_label(self.core.name)) * 1.5)"),
    ("""            if self.core._dir == "sink":
                if block_rotation == 180:
                    painter.drawText(QRectF(max(0, self.width - 15), 0, self.width,
                                     self.height), Qt.AlignCenter, self.core.name)
                else:
                    painter.drawText(QRectF(-max(0, self.width - 15), 0, self.width,
                                     self.height), Qt.AlignCenter, self.core.name)
            else:
                painter.drawText(QRectF(0, 0, self.width, self.height), Qt.AlignCenter, self.core.name)""",
     """            label = port_label(self.core.name)
            if self.core._dir == "sink":
                if block_rotation == 180:
                    painter.drawText(QRectF(max(0, self.width - 15), 0, self.width,
                                     self.height), Qt.AlignCenter, label)
                else:
                    painter.drawText(QRectF(-max(0, self.width - 15), 0, self.width,
                                     self.height), Qt.AlignCenter, label)
            else:
                painter.drawText(QRectF(0, 0, self.width, self.height), Qt.AlignCenter, label)"""),
])

# ------------------------------------------------------------ 属性对话框
normalize_import(
    "components/dialogs.py",
    "from ..zh_display import",
    "from ..Constants import MIN_DIALOG_HEIGHT",
    "from ..zh_display import block_label, category_label, option_label, param_label",
)
patch("components/dialogs.py", [
    ('self.setWindowTitle(f"Properties: {self._block.label}")',
     'self.setWindowTitle(_("Properties") + f": {block_label(self._block.label)}")'),
    ("""            elif element.is_param:
                src = QStandardItem(element.parent_block.name)
                aspect = QStandardItem("Param '{}'".format(element.name))""",
     """            elif element.is_param:
                src = QStandardItem(element.parent_block.name)
                aspect = QStandardItem("参数 '{}'".format(param_label(element.name)))"""),
    ("""        self.edit_params = []

        self.tabs = QTabWidget()""",
     """        self.edit_params = []
        self._tab_categories = []

        self.tabs = QTabWidget()"""),
    ("""            scrollarea.setWidget(tab)
            self.tabs.addTab(scrollarea, cat)""",
     """            scrollarea.setWidget(tab)
            self._tab_categories.append(cat)
            self.tabs.addTab(scrollarea, category_label(cat))"""),
    ("                qvb.addWidget(QLabel(param.name), i, 0)",
     "                qvb.addWidget(QLabel(param_label(param.name)), i, 0)"),
    ("""                    for opt in param.options.values():
                        dropdown.addItem(opt)""",
     """                    for key, opt in param.options.items():
                        dropdown.addItem(option_label(opt), key)"""),
    ("""            else:  # Dropdown/ComboBox
                for key, val in par.param.options.items():
                    if val == par.currentText():
                        par.param.set_value(key)
        self._block.rewrite()
        self._block.validate()
        cat = self.tabs.tabText(index)""",
     """            else:  # Dropdown/ComboBox
                key = par.currentData()
                if key is None:
                    text = par.currentText()
                    key = next(
                        (k for k, v in par.param.options.items()
                         if option_label(v) == text),
                        text,
                    )
                par.param.set_value(key)
        self._block.rewrite()
        self._block.validate()
        cat = self._tab_categories[index]"""),
    ("""            else:  # Dropdown/ComboBox
                for key, val in par.param.options.items():
                    if val == par.currentText():
                        par.param.set_value(key)
        self._block.rewrite()
        self._block.validate()
        self._block.gui.create_shapes_and_labels()""",
     """            else:  # Dropdown/ComboBox
                key = par.currentData()
                if key is None:
                    text = par.currentText()
                    key = next(
                        (k for k, v in par.param.options.items()
                         if option_label(v) == text),
                        text,
                    )
                par.param.set_value(key)
        self._block.rewrite()
        self._block.validate()
        self._block.gui.create_shapes_and_labels()"""),
])

print("全部完成")
