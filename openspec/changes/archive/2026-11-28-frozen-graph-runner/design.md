# Design

## Context

见 `proposal.md` 的 Why。行为见 `specs/packaged-graph-run/spec.md`。

`packaging/entry.py` 现在一律调用 `run()`，从而创建窗口。`packaging/graphcanvas.spec` 把 `langgraph` 排除在外，并且 `console=False`。窗口在 `graphcanvas/window.py` 里用 `sys.executable -m graphcanvas.runner` 启动运行器；`packaged_launch()` 为真时直接拒绝。`graphcanvas/runner.py` 的 `load_user_graph` 会 `chdir` 到文件目录，并把该目录插进 `sys.path`。

`node-state-run` 已实现且未归档。本设计不改那个变更目录。它里面「打包后不得运行」不再有效。

## Goals / Non-Goals

**Goals:**

- 选择运行器命令和「缺的是哪个模块」可以不打包就测试。真正的 exe 只做一次冒烟。
- 运行器子进程在导入 PySide6 之前就进入 `runner.main`。

**Non-Goals:**

- 不把用户文件所在目录的其他包打进 exe。
- 不改断点、单步、检查点和 state 面板的协议。
- 不把 `console` 改成有黑窗口。协议仍走子进程的 stderr。

## Decisions

### 1. 打包入口先看参数，再决定开不开窗口

`packaging/entry.py` 在导入 Qt 之前检查参数。参数里有 `--runner` 时调用 `graphcanvas.runner.main` 并退出。否则才 `run()`。`graphcanvas/__main__.py` 仍只打开窗口，源码方式继续用 `python -m graphcanvas`。

不用 `multiprocessing`。窗口用 `QProcess` 启动，所以不需要 `freeze_support`。

备选：子进程仍执行 `python -m`。打包后没有那个解释器，这正是现在被拒绝的原因。

### 2. 命令按是否打包分成两种

纯函数返回要启动的参数：

| 启动方式 | 参数 |
|---|---|
| 打包后 | `[exe, "--runner"]` |
| 源码 | `[python, "-m", "graphcanvas.runner"]` |

窗口删掉 `packaged_launch()` 那段拒绝。`_begin` 在其余检查通过后直接按上表启动。现有「打包后不能运行」的窗口测试改成：打包标志为真时，发出的命令是 `--runner`，而不是空命令。

备选：两种方式都用 `--runner`。源码入口不是 `entry.py`，`python -m graphcanvas --runner` 今天不会进运行器。保持 `-m graphcanvas.runner` 能让现有运行器测试不动。

### 3. 只按路径加载那一个文件

`load_user_graph` 保留 `chdir` 到文件目录，删掉 `sys.path.insert`。`spec_from_file_location` 仍按绝对路径加载这一个文件。旁边的 `helper.py` 因此不会被找到。

`ModuleNotFoundError` 时，`error` 事件的 `message` 写缺少的模块名，traceback 仍附上。窗口沿用现在的失败显示，不另做一种对话框。

备选：继续把目录放进 `sys.path`，只在文档里说「先别导入别的文件」。那样单个文件的限制不会成立，旁边模块会被悄悄导入。

### 4. 从排除列表拿掉 langgraph，缺什么再补隐藏导入

`packaging/graphcanvas.spec` 的 `excludes` 去掉 `"langgraph"`。不预先手写整棵 langchain 的隐藏导入。打包后的冒烟若因某个模块没被收进来而失败，把那个模块名加进 `hiddenimports`，直到示例图能跑完。不把这次失败当成另一种产品行为。

备选：排除列表不动，运行时再去找系统里的 langgraph。那又回到方案 B，和「exe 自己当运行器」冲突。

## Risks / Trade-offs

- [窗口子系统的子进程没有控制台，协议写到 stderr 可能丢] → 冒烟要看到最终 state，而不只是进程退出码。丢了就在同一次实现里改启动方式，不改规格。
- [langgraph 的依赖没被分析全，包能编过但运行导入失败] → 隐藏导入按冒烟报出的模块名补，不一次性猜测。
- [去掉 `sys.path` 后，源码方式也不能再导入旁边模块] → 这是本变更的范围。节点函数仍写在被打开的那一个文件里。
- [旧的 `dist/graphcanvas` 仍会拒绝运行] → 必须按新的 spec 重新打包。不把旧目录当成验收对象。
- [现有测试把打包启动当成拒绝] → 改那一个用例的期望。其余运行器测试仍用 `python -m graphcanvas.runner`。

## Migration Plan

没有数据要迁。发布时用新的 `dist/graphcanvas/` 整夹替换旧的。若要退回：把 `langgraph` 放回 `excludes`，恢复打包后的拒绝，并恢复把文件目录加入 `sys.path`。

## Open Questions

无。运行器参数、源码仍用 `-m`、以及不把文件目录放进 `sys.path`，都已经写进上面的决定。
