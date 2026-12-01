# Spec Delta

## MODIFIED Requirements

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
