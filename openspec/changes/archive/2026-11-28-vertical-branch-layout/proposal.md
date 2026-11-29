# Proposal

## Why

左侧节点图现在按从 `START` 出发的最短路径分层，同一层从左往右排。带条件分支的图（例如 `branch_demo.py`）里，多数边写在路径映射里，画布既不连这些边，也不把同一条分支收成一列，`END` 还会停在中间层。已保存的 `layout.json` 会盖住任何默认排法，所以只改算法也看不到。

## What Changes

- 默认布局改为自上而下：`START` 在所有节点之上，`END` 在所有节点之下；同一条分支上的节点共用一条竖线（同一个 x）。分叉按源码顺序从左到右展开，分叉点位于各子分支的水平中点。节点矩形互不重叠。
- 回边（例如 `verify` 回到 `auto_fix`）仍画出，但不把下游节点或 `END` 再往下推一层。
- **BREAKING**：`add_conditional_edges` 的路径映射若是源码里的字典字面量，其中写明的目标 SHALL 画成条件边（虚线，并标出映射键）。仍不执行路径函数。映射不是字典字面量时，行为与现在相同：只给源节点标「条件」，不猜测目标。
- 纵向边从节点下沿连到下一节点上沿。指向上游的回边改走节点侧面，避免压在同一列的正向边上。
- 打开图时仍恢复 `layout.json` 里已有坐标。工具栏增加「重新排列」：按新规则排当前图，并把新坐标写入 `layout.json`。不改图的 Python 源码。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `graph-canvas`：条件边改为画出源码字典里写明的目标；默认坐标改为分支纵向对齐，且 `START` 在最上、`END` 在最下；增加不覆盖「打开即恢复」的重新排列操作。

## Impact

- `graphcanvas/parse.py`：从 `add_conditional_edges` 的字典字面量抽出条件边。`tests/test_parse.py` 里「不画条件目标」的断言要改。
- `graphcanvas/layout.py` 与 `tests/test_layout.py`：默认坐标算法。`merge_positions` 与坐标文件格式不变。
- `graphcanvas/window.py`：条件边样式、上下端口、工具栏「重新排列」。
- 主规格 `openspec/specs/graph-canvas/spec.md` 中「不从路径映射画出跳转目标」这一条将被本变更替换。拖动不改源码、打开时恢复已存坐标，这两条保持不变。
