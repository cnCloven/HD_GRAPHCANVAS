# Tasks

## 1. 运行器执行 __main__

- [x] 1.1 `start` 之后在工作线程里执行用户文件：新的命名空间里 `__name__` 为 `"__main__"`，不替换 `sys.modules["__main__"]`。工作目录改到文件所在目录，该目录仍不放进 `sys.path`。进程启动后、写入 `start` 之前不执行文件。`__main__` 没有调用 `graph.invoke` 时，stdout 写出「这次没有调用图」并发出 `done`，且不调用 `invoke({})`。验收：`python -m unittest tests.test_runner.BootTests` 通过。
- [x] 1.2 在执行用户文件期间钩住 `Pregel.invoke`。每次顶层调用先 `copy` 出带 `MemorySaver` 的副本，用新的 `thread_id` 跑，返回最终 state；副本上的调用走绕过标志。`interrupt_before` 命中时在函数执行前发 `paused` 并堵住这次调用，直到主线程收到 `resume`。`start` 命令不带 state。验收：`python -m unittest tests.test_runner.BreakpointTests` 通过。样本写在夹具的 `__main__` 里，由它自己用 `{"message": "世界", "processed": false}` 调用图；停在 `greet` 之前时 stdout 还没有 `GREET-RAN`。
- [x] 1.3 每个普通节点每次进入，在函数开始前往 stdout 写一行 `进入 <名字>` 并 flush，同一次进入不写第二行。`stream_mode="tasks"` 里带 `input` 且没有 `result` 的是开始；断点拦住时没有这条任务，改用 `get_state().next`。stderr 同时发 `{"event": "node", "name": "<名字>"}`。验收：`python -m unittest tests.test_runner.RunToEndTests` 通过。不打印的节点也会出现 `进入` 行；`GREET-RAN` 排在 `进入 greet` 之后；`START` 和 `END` 没有 `进入` 行。
- [x] 1.4 `__main__` 里连续两次 `invoke` 的 `进入` 行和打印按顺序出现在同一次运行的 stdout。节点未捕获异常仍发 `error` 和 traceback，进程退出，不能再 `resume`。验收：`python -m unittest tests.test_runner.LoopTests tests.test_runner.FailureTests tests.test_runner.StepTests` 通过。

## 2. 底部只留一个消息框

- [x] 2.1 从 `_build_run_bar()` 去掉初始 state 和 state 快照，只留只读的运行输出框。运行、单步、继续、停止仍在主工具栏。`_begin` 不再解析 JSON，也不再因输入不合法拒绝；`start` 命令不带 `state`。没有别的调用方时删掉 `parse_initial_state`。验收：`python -m unittest tests.test_run_window.RefuseTests tests.test_run_gates` 通过。窗口上找不到初始 state 和 state 快照这两块文本。
- [x] 2.2 stdout 全部追加进这一个消息框，包括 `进入` 行。stderr 的 `node` 只把该节点放进 `pending`，不在消息框里再写一行。`paused` 同样用 `next` 更新 `pending`。`done`、`error` 或停止后清空 `pending`。traceback 追加进同一个消息框，不写进源码编辑器。验收：`python -m unittest tests.test_run_window.SessionTests` 通过。
- [x] 2.3 继续和单步仍只在停下且进程还在时发 `resume`，不读取消息框里的文字。断点边框和 `pending` 底色可以同时在，外观不同。运行不改图源码、`layout.json`，也不增删语法树得到的节点和边。验收：`python -m unittest tests.test_run_window.ResumeTests tests.test_run_window.BreakpointTests` 通过。

## 3. 串起来核对

- [x] 3.1 确认旧测试没有被这次运行路径带坏，也没有改到别的变更和示例图。验收：`python -m unittest discover -s tests` 通过，`openspec validate --change run-trace-log` 通过，且 `git diff -- main.py branch_demo.py openspec/changes/node-state-run openspec/changes/top-debug-buttons openspec/changes/dark-canvas-background` 为空。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
