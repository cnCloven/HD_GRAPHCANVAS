# Proposal

## Why

点「运行」时，底部用一份 JSON 当作 `graph.invoke` 的输入；空着就是 `{}`。`branch_demo.py` 这类文件把样本写在 `if __name__ == "__main__"` 里，画布导入时不会执行这段，第一个节点读 `state["text"]` 就会 `KeyError`。底下同时叠着初始 state、state 快照和运行输出三块，节点跳到哪、打印了什么、错在哪，要分三处看。

## What Changes

- **BREAKING** 画布和源码编辑器下方只留一个只读消息框。去掉初始 state 输入和 state 快照。节点跳转、脚本与节点的打印、未捕获异常，都追加进这一个框。
- 用户点击运行时，系统不接收、也不提供图的输入，只执行已载入文件的 `__main__`。样本由这段代码自己定义并自己调用图，画布不读取、不代填。打开或拖入文件时仍然不执行。
- 图跑起来之后，消息框记下进入了哪个普通节点；左侧画布标明当前这个节点。运行结束、失败或被停止后，不再标明当前节点。
- 运行、单步、继续、停止和断点仍保留，本变更不删除这些控件，也不改它们在顶部或底部的归属。单步和断点不另给 state，继续只回到 `__main__` 里那次还没返回的调用，不用底部消息框里的文字。
- 文件没有在 `__main__` 里调用图时，不回退成用 `{}` 调用。消息框说明这一点，并且不因为缺字段去跑第一个节点。
- 不修改 `openspec/changes/node-state-run/` 里的文件。静态画布、点击跳转到函数、保存，都保持原样。

## Capabilities

### New Capabilities

- `run-trace`: 从已载入文件的 `__main__` 运行图，用底部唯一的消息框记录节点跳转、打印和报错，并在画布上标明当前节点。

### Modified Capabilities

- 无。`openspec/specs/` 里的画布、打开文件、源码编辑、打包运行和运行进程寿命都不规定底部三块文本或初始 JSON。那些行为只存在于尚未归档的 `node-state-run`。

## Impact

- `graphcanvas/window.py`：`_build_run_bar()` 现在在中央区域下方叠了按钮行、初始 state、state 显示和运行输出。本变更后，这块只留一个消息框。运行进程的 stdout、stderr 里的协议事件，都汇总进这个框。
- `graphcanvas/runner.py`：今天以模块名 `graphcanvas_user_graph` 导入，因此 `__main__` 不执行，再用命令里的 `state` 调用 `graph.invoke`。需要在用户明确运行时改成执行 `__main__`，并在进入普通节点时发出事件。窗口进程仍然不导入用户文件。
- `graphcanvas/run_gates.py` 的 `parse_initial_state` 不再被运行入口使用。
- `tests/test_run_window.py`、`tests/test_runner.py`、`tests/test_run_gates.py` 里断言三块文本、空对象初始 state 的用例要改。
- 不改 `node-state-run`、`top-debug-buttons`、`dark-canvas-background` 的变更文件。后两份仍写着底部留下初始 state、state 和运行输出三块；实现本变更时以「底部只有一个消息框」为准，那两份计划需要另一次更新才能与此一致。
