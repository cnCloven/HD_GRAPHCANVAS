# graph-file-open Specification

## Purpose

让画布以空白状态启动，再由用户把一份 Python 图源码拖进画板，或用菜单打开。启动本身不依赖 `langgraph.json`。

## Requirements

### Requirement: Start with an empty canvas
系统启动时 SHALL 打开窗口，画布和编辑器都为空。系统 MUST NOT 读取 `langgraph.json`，MUST NOT 因为该文件缺失或含有多个入口而退出，也 MUST NOT 创建新的图源码文件。

#### Scenario: Launch without langgraph.json
- **WHEN** 当前目录没有 `langgraph.json`，用户启动程序
- **THEN** 窗口保持打开，画布上没有节点，编辑器里没有文字
- **THEN** 磁盘上不出现新的 `.py` 或 `layout.json`

#### Scenario: Launch where langgraph.json points at main.py
- **WHEN** 当前目录的 `langgraph.json` 含有 `./main.py:graph`，用户启动程序
- **THEN** 系统不打开 `main.py`，画布和编辑器仍然是空的

### Requirement: Drop one Python file onto the canvas
用户把一个 `.py` 文件拖进画板时，系统 SHALL 载入该文件的全部文本，并画出其中能识别的静态图。系统 MUST NOT 执行该文件。拖到编辑器上 MUST NOT 载入文件。

#### Scenario: Drop the sample graph file
- **WHEN** 用户把含有 `graph = builder.compile()` 以及 `add_node("greet", greet_node)` 的 `.py` 文件拖进画板
- **THEN** 编辑器显示该文件全文
- **THEN** 画布出现节点 `greet`，而不是函数名 `greet_node`

#### Scenario: Drop does not execute the file
- **WHEN** 被拖入的文件在模块级会创建标记文件
- **THEN** 该标记文件不出现，编辑器仍显示源码文本

#### Scenario: Drop onto the editor
- **WHEN** 用户把 `.py` 文件拖到编辑器而不是画板
- **THEN** 当前画布和编辑器内容保持不变

### Requirement: Choose which compiled graph a file defines
载入的文件里，系统 SHALL 使用名为 `graph` 的编译结果。没有 `graph` 时，若只有一处 `compile()` 赋值，系统 SHALL 使用那一处。这些赋值都指模块级的 `名字 = 构建器.compile()`，且构建器在同模块被赋过 `StateGraph`。

若模块级没有这种赋值，系统 SHALL 改认工厂函数：模块级函数在自身的直接语句里把 `StateGraph(...)` 赋给一个名字，并 `return` 该名字的 `.compile()`，或 `return` 事先赋好的那份编译结果。这样的函数恰好一个、且返回值没有赋给模块级名字时，使用函数名。返回值赋给名为 `graph` 的模块级名字时使用 `graph`；没有 `graph` 但只有一处这种赋值时使用那一处。只统计该函数直接语句里的 `add_node`、`add_edge` 与 `add_conditional_edges`；写在 `if` 或循环里的调用不计入。系统 MUST NOT 执行该函数。

这些工厂函数多于一个、并且没有可以唯一确定的模块级赋值时，系统 SHALL 排除被另一个工厂以该函数自己的名字调用的工厂。调用写在该工厂函数体内即可，不必是直接语句；带不带参数都算；自己调用自己不算。通过属性、赋值后的别名或其他表达式发生的调用 MUST NOT 算作这种排除。恰好剩下一个、且它的返回值没有赋给模块级名字时，使用剩下的函数名。剩下的不是恰好一个时，按无法唯一确定处理。

无法唯一确定时，系统 SHALL 仍显示文件全文，并在画布上说明无法识别构建器，且不画出猜测的节点。模块级已经有多个编译结果、且其中没有名为 `graph` 的结果时，系统 MUST NOT 改去猜工厂函数。有多处模块级工厂赋值、且其中没有名为 `graph` 的赋值时，系统 MUST NOT 改用外层工厂这条规则。

#### Scenario: The only compile result has another name
- **WHEN** 文件没有名为 `graph` 的赋值，只有 `diagram = builder.compile()`，且 `builder` 来自 `StateGraph`
- **THEN** 画布画出 `builder` 上声明的节点和普通边

#### Scenario: Two compile results and neither is named graph
- **WHEN** 文件同时有 `left = builder.compile()` 和 `right = other.compile()`，且没有名为 `graph` 的赋值
- **THEN** 编辑器显示该文件全文
- **THEN** 画布说明无法识别构建器，并且没有节点

