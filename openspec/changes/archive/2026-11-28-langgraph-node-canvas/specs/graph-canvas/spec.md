# Spec Delta

## Purpose

把一份 LangGraph 图源码画成可拖动的节点图。拖动只改变画面坐标，不改写图的 Python 定义。

## ADDED Requirements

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

#### Scenario: Name differs from function
- **WHEN** 源码含有 `add_node("greet", greet_node)` 以及从 `START` 到 `"greet"`、再到 `"process"`、再到 `END` 的 `add_edge`
- **THEN** 画布出现名为 `greet` 和 `process` 的节点，以及 `START` 与 `END`
- **THEN** `greet` 与 `greet_node` 不同名，节点上仍显示 `greet`

#### Scenario: Normal edge
- **WHEN** 源码含有一条连接两个已声明节点的 `add_edge`
- **THEN** 画布在这两个节点之间显示一条有向边

### Requirement: Mark conditional edges without resolving targets
系统 SHALL 把 `add_conditional_edges` 标为条件边。系统 MUST NOT 执行路径函数，也 MUST NOT 从路径映射推断并画出跳转目标。

#### Scenario: Conditional call is present
- **WHEN** 源码含有 `add_conditional_edges`
- **THEN** 该调用的源节点被标为「条件」
- **THEN** 系统不画出由该调用推断出的目标节点或目标边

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
