# debug-controls Specification

## Purpose

规定四个调试按钮放在窗口顶部，并按当前有没有正在运行的进程，在只显示运行与显示单步、继续、停止之间切换。

## Requirements

### Requirement: Debug buttons sit above the canvas
运行、单步、继续、停止 SHALL 出现在窗口顶部，与保存、重新排列同一条栏，且位于画布和源码编辑器之上。

#### Scenario: Idle layout
- **WHEN** 用户打开画布，尚未运行
- **THEN** 运行按钮位于画布和源码编辑器之上，并与保存、重新排列在同一条顶部栏

### Requirement: Only run is shown without a live process
没有存活的运行进程时，调试按钮里 SHALL 只显示「运行」。单步、继续、停止 MUST NOT 可见。保存与重新排列 MUST 仍可使用。

#### Scenario: Fresh window
- **WHEN** 用户刚启动程序，尚未运行
- **THEN** 调试按钮里只能看到运行
- **THEN** 看不到单步、继续、停止
- **THEN** 保存和重新排列仍然可见

#### Scenario: Run has finished
- **WHEN** 一次运行已经结束或失败，运行进程不再存在
- **THEN** 调试按钮再次只显示运行

### Requirement: A live process shows the other buttons
运行进程存活期间，包括停在节点执行前，系统 SHALL 隐藏「运行」，并显示单步、继续、停止。保存与重新排列 MUST 仍然可见。

#### Scenario: Run has started
- **WHEN** 用户对已载入且可识别的图点击运行，运行进程已经启动
- **THEN** 运行按钮不可见
- **THEN** 单步、继续、停止可见

#### Scenario: Paused before a node
- **WHEN** 运行停在某个普通节点执行之前，进程仍在
- **THEN** 运行按钮不可见
- **THEN** 单步、继续、停止可见

### Requirement: A refused start keeps only the run button
用户要求运行但系统没有启动进程时，调试按钮 MUST 保持只显示「运行」。一次被拒绝的点击 MUST NOT 改成显示单步、继续、停止。

#### Scenario: No file is open
- **WHEN** 尚未打开文件，用户点击运行
- **THEN** 不启动运行进程
- **THEN** 仍然只显示运行

#### Scenario: Graph is not recognized
- **WHEN** 已载入的文件无法识别图结构，用户点击运行
- **THEN** 不启动运行进程
- **THEN** 仍然只显示运行

#### Scenario: Initial state is not an object
- **WHEN** 初始 state 不是 JSON 对象，用户点击运行
- **THEN** 不启动运行进程
- **THEN** 仍然只显示运行

#### Scenario: Unsaved edit is cancelled
- **WHEN** 文本框有未保存修改，用户点击运行并选择取消
- **THEN** 运行不开始
- **THEN** 仍然只显示运行

### Requirement: Step and continue only resume a pause
单步和继续 MUST NOT 启动新的运行进程。当前运行正停在节点前时，单步 SHALL 从该位置向前走，继续 SHALL 跑到下一个断点或结束。进程存活但尚未停下时，单步和继续 MUST NOT 结束当前进程再另起一次。

#### Scenario: Step from a pause
- **WHEN** 运行停在某个节点前，用户单步
- **THEN** 沿当前这次运行向前，不另起一个运行进程

#### Scenario: Step while still running
- **WHEN** 运行进程存活，且没有停在节点前，用户单步
- **THEN** 当前运行进程不被替换

#### Scenario: Continue from a pause
- **WHEN** 运行停在某个节点前，用户继续
- **THEN** 沿当前这次运行跑到下一个断点或结束

### Requirement: Stopping restores the run button
用户停止，或载入另一份文件导致当前运行结束时，系统 SHALL 结束该运行进程，并回到只显示「运行」。

#### Scenario: Stop an active run
- **WHEN** 运行进程仍在，用户停止
- **THEN** 该运行进程不再存在
- **THEN** 调试按钮只显示运行

#### Scenario: Load another file during a run
- **WHEN** 运行进程仍在，用户载入另一份文件
- **THEN** 原先的运行进程不再存在
- **THEN** 调试按钮只显示运行
