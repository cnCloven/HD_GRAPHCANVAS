# graph-canvas Specification

## Purpose

把一份 LangGraph 图源码画成可拖动的节点图。拖动只改变画面坐标，不改写图的 Python 定义。

## Requirements

### Requirement: Draw the loaded Python file
画布的结构来源 SHALL 是用户已经载入的那一份 Python 文件。系统 MUST NOT 在启动时读取 `langgraph.json` 来决定画哪张图，也 MUST NOT 执行该文件或导入其中的图对象。尚未载入文件时，画布 MUST NOT 显示节点。

#### Scenario: Loaded sample file
- **WHEN** 用户已载入含有 `add_node("greet", greet_node)` 以及相应 `add_edge` 的 `main.py`
- **THEN** 画布出现名为 `greet` 的节点，并且不运行该文件

#### Scenario: Nothing loaded
- **WHEN** 用户刚启动程序，尚未载入任何 `.py` 文件
- **THEN** 画布上没有节点
- **THEN** 系统不因为缺少 `langgraph.json` 或多个入口而退出

#### Scenario: Config present but not used at startup
- **WHEN** 当前目录的 `langgraph.json` 含有 `./main.py:graph`，用户尚未载入文件
- **THEN** 系统不打开 `main.py`

### Requirement: Draw statically declared nodes and normal edges
系统 SHALL 从图源码中的 `add_node` 与 `add_edge` 调用画出节点和有向边。节点上显示的名称 MUST 是 `add_node` 的节点名，而不是函数名。`START` 与 `END` MUST 显示为节点。

`add_edge` 的起点是列表字面量、终点是一个字符串字面量或一个名字时，系统 SHALL 为列表中每个字符串字面量或名字各画一条指向该终点的普通边，并把这些端点显示为节点。列表中不是字符串字面量也不是名字的元素 MUST 被跳过，且不得因此丢掉同一次调用里其余起点。终点不是一个字符串字面量或一个名字时，该次调用 MUST NOT 画出边。这些边的外观 MUST 与单起点普通边相同，MUST NOT 画成条件边。

#### Scenario: Name differs from function
- **WHEN** 源码含有 `add_node("greet", greet_node)` 以及从 `START` 到 `"greet"`、再到 `"process"`、再到 `END` 的 `add_edge`
- **THEN** 画布出现名为 `greet` 和 `process` 的节点，以及 `START` 与 `END`
- **THEN** `greet` 与 `greet_node` 不同名，节点上仍显示 `greet`

#### Scenario: Normal edge
- **WHEN** 源码含有一条连接两个已声明节点的 `add_edge`
- **THEN** 画布在这两个节点之间显示一条有向边

#### Scenario: List of starts draws one normal edge each
- **WHEN** 源码含有 `add_edge(["code_chain", "step6"], "step5")`，且这三个名字都是字符串字面量
- **THEN** 画布有一条从 `code_chain` 到 `step5` 的普通边，以及一条从 `step6` 到 `step5` 的普通边
- **THEN** 这两条边的外观与单起点的 `add_edge` 相同，并且不是条件边

#### Scenario: Unrecognized list item is skipped
- **WHEN** 源码含有 `add_edge(["kept", make_name()], "sink")`，其中 `kept` 与 `sink` 是字符串字面量
- **THEN** 画布有一条从 `kept` 到 `sink` 的普通边
- **THEN** 系统不因为 `make_name()` 而丢掉这条边，也不另画一条来自该调用的边

#### Scenario: Unrecognized end draws no edge
- **WHEN** 源码含有 `add_edge(["left", "right"], make_name())`
- **THEN** 系统不画出由这次调用得到的边

### Requirement: Drag moves the node and its edges only on screen
用户拖动节点时，系统 SHALL 移动该节点，并重画所有接到该节点的边。拖动 MUST NOT 修改图源码文件。

#### Scenario: Drag a connected node
- **WHEN** 用户拖动一个已有入边和出边的节点
- **THEN** 该节点到达新位置，这些边的端点跟着移动到该节点
- **THEN** 图源码文件的内容与拖动前一致

### Requirement: Persist positions in a sidecar layout file
系统 SHALL 把节点坐标写入图源码同目录的 `layout.json`。该文件 MUST 只包含坐标，MUST NOT 被当作节点或边的结构来源。已保存的坐标 SHALL 在下次打开时恢复。没有记录的节点 SHALL 得到互不重叠的默认位置。无法识别的记录 SHALL 被忽略。

#### Scenario: First drag creates the sidecar
- **WHEN** 用户第一次拖动节点，且当时没有 `layout.json`
- **THEN** 系统在图源码同目录创建 `layout.json`，其中含有该节点的新坐标
- **THEN** 图源码中的 `add_node` 与 `add_edge` 保持不变

#### Scenario: Reopen restores positions
- **WHEN** `layout.json` 已记录某个节点的坐标，用户再次打开该图
- **THEN** 该节点出现在记录的坐标上

#### Scenario: Partial or stale layout
- **WHEN** `layout.json` 缺少某个当前节点，或含有当前图中不存在的节点名
- **THEN** 有记录的节点使用已存坐标，没有记录的节点使用默认位置，多余的名字被忽略

### Requirement: Draw literal conditional targets
系统 SHALL 把 `add_conditional_edges` 的源节点标为「条件」。路径映射是源码中的字典字面量（第三个位置参数，或名为 `path_map` 的关键字参数）时，系统 SHALL 为每个可识别目标画一条条件边，边上显示映射键。条件边的外观 MUST 与普通边不同。系统 MUST NOT 执行路径函数。映射不是字典字面量时，系统 MUST NOT 猜测或画出目标。

