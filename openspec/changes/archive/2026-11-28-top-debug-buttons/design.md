# Design

## Context

见 `proposal.md` 的 Why。行为见 `specs/debug-controls/spec.md`。

`MainWindow` 的主工具栏在 `addToolBar("main")`，目前只有「保存」和「重新排列」。四个调试按钮在 `_build_run_bar()` 里，跟在中央分割器（画布 | 源码）下面，和初始 state、state 显示、运行输出叠在同一块。按钮是局部变量，没有按运行状态显隐。

`step_graph` 在未停下时会走 `_begin(step=True)`，所以空闲时按单步会另起一次「每步都停」的运行。`continue_graph` 在未停下时已经直接返回。`tests/test_run_window.py` 的 `ResumeTests.test_step_and_continue_ignore_the_state_view` 依赖单步来启动。

## Goals / Non-Goals

**Goals:**

- 显隐只看运行进程是否存活：`_process_alive()` 为真则隐藏运行、显示其余三个；否则相反。
- 单步与继续共用「已停下且进程仍在」这一个条件，不满足就返回，不再调用 `_begin`。

**Non-Goals:**

- 不规定底部区域的排布。按钮从底部行移到顶部后，底部余下内容保持现状，不作为本变更的要求。
- 不改启动命令、断点名单，也不改 runner 协议。
- 不把保存、重新排列做成随运行显隐。

## Decisions

### 1. 按钮放进已有的主工具栏，用显隐而不是拆掉再建

四个 `QPushButton` 在「重新排列」之后加进 `addToolBar("main")` 那条栏，前面加一个分隔。按钮挂在窗口上，以便切换 `setVisible`。它们从现在的底部按钮行移走；底部余下内容如何排列不在本变更里规定，实现时保持现状。

隐藏而不是 `removeWidget`：工具栏在下次布局时会收起隐藏项，控件树里按钮还在，现有「按文字找按钮」的测试不用改成找动作。

备选：在分割器上方再加一条横栏。那不是「保存」「重新排列」所在的那一条，和规格不符。备选：改成 `QAction`。测试和点击都要换一套，没有额外行为。

### 2. 进程存活与否是唯一的显隐条件

新增一次同步：存活则运行不可见、单步/继续/停止可见，否则反过来。调用点是显隐可能变化的地方：

- 窗口建好后（初始为只显示运行）
- `_launch` 末尾（`self.proc` 已接上；`_launch` 开头的 `_stop_process` 先同步也无妨，返回事件循环前会被末尾那次盖住）
- `_stop_process` 的两条路径（本来就没有进程，以及杀掉之后）
- `_on_finished` 把 `self.proc` 置空之后

`paused` / `done` / `error` 事件不单独切换按钮。停下时进程还在，应继续显示单步、继续、停止。结束事件先到、进程尚未退出的一小段仍算存活；进程退出后由 `_on_finished` 回到只显示运行。

拒绝启动（没文件、无法识别、JSON 不是对象、取消保存）都在 `_launch` 之前返回，不调用同步，按钮保持只显示运行。

备选：用 `paused` 决定显隐。那样运行途中未停下时会回到「运行」，用户可以再按运行把当前进程换掉，和「点击运行后运行消失」相反。

### 3. 单步不再启动

`step_graph` 改成与 `continue_graph` 相同的守卫：不是「已停下且进程仍在」就返回。停下后的 `_resume(step=True)` 保持原样。因此空闲时单步不会发出 `start`，运行中途未停下时也不会 `_stop_process` 再 `_begin`。

`test_step_and_continue_ignore_the_state_view` 不再用单步启动。改为先在 `greet` 上打断点再 `run_graph`，等停下后仍用单步、继续去断言 `resume` 不读取 state 显示。`start` 的 `interrupt_before` 变成该断点，不再是全部普通节点；那条断言属于被去掉的启动方式，不保留。

备选：运行按钮在空闲时弹出「一直跑 / 单步跑」。规格只要一个运行按钮，不增加入口。

## Risks / Trade-offs

- [结束事件已到但进程还没退出，按钮仍是单步/继续/停止] → 规格按进程是否存活判断。`_on_finished` 置空 `proc` 后立刻同步，这段时间只到进程退出为止。
- [工具栏里隐藏的按钮仍占位] → 用 `setVisible(False)`，不用禁用。验收看按钮是否可见，以及它和保存、重新排列是否在同一条 `windowTitle` 为 `main` 的工具栏。
- [单步不能再从头一步一步启动] → 这是规格里的破坏性变更。要单步看每个节点，先运行并靠断点停下，再单步。
- [`test_continue_does_nothing_until_paused` 已断言空闲单步不发命令] → 守卫收紧后该用例仍然成立，保留。

## Migration Plan

没有要迁移的数据或配置。若要退回：按钮放回 `_build_run_bar()` 的按钮行，去掉显隐同步，并让 `step_graph` 在未停下时重新调用 `_begin(step=True)`。

## Open Questions

无。按钮所在的栏、显隐条件，以及单步不再启动，都已经写进上面的决定。
