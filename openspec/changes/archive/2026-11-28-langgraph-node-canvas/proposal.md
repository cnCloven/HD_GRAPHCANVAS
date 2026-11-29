# Proposal

## Why

LangGraph 的图写在 Python 里，节点名和函数名可以不一致，现有的 `langgraph dev` / Studio 只能看图和跑图，不能在一张图上点到对应函数并就地修改。单人在本机改这种小图时，再套浏览器或打包桌面壳都是多余开销。

## What Changes

- 新增一个 PySide6 桌面窗口：左侧画布显示当前图的节点和边，右侧用同一个文本框显示整份图源码。
- 从图源码解析 `add_node` / `add_edge` / `add_conditional_edges`。节点名按 `add_node` 的绑定找到函数，不按名字猜测。
- 拖动节点只更新坐标；连着的边在画面上重画。不改写 `add_edge`。坐标写入图源码旁边的 `layout.json`。
- 点击节点时，编辑器跳到该节点所绑定函数并标出函数体。保存写回这份源码文件。
- 不做代码补全，不解析条件边的跳转目标，不打开其他文件里的函数，不支持 `lambda` / `partial` 的跳转（只提示）。
- 不打包 exe，不提供局域网协作。用项目虚拟环境里的 `python` 启动。

## Capabilities

### New Capabilities

- `graph-canvas`: 从一份图源码画出节点和边，拖动节点时边跟随，并把坐标记在 `layout.json`。
- `node-source-editor`: 在同一窗口编辑整份图源码，点击节点跳到对应函数，保存写回该文件。

### Modified Capabilities

- 无。当前没有已发布的 spec。

## Impact

- 新增桌面程序代码（与现有 `main.py` 图定义分开）。`main.py` 继续作为验收用的示例图，其运行行为不变。
- 启动不读取 `langgraph.json`。空白画板、拖入 `.py` 和 Ctrl+O 载入由变更 `blank-canvas-open-file` 负责。本变更只画用户已经载入的那份源码。
- 新增运行依赖 PySide6。不引入前端构建、Electron 或网络服务。
- 首次拖动后，在图源码同目录生成 `layout.json`。该文件只存坐标，不是图结构的真相。