#### Scenario: Dict literal becomes a labeled conditional edge
- **WHEN** 源码含有 `add_conditional_edges(source, path, {"a": "other"})`，且 `other` 已由 `add_node` 声明
- **THEN** `source` 被标为「条件」
- **THEN** 画布有一条从 `source` 到 `other` 的条件边，边上文本为 `a`
- **THEN** 该条件边的线型与普通 `add_edge` 不同
- **THEN** `path` 没有被调用

#### Scenario: Keyword path map is the same as a positional dict
- **WHEN** 同一映射以 `path_map={"a": "other"}` 写出
- **THEN** 画布同样有一条标为 `a`、从源节点到 `other` 的条件边

#### Scenario: Non-literal map draws no target
- **WHEN** `add_conditional_edges` 的路径映射缺失，或是一个名字、调用、其他非字典字面量
- **THEN** 源节点被标为「条件」
- **THEN** 系统不画出由该调用推断出的目标边

#### Scenario: END is a declared target
- **WHEN** 字典字面量的某个值是 `END`
- **THEN** 画布有一条指向 `END` 节点的条件边

### Requirement: Place START above and END below
使用默认位置时，若图中有 `START`，它的纵坐标 SHALL 严格小于其他每一个节点。若图中有 `END`，它的纵坐标 SHALL 严格大于其他每一个节点。从 `START` 深度优先时，指向当前路径上已有节点的边是回边；同一对节点上方向相反的两条边，源码中先出现的是正向边，后出现的是回边。回边 MUST 仍被画出，但 MUST NOT 参与分层，也 MUST NOT 因此让任何节点出现在 `END` 下方。

#### Scenario: Linear chain
- **WHEN** 图只有 `START` → `greet` → `process` → `END`，且这些节点都没有已存坐标
- **THEN** 纵坐标严格按 `START`、`greet`、`process`、`END` 增大

#### Scenario: Cycle does not push END downward
- **WHEN** 图含 `auto_fix` → `verify`，以及指回 `auto_fix` 的边，并且两条分支都通向 `END`
- **THEN** `END` 的纵坐标仍大于 `auto_fix` 与 `verify`
- **THEN** 指回 `auto_fix` 的边仍然画在画布上

### Requirement: Align each branch on one vertical line
使用默认位置时，只沿正向边串联、且链上相邻节点彼此是唯一正向前驱和唯一正向后继的节点，MUST 共用横坐标。汇合节点（正向入边多于一条，含 `END`）不计入父节点的子分支，其横坐标 MUST 等于各正向前驱横坐标的平均值。一个节点有多条指向非汇合节点的正向出边时，这些目标 MUST 按源码出现顺序从左到右分开，该节点的横坐标 MUST 等于这些子分支横坐标的平均值。正向后继全是汇合节点时，该节点 MUST 单独占一列。任意两个节点的矩形 MUST NOT 重叠。从 `START` 沿正向边到不了的节点 SHALL 排在主图右侧，且不与主图重叠。

#### Scenario: One branch stays in one column
- **WHEN** `auto_fix` 与 `verify` 以唯一的正向边相连，且二者都没有已存坐标
- **THEN** 二者横坐标相同，`verify` 在 `auto_fix` 下方

#### Scenario: Fork order follows the source map
- **WHEN** 条件映射按书写顺序为 `urgent` → `escalate`、`normal` → `auto_fix`，且没有已存坐标
- **THEN** `escalate` 在 `auto_fix` 的左侧
- **THEN** 分叉节点的横坐标等于这两条分支横坐标的平均值

#### Scenario: Unreachable node stays to the right
- **WHEN** 某个节点从 `START` 沿正向边不可达，且没有已存坐标
- **THEN** 它位于主图中所有节点的右侧
- **THEN** 它的矩形不与任何节点重叠

### Requirement: Connect downward edges through the vertical ports
两个节点上下分开时，边 SHALL 接在上方节点的下沿中点和下方节点的上沿中点，无论边指向下还是指向上。只有两个节点在垂直方向上重叠时，边才可以从侧面连出。

#### Scenario: Downward edge
- **WHEN** `greet` 在 `START` 下方，且存在 `START` → `greet`
- **THEN** 该边离开 `START` 的下沿中点，进入 `greet` 的上沿中点

#### Scenario: Back edge stays on the vertical ports
- **WHEN** `verify` 在 `auto_fix` 下方，同时存在向下的 `auto_fix` → `verify` 和向上的 `verify` → `auto_fix`
- **THEN** 向下的边离开 `auto_fix` 的下沿中点，进入 `verify` 的上沿中点
- **THEN** 向上的边离开 `verify` 的上沿中点，进入 `auto_fix` 的下沿中点

### Requirement: Reapply the default layout on request
用户触发「重新排列」时，系统 SHALL 按当前默认布局规则摆放画布上的全部节点，并把这些坐标写入 `layout.json`。该操作 MUST NOT 修改图源码。未触发该操作时，`layout.json` 中已有的坐标 SHALL 在打开时恢复，不得被新的默认布局覆盖。

#### Scenario: Re-layout writes positions and leaves the source untouched
- **WHEN** 用户触发「重新排列」
- **THEN** 节点按默认布局规则重新摆放
- **THEN** `layout.json` 记下这些新坐标
- **THEN** 图源码文件的内容与触发前一致

#### Scenario: Opening still restores a saved position
- **WHEN** `layout.json` 已记录某个节点的坐标，用户再次打开该图且没有触发「重新排列」
- **THEN** 该节点出现在记录的坐标上，而不是默认布局的坐标上
