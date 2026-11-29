# Tasks

## 1. 解析条件边

- [x] 1.1 给 `EdgeInfo` 增加默认字段 `conditional: bool = False` 和 `label: str = ""`。`add_conditional_edges` 的第三个位置参数或关键字 `path_map` 若是字典字面量，则为每个字符串键和可识别端点追加一条条件边，`label` 为映射键，并用现有 `touch` 补上目标节点（含 `END`）。源节点仍标「条件」。同一 `(source, target)` 已有普通边时不追加。键或值认不出、或映射不是字典字面量时不产生目标边。不调用路径函数。验收：`python -m unittest tests.test_parse` 通过。改写 `test_conditional_marks_source_and_does_not_draw_targets`，覆盖位置参数字典、`path_map=` 关键字、非字面量映射不画目标、值为 `END`，以及路径函数未被调用。
- [x] 1.2 更新 `tests/test_run_window.py` 的 `test_run_does_not_draw_conditional_targets`：加载时模型里已经有字典写明的 `source → other`；运行结束后边的 `(source, target)` 列表和 `EdgeItem` 数量与加载时相同，不因实际走到的目标再增加边；源码字节不变。验收：`python -m unittest tests.test_run_window.ResumeTests.test_run_does_not_draw_conditional_targets` 通过。

## 2. 默认纵向布局

- [x] 2.1 按 `design.md` 重写 `default_positions`：互指的边里后出现的是回边，其余从 `START` 按源码顺序深度优先，指向栈上节点的也是回边。层号取正向边的最长路径；`START` 纵坐标最小；所有其他节点摆完后 `END` 再向下一个 `LAYER_STEP`。非汇合的正向后继按源码顺序从左到右占列，单子节点与子节点同列，多子节点时父节点取这些子节点横坐标的平均；汇合点不进入父节点的子列，横坐标取正向前驱的平均。不可达节点（以及没有 `START` 时除 `END` 外的节点）排在主图右侧。同层间距小于 `COL_STEP` 时按设计推移，不拆开必须同列的节点。`merge_positions` 和坐标文件格式不动。验收：`python -m unittest tests.test_layout` 通过。保留现有不重叠与不可达列断言，并新增：线性链 `START`/`greet`/`process`/`END` 纵坐标递增且同列；`auto_fix` 与 `verify` 同列且 `END` 在二者之下，回边不增加层；`urgent`→`escalate` 在 `normal`→`auto_fix` 左侧，分叉点横坐标等于两分支的平均。夹具用字符串，不导入会执行图的模块。

## 3. 画布连线和重新排列

- [x] 3.1 条件边用虚线和颜色 `#0369a1`，普通边保持实线 `#475569`。标签非空时在曲线中点显示映射键。目标不高于源时，边从源下沿中点连到目标上沿中点；目标更高时，两端都用右侧中点，控制点向右偏。验收：`python -m unittest tests.test_blank_window` 中新增用 offscreen `QApplication` 的用例通过，覆盖向下端口、回边端口，以及条件边为虚线且带标签 `a`。
- [x] 3.2 在「保存」同一工具栏增加「重新排列」。已载入图时用当前节点和全部边调用 `default_positions`，移动节点并 `persist_positions`；不改编辑器文本，不写 Python 源码。未载入图时不动作。打开文件的路径仍走 `merge_positions`。验收：同一测试模块中的用例通过——带旧坐标的 `layout.json` 打开后节点在旧位置；触发「重新排列」后位置等于 `default_positions`，`layout.json` 写入新坐标，源码字节不变。

## 4. 串起来核对

- [x] 4.1 确认解析、布局和窗口改动没有带坏其余测试，也没有改示例源码。验收：`python -m unittest discover -s tests` 通过，且 `git diff -- main.py branch_demo.py` 为空。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