#### Scenario: graph wins when another compile result exists
- **WHEN** 文件同时有 `graph = builder.compile()` 和 `extra = other.compile()`
- **THEN** 画布只画出 `builder` 上的节点，不画出 `other` 上的节点

#### Scenario: One function builds and returns the graph
- **WHEN** 文件没有模块级 `compile()` 赋值，只有 `def build()`：函数内 `graph = StateGraph(...)`，直接语句里有 `add_node("greeting", greeting)` 和相应 `add_edge`，并 `return graph.compile()`
- **THEN** 画布画出节点 `greeting`，以及 `START` 和 `END`
- **THEN** 该函数没有被执行

#### Scenario: Factory result is assigned to graph
- **WHEN** `def make()` 在函数内创建 `StateGraph` 并 `return builder.compile()`，模块级只有 `graph = make()`
- **THEN** 画布画出 `make` 里声明的节点

#### Scenario: Two factories and neither result is named graph
- **WHEN** 两个函数各自 `return` 自己的 `compile()`，且没有名为 `graph` 的赋值，也没有一个函数以另一个函数的名字调用它
- **THEN** 画布说明无法识别构建器，并且没有节点

#### Scenario: Outer factory calls the inner factory
- **WHEN** 文件没有模块级 `compile()` 赋值，`def inner(agent)` 在直接语句里创建 `StateGraph`、`add_node("inner_step", step)` 并 `return` 它的 `compile()`，`def build(agent=None)` 以 `inner(agent)` 调用它，再在直接语句里创建另一个 `StateGraph`、`add_node("outer_step", step)` 并 `return` 它的 `compile()`
- **THEN** 画布画出节点 `outer_step`，不画出 `inner_step`
- **THEN** 这两个函数都没有被执行

#### Scenario: A bound inner factory wins over an unbound outer factory
- **WHEN** `def inner()` 与 `def build()` 都是工厂函数，`build` 调用 `inner()`，模块级只有 `chain = inner()`，没有名为 `graph` 的赋值
- **THEN** 画布画出 `inner` 里声明的节点，不画出 `build` 里声明的节点

#### Scenario: An unrelated factory stays ambiguous
- **WHEN** 三个工厂函数里，`build` 调用 `inner`，`other` 既不调用它们、也不被它们调用，且没有模块级赋值
- **THEN** 画布说明无法识别构建器，并且没有节点

### Requirement: Open a Python file from the menu
系统 SHALL 提供「文件 → 打开」，快捷键为 Ctrl+O。该操作 SHALL 让用户选择一个 `.py` 文件，并以与拖入画板相同的规则载入。用户取消选择时，系统 MUST NOT 改变当前内容。

#### Scenario: Choose a file
- **WHEN** 用户按下 Ctrl+O 并选中一个 `.py` 文件
- **THEN** 编辑器显示该文件全文，画布显示其中可识别的图

#### Scenario: Cancel the dialog
- **WHEN** 用户按下 Ctrl+O 后取消选择
- **THEN** 画布和编辑器保持打开对话框之前的内容

### Requirement: Confirm before replacing unsaved work
当前编辑器文本与已载入文件不一致时，系统在载入另一份文件之前 SHALL 询问保存、丢弃或取消。取消 MUST 留下当前文本和当前文件。尚未载入文件时，保存 MUST NOT 创建新文件。

#### Scenario: Cancel switching files
- **WHEN** 用户改过已载入文件但未保存，然后拖入另一个 `.py`，并选择取消
- **THEN** 编辑器仍是修改后的文本，磁盘上的当前文件保持修改前的内容

#### Scenario: Discard then load
- **WHEN** 用户在上述询问中选择丢弃
- **THEN** 窗口改为显示新拖入的文件，原文件内容不变

#### Scenario: Save with nothing open
- **WHEN** 空白画板的编辑器里没有任何已载入文件，用户执行保存
- **THEN** 系统不创建新文件，并说明尚未打开文件

### Requirement: Reject drops that are not a single Python file
拖入的不是恰好一个 `.py` 文件时，系统 MUST NOT 替换当前画布或编辑器，并 SHALL 说明原因。

#### Scenario: Drop a non-Python file
- **WHEN** 用户把一个非 `.py` 文件拖进画板
- **THEN** 画布和编辑器保持不变，并提示只能打开 `.py` 文件

#### Scenario: Drop several Python files
- **WHEN** 用户一次把两个 `.py` 文件拖进画板
- **THEN** 画布和编辑器保持不变，并提示一次只能打开一个文件
