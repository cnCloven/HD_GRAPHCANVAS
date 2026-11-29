# Tasks

## 1. 进程组

- [x] 1.1 用 ctypes 创建带 `KILL_ON_JOB_CLOSE` 的 Job，并把指定进程号放进去。关闭该 Job 的最后一个句柄后，那个进程消失。未放进组的进程不受影响。验收：`python -m unittest tests.test_job.JobTests` 通过。夹具是两个 `python -c` 的等待进程；只把其中一个放进组。

## 2. 窗口关闭

- [x] 2.1 runner 启动后放进这扇窗口的 Job。关闭窗口时仍主动 `kill()`。取消未保存关闭时不结束该进程。验收：`python -m unittest tests.test_run_window.RunnerLifetimeTests` 通过。用例记录运行进程的操作系统进程号：正常关闭后该进程号不存在；文本有未保存修改且选择取消时，窗口仍在，该进程号仍存在。
- [x] 2.2 两扇窗口各启动一个 runner。关闭其中一扇时，只结束它的 runner。验收：同一测试文件里，关闭第一扇之后，第一扇的进程号不存在，第二扇的窗口仍可见，且第二扇的进程号仍存在。`python -m unittest tests.test_run_window.RunnerLifetimeTests` 通过。

## 3. 串起来核对

- [x] 3.1 确认原有运行测试和另外两份已完成变更没有被带坏。验收：`python -m unittest discover -s tests` 通过，且 `openspec/changes/node-state-run` 与 `openspec/changes/frozen-graph-runner` 没有本变更造成的差异。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
