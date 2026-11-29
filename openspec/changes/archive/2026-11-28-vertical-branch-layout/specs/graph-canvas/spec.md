# Spec Delta

## REMOVED Requirements

### Requirement: Mark conditional edges without resolving targets

**Reason**: 分支对齐需要用到源码里已经写明的路径映射；只在源节点标「条件」时，同一分支无法连成一列。
**Migration**: 路径映射是字典字面量时，按「Draw literal conditional targets」画出目标边。映射不是字典字面量时，仍只标源节点，不猜测目标。

## ADDED Requirements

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
