# Proposal

## Why

现在一启动就按当前目录的 `langgraph.json` 打开图，没有这份文件就直接退出。打包后的程序要在任意目录双击使用，应该先给出一张空白画板，再由用户自己把 `.py` 放进来。

## What Changes

- **BREAKING** 启动时不再读取 `langgraph.json`，也不再因为找不到它而退出。窗口打开后画布和编辑器都是空的，不创建新文件。
- 把 `.py` 文件拖进画板后，载入该文件：编辑器显示全文，画布画出其中的静态图。
- 菜单「文件 → 打开」和 Ctrl+O 弹出文件选择框，只可选 `.py`，选中后按同样的规则载入。
- 当前已有未保存修改时，再次拖入或打开另一份文件前，先问保存、丢弃或取消。
- 非 `.py`、或一次拖入多个文件时不替换当前内容，并说明原因。

## Capabilities

### New Capabilities

- `graph-file-open`: 以空白画板启动，并通过拖入画板或 Ctrl+O 载入用户选择的一份 Python 图源码。

### Modified Capabilities

- 无。`openspec/specs/` 里还没有已归档的规格。未归档变更 `langgraph-node-canvas` 里「必须打开 `langgraph.json` 入口」的要求被本变更取代，实现时不要再遵守那条启动规则。

## Impact

- `graphcanvas/app.py` 的 `run()` 不再调用 `locate_graph`。找不到 `langgraph.json` 时仍然打开窗口。
- `graphcanvas/window.py` 增加空窗口、菜单、Ctrl+O，以及画板的拖放。保存、跳转、拖动节点的行为保持不变，只是作用在用户载入的那份文件上。
- `tests/test_cli.py` 里「多个入口就退出」的用例要改成：没有 `langgraph.json` 时窗口仍然出现。
- 不改解析规则本身：仍然不执行源码。文件里没有名为 `graph` 的编译结果、也没有唯一的 `compile()` 赋值时，编辑器照常显示文件，画布说明无法识别构建器。
- 不新增运行依赖。exe 需要按同一规则重新打包后，双击才是空白画板。
