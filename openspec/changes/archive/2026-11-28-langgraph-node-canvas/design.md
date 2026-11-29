# Design

## Context

见 `proposal.md` 的 Why。仓库里已经有一张模块级示例图：`langgraph.json` 的 `graphs.simple` 指向 `./main.py:graph`。`main.py` 用 `add_node("greet", greet_node)` 这种「节点名 ≠ 函数名」的写法，`graph.invoke` 放在 `if __name__ == "__main__"` 里。当前没有依赖清单，也没有图形界面代码。

行为契约在 `specs/graph-canvas/spec.md` 和 `specs/node-source-editor/spec.md`。本文件只记录实现选择。

## Goals / Non-Goals

**Goals:**

- 一个 Python 进程里的 PySide6 窗口完成画布和编辑。
- 图结构只来自语法树，画布逻辑（解析、坐标、跳转范围）可以不启动 Qt 就测试。
- 拖动时只重画与该节点相连的边，松手后才写 `layout.json`。

**Non-Goals:**

- 不导入、不执行图源码，因此也不调用 LangGraph 的 `get_graph()`。
- 不实现代码补全、颜色高亮以外的编辑器能力。语法上色只为了可读，失败时可以退回纯文本。
- 不跟随 `import` 打开其他文件，不计算条件边目标，不把拖动写回 `add_edge`。
- 不打包 exe，不做多图选择界面。

## Decisions

### 1. 用 PySide6，画布与编辑器分在两个控件里

主窗口水平分割：左侧 `QGraphicsView`，右侧 `QPlainTextEdit`。节点是 `QGraphicsItem`，边是保存两端节点引用的 `QGraphicsPathItem`。节点位置变化时，只让它连接的边按两端端口重算三次贝塞尔曲线。

选择 PySide6 而不是网页或 Electron：单人、文件在本机、不需要安装另一台机器就能打开。选择 `QPlainTextEdit` 而不是把函数摘进独立缓冲：点击节点只移动光标和选区，未保存的修改自然留在同一份文本里。

备选：React Flow 加本地服务。协作取消之后，服务和浏览器都是额外进程。备选：QScintilla。补全不在范围内，普通文本框足够。

### 2. 只解析「编译结果变量」所用的那个 builder

已载入的文件由变更 `blank-canvas-open-file` 选出编译结果变量：优先名为 `graph`，否则仅有的一处 `compile()`。本变更用标准库 `ast` 读取该文件，找到把这个变量赋成 `builder.compile()` 的语句，再沿赋值找到 `builder = StateGraph(...)` 的名字。只收集这个名字上的 `add_node`、`add_edge`、`add_conditional_edges` 调用。

这样不会把文件里其他例子或函数中的调用画进来。`START` / `END` 是调用参数里的名字，画成节点，不查找函数。启动时不读 `langgraph.json`，多个入口也不再导致退出。`locate.py` 可以留下，但不再位于启动路径上。

备选：导入模块再读 `graph.get_graph()`。和「不执行图源码」冲突，而且节点函数被包装后不容易回到源码行号。备选：扫全文件所有 `add_node`。示例一多就会画错对象。

### 3. 跳转表在解析时算好，不在点击时猜

每个 `add_node` 的第二个参数单独分类：

| 语法 | 结果 |
|---|---|
| 本文件里的 `FunctionDef` 名字 | 记录起止行（含装饰器所在行到 `end_lineno`） |
| `import` / `from` 引进的名字，或属性访问 | 「其他文件」，不打开 |
| `lambda`、`partial(...)` 或其他调用 | 「没有函数体」 |
| `START` / `END` | 不是 `add_node` 绑定，点击不移动光标 |

点击节点时用这份表设置 `ExtraSelection` 并 `ensureCursorVisible`。保存是把文本框全文写回源码路径，然后重新解析。语法错误时保留上一份成功的图模型，文本框继续可编辑，画布显示无法识别。

### 4. `layout.json` 只是坐标，松手才写

路径是图源码同目录的 `layout.json`。形状：

```json
{
  "nodes": {
    "START": { "x": 0, "y": 0 },
    "greet": { "x": 0, "y": 140 }
  }
}
```

键是画布上的节点名。缺键的节点按从 `START` 出发的边分层，纵向排开，间距大于节点高度。多余的键忽略。拖动过程中只改画面，`mouseRelease` 时写文件。写失败则在窗口里说明，不改源码。

默认不监听外部对 `main.py` 的修改。用户在本窗口保存后才重新解析。

### 5. 程序放在 `graphcanvas/`，用 `python -m graphcanvas` 启动

`python -m graphcanvas` 打开的是空白窗口，不从当前工作目录读 `langgraph.json`。载入 `.py` 的方式见变更 `blank-canvas-open-file`。新增 `requirements.txt`，只声明 `PySide6`。解析、布局和跳转范围是纯函数，用标准库 `unittest` 测，测试夹具复制 `main.py` 的结构，不依赖显示，也不把测试框架写进 `requirements.txt`。窗口行为（拖动、跳转、保存询问）按 `tasks.md` 的手工验收在本机窗口上确认。不把 PyInstaller 放进任何步骤。

## Risks / Trade-offs

- [只靠语法树，看不到循环里动态 `add_edge`] → 第一版明确只画静态调用。验收图是 `main.py` 这种直接写在模块里的图。动态图会少边，窗口不假装自己执行过代码。
- [builder 被改名或 `compile()` 包了一层] → 找不到从选出的编译结果变量到 `StateGraph` 的赋值时，报告无法识别构建器，编辑器仍打开该文件。
- [`layout.json` 和源码分开，复制项目时可能漏带坐标] → 漏带只影响位置，不影响图结构；缺坐标走默认布局。
- [保存会覆盖磁盘上的整文件] → 关闭前询问未保存修改。保存前不另做备份；这个目录已在 git 里，回退靠版本管理。
- [Qt 手工验收无法在无显示环境自动重放] → 能纯函数化的行为全部用 `unittest`。窗口验收写明操作和期望，不引入 pytest-qt 作为完成条件。
- [语法上色增加一点代码] → 上色器只读 token，不挂补全。上色出错时文本框仍可用，不影响验收。

## Migration Plan

没有旧数据要迁。实现期间不改 `main.py` 的图行为。若放弃这个工具：删除 `graphcanvas/`、`requirements.txt` 里的 PySide6，以及图源码旁边生成的 `layout.json`。`layout.json` 不进图的语义，删了下次会重新排位置。

## Open Questions

无。启动时不读 `langgraph.json`，空白画板和载入 `.py` 已交给 `blank-canvas-open-file`。
