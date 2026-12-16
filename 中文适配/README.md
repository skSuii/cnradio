# GRC 中文适配说明

本文件夹保存了这次汉化所需的源码和原始文件备份。

## 做了什么

1. **中文语言包**
   - 源文件：`build_zh.py`（内含全部翻译条目）
   - 生成的 `grc-zh_CN.po`
   - 已编译安装到：
     `gnuradio-env\Lib\site-packages\gnuradio\grc\gui_qt\resources\language\zh_CN\LC_MESSAGES\grc.mo`

2. **界面源码汉化补丁** (`patch_grc_zh.py`)
   把 GRC 界面里写死的英文改成可翻译形式，并翻译了：
   - 主窗口菜单、工具栏、停靠面板标题
   - 帮助提示、快捷键说明、参与贡献说明
   - 变量编辑器、控制台、模块库、示例浏览器等

3. **首选项翻译** (`translate_preferences.py`)
   翻译了 `available_preferences.yml` 中“首选项”对话框的条目。

4. **模块库汉化** (`patch_block_zh.py` + `block_zh.py`)
   - 左侧模块库的分类名显示为中文。
   - 模块名显示为“中文 (English)”，例如 `信号源 (Signal Source)`，
     英文原名保留，方便对照官方教程。
   - 画布上的模块名称、模块属性对话框标题同样汉化。
   - 搜索框支持中文和英文（输入“信号”或“Signal”都能找到）。
   - 显示辅助模块：`gui_qt\zh_display.py`。

5. **模块内部汉化** (`param_zh.py`，由 `build_zh.py` 写入语言包)
   - 属性对话框里的参数名、分类标签页（如“射频选项”“配置”“高级”）。
   - 下拉框选项（启用/禁用、是/否、颜色、窗函数等常见选项）。
   - 画布上模块方框里的参数行，以及输入/输出端口名（输入、输出、
     命令、PDU、频率、相位……）。
   - 参数术语按最长匹配组合翻译；只改显示文字，模块内部的参数键名
     和生成的代码保持不变。

6. **启动脚本** `启动GNU Radio.cmd`
   改为启动支持中文翻译的 Qt 界面（`--qt`）。

7. **使用指南**：`..\中文使用指南.md`

## 如何修改翻译

- 界面文字：编辑 `build_zh.py` 里的 `MESSAGES` 字典。
- 模块名/分类名：编辑 `block_zh.py` 里的 `BLOCK_LABELS` / `CATEGORIES` 字典。
- 参数名/端口名/选项：编辑 `param_zh.py` 里的 `PARAM_TERMS`、
  `PARAM_LABELS`、`PORT_LABELS`、`OPTION_LABELS`、`PARAM_CATEGORIES`。
  `build_zh.py` 会自动扫描已安装模块的 YAML 定义，为所有参数标签
  组合译文，不需要手工登记每一条。

然后运行：

```
C:\Users\14853\Documents\radio\gnuradio-env\python.exe build_zh.py
```

如果修改了源码补丁脚本，再运行对应的 `patch_*.py`（可重复运行，已打过的补丁会自动跳过）。

## 如何恢复原样

1. 把 `backup\` 里的文件复制回原位置（文件名中的 `_` 对应目录分隔符，
   例如 `components_window.py` → `gui_qt\components\window.py`）。
2. 删除 `gui_qt\resources\language\zh_CN` 文件夹。
3. 删除 `gui_qt\zh_display.py`（模块库汉化新增的文件）。
4. 把 `启动GNU Radio.cmd` 最后的 `--qt` 去掉（恢复 GTK 界面）。
