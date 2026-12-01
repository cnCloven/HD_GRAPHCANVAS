# run-trace Specification

## Purpose

让一次运行从已载入文件的 `__main__` 进入，把节点跳转、打印和报错记在画布下方唯一的消息框里，并在画布上标出当前节点。

## Requirements

### Requirement: Show one message box under the canvas
画布和源码编辑器下方 SHALL 只有一个只读消息框。打开窗口时它可见。用户可以隐藏它；隐藏后它仍是这唯一的一个，已有文字保留。运行或安装开始时，若它隐藏着，系统 SHALL 重新显示它。开始之后用户再次隐藏时，后续输出 MUST NOT 再把它显示出来。系统 MUST NOT 再提供初始 state 输入，也 MUST NOT 再提供 state 快照。

#### Scenario: No initial state or snapshot
- **WHEN** 用户打开画布
- **THEN** 画布和源码编辑器下方有一个消息框
- **THEN** 没有初始 state 输入，也没有 state 快照

#### Scenario: Hiding keeps the single box
- **WHEN** 用户关闭底部消息栏
- **THEN** 消息框不可见
- **THEN** 已有文字仍在这一个消息框里
- **THEN** 没有出现第二个消息框

#### Scenario: A run reveals a hidden box
- **WHEN** 底部消息栏关着，用户开始运行
- **THEN** 这一个消息框重新可见

#### Scenario: An install reveals a hidden box
- **WHEN** 底部消息栏关着，用户开始一次安装
- **THEN** 这一个消息框重新可见

#### Scenario: Later output does not reveal it again
- **WHEN** 运行或安装已经开始，用户再次关闭底部消息栏，之后又有输出
- **THEN** 消息框保持不可见
- **THEN** 新的输出仍在这一个消息框里

### Requirement: Execute main only when the user runs
打开或拖入文件时，系统 MUST NOT 执行该文件。用户要求运行时，系统 SHALL 在窗口进程之外执行该文件的 `__main__`。窗口进程 MUST NOT 导入该文件。

#### Scenario: Opening does not run main
- **WHEN** 用户打开一份 `__main__` 会创建标记文件的 `.py`，但没有运行
- **THEN** 该标记文件不出现

#### Scenario: Running executes main outside the window
- **WHEN** 用户运行这份已识别的图
- **THEN** 标记文件出现，且执行发生在窗口进程之外
- **THEN** 窗口保持打开

### Requirement: Run main without supplying input
用户点击运行时，系统 SHALL 只执行该文件的 `__main__`。系统 MUST NOT 向图提供输入，也 MUST NOT 从源码中取出样本再代为调用图。样本由 `__main__` 自己定义并自己调用图。系统 MUST NOT 用空对象调用图。

#### Scenario: Branch sample reaches classify
- **WHEN** 用户运行 `branch_demo.py`，且没有断点
- **THEN** 分类节点收到的 `text` 来自该文件 `__main__` 里定义的样本，不是画布给的
- **THEN** 运行不因缺少 `text` 而失败

#### Scenario: Main does not call the graph
- **WHEN** 已识别的文件在 `__main__` 里没有调用图，用户运行
- **THEN** 系统不用空对象去调用图
- **THEN** 消息框说明这次没有调用图
- **THEN** 第一个节点没有执行

### Requirement: Record node visits, prints, and errors in that box
进入一个普通节点时，系统 SHALL 在消息框追加一行，其中含有该节点名，且这一行不是节点函数自己打印的。该次进入之后，节点函数的打印 SHALL 追加进同一个消息框。未捕获异常 SHALL 追加进同一个消息框。这些内容 MUST NOT 写进源码编辑器。

#### Scenario: Silent node still logs its name
- **WHEN** 运行进入一个自己不打印的普通节点
- **THEN** 消息框出现含有该节点名的一行

#### Scenario: Print follows the node line
- **WHEN** 节点函数打印一行文字
- **THEN** 该行出现在消息框里，并且排在该次进入的节点名之后
- **THEN** 源码编辑器的内容不变

#### Scenario: Several main calls share one box
- **WHEN** `__main__` 连续多次调用图
- **THEN** 这些调用的节点名和打印按发生顺序出现在同一个消息框
- **THEN** 不另开消息框

#### Scenario: Exception stays in the box
- **WHEN** 节点函数抛出未捕获异常
- **THEN** 窗口保持打开，消息框含有该异常
- **THEN** 这次运行不再处于可继续的停下状态

### Requirement: Mark the current ordinary node on the canvas
运行进入或停在某个普通节点时，系统 SHALL 在画布上只把该节点标为当前节点。`START` 与 `END` MUST NOT 被标为当前节点。运行结束、失败或被停止后，系统 MUST NOT 再把任何节点标为当前节点。断点标记 MUST 仍可与当前节点标记同时存在，且二者外观不同。

#### Scenario: Current node moves
- **WHEN** 运行从节点 `classify` 进入下一个普通节点
- **THEN** 画布标明的当前节点改为这下一个节点
- **THEN** `classify` 不再被标为当前节点

#### Scenario: Finished run clears the mark
- **WHEN** 运行结束
- **THEN** 没有任何节点被标为当前节点

#### Scenario: Start and end are not current
- **WHEN** 运行经过 `START` 或到达 `END`
- **THEN** `START` 与 `END` 都不是当前节点

### Requirement: Stop at a breakpoint before the node runs
断点节点 SHALL 在其函数执行前停下。停下时画布 SHALL 标明该节点为当前节点，消息框 SHALL 含有该节点名，该节点的函数此时 MUST NOT 已经执行。继续或单步 SHALL 回到 `__main__` 里同一次尚未返回的调用，MUST NOT 另给 state，也 MUST NOT 使用消息框里的文字。

#### Scenario: Breakpoint stops inside main
- **WHEN** `classify` 设有断点，用户运行 `branch_demo.py`
- **THEN** 系统停在 `classify` 执行之前
- **THEN** 消息框含有 `classify`，且还没有该节点函数的打印
- **THEN** 画布标明 `classify` 为当前节点

#### Scenario: Edited box is ignored
- **WHEN** 运行停在节点前，用户改了消息框里的文字然后继续
- **THEN** 继续回到 `__main__` 里同一次调用，不另给 state，也不使用改过的文字

### Requirement: Leave the static graph unchanged
运行 MUST NOT 改写图源码或 `layout.json`，MUST NOT 增删画布上由语法树得到的节点和边。

#### Scenario: Source stays put
- **WHEN** 用户运行一张图直到结束
- **THEN** 图源码文件与 `layout.json` 与运行前一致
- **THEN** 画布上的节点和边与运行前一致
