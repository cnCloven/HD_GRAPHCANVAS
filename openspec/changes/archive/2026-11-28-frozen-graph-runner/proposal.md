# Proposal

## Why

打包后的程序现在直接拒绝运行图，因为 `sys.executable` 是 exe，而运行器要靠 `python -m` 另起一个解释器。双击使用时没有那个解释器，单个 `.py` 的图也跑不起来。

## What Changes

- **BREAKING** 打包后的程序不再拒绝运行。它再次启动自己作为运行器，在打开窗口之前进入运行器，不另找 `python.exe`。
- 打包时把 `langgraph` 打进程序。运行器只导入用户打开的那一个 `.py`，不把该文件所在目录放进模块搜索路径。
- 这个文件导入了程序里没有的模块时，运行失败并说明缺少的模块名。窗口保持打开，不出现第二个窗口。
- 断点、单步、只读 state、载入文件时不执行，这些行为不变。
- 不修改 `node-state-run` 的变更文件。其中「打包后的程序不得运行图」被本变更取代，实现时不要再遵守那条。
- 不支持节点函数来自其他文件，也不支持 `numpy` 这类没有打进包的第三方库。

## Capabilities

### New Capabilities

- `packaged-graph-run`: 打包后的程序用自身运行已经载入的单个 Python 图文件，导入缺失时说明原因。

### Modified Capabilities

- 无。`openspec/specs/` 里没有已归档的运行规格。`graph-canvas`、`graph-file-open`、`node-source-editor` 的要求不变。

## Impact

- `packaging/entry.py` 在创建窗口之前区分界面和运行器。`packaging/graphcanvas.spec` 不再排除 `langgraph`。
- `graphcanvas/window.py` 在打包状态下启动的是带运行器参数的同一个 exe，并去掉「打包后不能运行」的拒绝。
- `graphcanvas/runner.py` 仍按路径加载那一个文件，但不再把所在目录加入 `sys.path`。`requirements.txt` 仍包含 `langgraph`。
- 需要重新打包后，`dist/graphcanvas/graphcanvas.exe` 才能跑图。源码方式 `python -m graphcanvas` 继续可用。
