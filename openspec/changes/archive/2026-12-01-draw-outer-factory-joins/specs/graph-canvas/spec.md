# Spec Delta

## MODIFIED Requirements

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
