# Tasks

## 1. 空白启动

- [x] 1.1 `run()` 不再读取 `langgraph.json`，直接打开空窗口。验收：改写 `tests/test_cli.py`，在没有 `langgraph.json` 的临时目录和含有两个入口的目录里分别启动，进程保持运行且退出码不是因为「无法定位」；`python -m unittest tests.test_cli` 通过。
- [x] 1.2 空窗口不创建文件、不画出节点。验收：离屏创建一个没有源码路径的 `MainWindow`，画布节点为空，编辑器文本为空；临时目录在显示窗口后没有新的 `.py` 或 `layout.json`。把该检查放进 `tests/test_blank_window.py`，`python -m unittest tests.test_blank_window` 通过。

## 2. 选择编译结果

- [x] 2.1 按「有 `graph` 用 `graph`，否则仅有一处 `compile()` 就用那一处」选出变量，再交给现有 `parse_graph`。验收：`python -m unittest tests.test_graph_variable` 通过，覆盖名为 `graph`、唯一的 `diagram`、两个都不是 `graph`、以及模块级副作用文件不被创建。
- [x] 2.2 无法唯一确定时仍显示全文，画布不猜节点。验收：用含两处 `compile()` 的临时文件载入空窗口后，编辑器等于文件全文，画布没有节点且提示无法识别构建器；该检查在 `tests/test_blank_window.py` 中通过。

## 3. 载入与未保存

- [x] 3.1 载入一个 `.py` 后编辑器显示全文，画布使用选出的变量。验收：把 `tests/fixtures.py` 的 `SAMPLE` 写到临时文件再载入，画布含 `greet` 且不含函数名 `greet_node`；`python -m unittest tests.test_blank_window` 通过。
- [x] 3.2 已有未保存修改时，载入另一份文件前询问保存、丢弃、取消。验收：同一测试文件里，修改文本后以「取消」载入第二份文件，编辑器仍是修改后的文本且第一份文件字节不变；以「丢弃」载入后窗口显示第二份文件，第一份文件字节仍不变。
- [x] 3.3 没有载入文件时保存不创建文件。验收：空窗口执行保存后，临时目录没有新文件，状态栏含「尚未打开文件」；`python -m unittest tests.test_blank_window` 通过。

## 4. 菜单和拖入画板

- [x] 4.1 把拖放路径分成「恰好一个 .py」和拒绝两类，扩展名忽略大小写。验收：`python -m unittest tests.test_drop` 通过，覆盖一个 `.py`、一个 `.PY`、一个非 `.py`、两个 `.py`、一个 `.py` 加一个其他文件。
- [x] 4.2 画板按 4.1 的结果载入或拒绝，编辑器不接受文件拖放。验收：离屏向画板视图发送恰好一个 `.py` 的放下事件后，编辑器出现该文件全文；发送两个 `.py` 时内容不变且状态栏说明一次只能打开一个文件；`tests/test_blank_window.py` 覆盖这两步。
- [x] 4.3 增加「文件 → 打开」和 Ctrl+O。验收：窗口存在文本为「打开」的动作，快捷键为系统的 Open；选择结果为空时不改变当前文本，选择一个 `.py` 路径时与拖入画板的载入结果相同。`python -m unittest tests.test_blank_window` 通过。

## 5. 串起来核对

- [x] 5.1 用打包后的 exe 确认空白启动。验收：在仓库根目录执行 `python -m PyInstaller packaging/graphcanvas.spec` 成功后，于一个没有 `langgraph.json` 的目录启动 `dist/graphcanvas/graphcanvas.exe`（`QT_QPA_PLATFORM=offscreen`，且 PATH 中不含 Python），进程保持运行，该目录不出现新的 `.py`；然后结束该进程。
- [x] 5.2 确认旧的解析测试没有被启动规则带坏。验收：`python -m unittest discover -s tests` 通过，且 `git diff -- main.py` 为空。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
