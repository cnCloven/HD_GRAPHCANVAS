# Design

## Context

见 `proposal.md` 的 Why。行为见 `specs/graph-file-open/spec.md`。

当前 `graphcanvas/app.py` 的 `run()` 用 `locate_graph` 读 `langgraph.json`，失败就退出，成功才构造 `MainWindow(source_path, variable, text, parsed)`。`parse_graph(source, variable)` 只认调用方给出的那个编译结果变量。画板 `GraphCanvas` 没有接受文件拖放，窗口也没有「打开」菜单。未保存关闭已经有保存、丢弃、取消三个选择。

## Goals / Non-Goals

**Goals:**

- 启动路径和载入路径分开：启动只创建空窗口，载入才读文件、选择编译结果变量、再交给现有的解析和画布。
- 拖放只挂在画板上，避免和编辑器里的文字拖放混在一起。
- 选择编译结果变量的规则可以不启动 Qt 就测试。

**Non-Goals:**

- 不改节点拖动、边跟随、函数跳转和条件边的规则。
- 不恢复用 `langgraph.json` 自动打开，也不做「最近文件」。
- 不为空白画板做「另存为」。没有载入文件时，保存只提示，不弹出保存对话框。
- 不把 `locate.py` 删掉。它只是不再出现在启动路径上。

## Decisions

### 1. `run()` 永远打开空窗口

`run()` 不再调用 `locate_graph`，也不再扫描当前目录和 exe 目录。直接创建 `QApplication` 和一个没有源码路径的 `MainWindow`。因此没有 `langgraph.json`、或其中有多个入口时，程序都不会退出。

备选：启动时如果旁边正好有 `langgraph.json` 就自动打开。这和「默认空白」冲突，打包后双击仍会绑死在 exe 旁边的那一份配置上。

### 2. 编译结果变量按「graph，否则唯一」决定

在 `parse.py` 增加一个纯函数，只看模块级的 `名字 = 调用.compile()`。调用方必须是同一模块里赋过 `StateGraph(...)` 的名字。规则：

- 有名为 `graph` 的结果就用它，即使还有别的 `compile()`。
- 否则恰好一个结果时用那一个，所以 `diagram = builder.compile()` 也能画。
- 零个或不止一个且都不是 `graph` 时，返回无法识别。载入方仍把全文放进编辑器，画布沿用现在的「无法识别构建器」提示，不猜节点。

这和现在的 `parse_graph(source, variable)` 衔接：先选出 variable，再调用它。不执行文件。

备选：只接受名为 `graph` 的变量。用户拖进来的文件不一定沿用 `main.py` 的名字，唯一的 `compile()` 足够安全。备选：让用户再选一次变量名。空白画板的目标是少一步，多个结果时拒绝比再弹一个框更符合现有「无法识别」的做法。

### 3. 画板接收文件，编辑器不接收

`GraphCanvas` 的视图 `setAcceptDrops(True)`。`dragEnter` 只在 MIME 里恰好有一个本地路径、且扩展名是 `.py`（忽略大小写）时接受。`drop` 把该路径交给窗口的载入函数。零个、多个，或扩展名不是 `.py`，都不接受为载入，并在状态栏说明原因。编辑器保持默认，不打开文件拖放。

菜单放在「文件」下，动作为「打开」，快捷键用 `QKeySequence.StandardKey.Open`（Ctrl+O）。对话框过滤器是 `Python (*.py)`。用户取消则什么都不做。

备选：整个窗口都能拖。编辑器区域掉进去一份文件，会和「把路径当作文本插入」混在一起，所以只开放画板。

### 4. 替换文件前复用未保存询问

载入新文件前，若编辑器文本不等于上次载入的文本，调用现有的保存、丢弃、取消询问。取消则不读新文件。丢弃或保存成功后再读。读盘失败时不替换编辑器和画布，状态栏说明原因。

空白状态下 `source_path` 为空。保存时若为空，状态栏显示「尚未打开文件」，不创建文件。载入成功后，`layout.json` 仍写在该 `.py` 的同目录，和现在一样。

## Risks / Trade-offs

- [旧的 `test_cli.py` 断言缺少或多入口的 `langgraph.json` 会非零退出] → 改成断言进程打开后仍在运行，且没有因为配置退出。`locate_graph` 自己的单元测试保留。
- [拖放在离屏环境里不容易用真实鼠标完成] → 路径判断做成纯函数，用 `unittest` 覆盖一个 `.py`、多个文件、非 `.py`。窗口只把判断结果接到 `dropEvent`。
- [用户以为拖到编辑器也能打开] → 规格已排除。状态栏只在拖到画板且被拒绝时提示。
- [已打好的 exe 仍是旧的启动逻辑] → 改完 `app.py` 后用现有 `packaging/graphcanvas.spec` 重新打包，否则双击还是会因缺少 `langgraph.json` 退出。

## Migration Plan

没有数据要迁。已经写在图源码旁边的 `layout.json` 在该文件再次被拖入后继续使用。若要退回自动打开，恢复 `run()` 里对 `locate_graph` 的调用即可。发布给没有 Python 的电脑时，用新的 `dist/graphcanvas/` 整夹替换旧的。

## Open Questions

无。编译结果变量的选择规则已经写进规格，不再留到实现时决定。
