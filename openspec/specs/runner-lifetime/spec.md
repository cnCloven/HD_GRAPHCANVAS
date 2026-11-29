# runner-lifetime Specification

## Purpose

让画布自己启动的运行进程随窗口一起结束，避免没有窗口的进程继续占着可执行文件。

## Requirements

### Requirement: Closing the window ends its runner
画布窗口关闭时，系统 SHALL 结束这个窗口启动的运行进程。关闭完成后，操作系统中 MUST NOT 仍存在该进程。

#### Scenario: Close while paused
- **WHEN** 运行停在某个节点前，用户关闭画布窗口
- **THEN** 该运行进程不再存在
- **THEN** 画布窗口的进程也不再存在

### Requirement: The runner cannot outlive the canvas process
画布进程退出时，系统 SHALL 结束它启动且尚未退出的运行进程。系统 MUST NOT 只在关闭事件里尝试一次就当作已经结束。

#### Scenario: Canvas process exits during a run
- **WHEN** 运行进程仍在，画布进程退出
- **THEN** 该运行进程也不再存在

### Requirement: Cancelling the close leaves the runner
未保存修改的询问被取消时，系统 MUST NOT 结束运行进程，窗口 MUST 保持打开。

#### Scenario: Cancel unsaved close
- **WHEN** 文本框有未保存修改，运行进程仍在，用户关闭窗口并选择取消
- **THEN** 窗口保持打开
- **THEN** 该运行进程仍然存在

### Requirement: Another canvas keeps its own runner
关闭一个画布窗口时，系统 MUST NOT 结束另一个画布窗口，也 MUST NOT 结束那个窗口启动的运行进程。

#### Scenario: Two windows
- **WHEN** 两个画布窗口各自有一个运行进程，用户关闭其中一个窗口
- **THEN** 被关闭窗口的运行进程不再存在
- **THEN** 另一个窗口及其运行进程仍然存在
