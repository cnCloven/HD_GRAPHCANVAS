# Tasks

## 1. 顶部按钮与显隐

- [x] 1.1 把运行、单步、继续、停止从 `_build_run_bar()` 挪到 `addToolBar("main")` 那条栏，放在「重新排列」之后，并加一个分隔。按钮挂在窗口上。底部余下内容保持现状，本变更不验收它的排布。验收：`python -m unittest tests.test_run_window.DebugButtonTests.test_buttons_are_on_the_main_toolbar` 通过。用例确认四个按钮都在 `windowTitle` 为 `main` 的工具栏里，该栏的动作含有「保存」和「重新排列」。`show()` 之后，运行按钮的全局纵坐标小于画布。
- [x] 1.2 按运行进程是否存活同步显隐：存活则隐藏运行、显示单步、继续、停止；否则只显示运行。在窗口建好、`_launch` 末尾、`_stop_process` 两条路径、`_on_finished` 置空 `proc` 之后调用。拒绝启动不经过 `_launch`，因此不改变显隐。验收：`python -m unittest tests.test_run_window.DebugButtonTests` 通过。除 1.1 的位置用例外，还要覆盖：刚打开时只有运行可见，保存和重新排列仍可见；对 `RUN_GRAPH` 运行且进程已启动后，运行不可见、其余三个可见，停下在节点前时仍然如此；跑完或失败且进程不再存在后，回到只有运行；没打开文件、无法识别、初始 state 为 `[1, 2]`、未保存而取消，这四种拒绝之后仍然只有运行；停下后停止，以及运行中载入另一份文件，进程不再存在且回到只有运行。原 `RefuseTests.test_buttons_and_read_only_views_exist` 改为断言空闲时只有运行可见，state 与输出仍只读，不再把四个按钮都可见当作通过。

## 2. 单步不再启动

- [x] 2.1 `step_graph` 在不是「已停下且进程仍在」时直接返回，不再调用 `_begin`。停下后仍 `_resume(step=True)`。验收：`python -m unittest tests.test_run_window.ResumeTests` 通过。`test_continue_does_nothing_until_paused` 保持空闲单步不发命令。`test_step_and_continue_ignore_the_state_view` 改为先对 `greet` 打断点再 `run_graph`，等停下后单步、继续；`resume` 仍不包含 state 显示里的文字。`start` 的 `interrupt_before` 只含该断点，不再断言它等于全部普通节点。另有一处：进程存活时把 `paused` 置为假再调用 `step_graph`，进程对象不变，`sent_commands` 不增加。

## 3. 串起来核对

- [x] 3.1 确认原有运行测试没有被带坏，且没有改到另一份变更。验收：`python -m unittest discover -s tests` 通过，并且 `openspec/changes/node-state-run` 没有本变更造成的差异。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
