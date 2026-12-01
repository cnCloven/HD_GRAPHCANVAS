# Spec Delta

## ADDED Requirements

### Requirement: Panel corners close with a cross
安装条和底部消息栏的右上角 SHALL 各有一个关闭控件。控件上 MUST NOT 有「关闭」或任何其他文字，并且 MUST 呈现叉形。安装条上该控件 MUST 位于「安装」右侧，安装条 MUST 仍是一行。底部消息栏上该控件 MUST 位于标题行最右侧，「清空」MUST 仍在它左边。悬停提示 MUST 是「关闭」。

#### Scenario: Install strip shows a cross instead of a label
- **WHEN** 用户打开窗口
- **THEN** 安装条右上角的关闭控件没有文字
- **THEN** 它在「安装」的右侧
- **THEN** 悬停提示是「关闭」

#### Scenario: Message bar shows a cross instead of a label
- **WHEN** 用户打开窗口
- **THEN** 底部消息栏标题行最右侧的关闭控件没有文字
- **THEN** 「清空」在该控件左边
- **THEN** 悬停提示是「关闭」

### Requirement: Close cross matches a Windows caption button
关闭叉静止时 SHALL 扁平、无边框，叉的颜色为 `#e2e8f0`。指针悬停时背景 SHALL 为 `#c42b1c`，叉 SHALL 为 `#ffffff`。取消勾选「深色背景」后，这两处关闭叉的静止与悬停外观 MUST NOT 改变。

#### Scenario: Resting cross is flat on the black panel
- **WHEN** 用户打开窗口，指针不在关闭叉上
- **THEN** 安装条和底部消息栏的关闭叉都没有边框
- **THEN** 叉的颜色为 `#e2e8f0`

#### Scenario: Hover turns the cross into a red caption button
- **WHEN** 指针移到其中一个关闭叉上
- **THEN** 该控件背景为 `#c42b1c`
- **THEN** 叉的颜色为 `#ffffff`

#### Scenario: Light mode leaves the close cross unchanged
- **WHEN** 用户取消勾选「深色背景」
- **THEN** 两处关闭叉静止时仍无边框，叉的颜色仍为 `#e2e8f0`
- **THEN** 悬停时背景仍为 `#c42b1c`，叉仍为 `#ffffff`

### Requirement: The close cross hides only its own panel
点击安装条的关闭叉 SHALL 只隐藏安装条，并与取消勾选「安装包」相同。点击底部消息栏的关闭叉 SHALL 只隐藏底部消息栏，并与取消勾选「底部消息栏」相同。任一次点击 MUST NOT 关闭主窗口，也 MUST NOT 清掉消息栏里已有的文字。

#### Scenario: Install cross hides the strip
- **WHEN** 用户点击安装条的关闭叉
- **THEN** 安装条不可见
- **THEN** 「安装包」未勾选
- **THEN** 底部消息栏仍可见，主窗口仍打开

#### Scenario: Message cross hides the bar and keeps the text
- **WHEN** 消息栏里已有文字，用户点击底部消息栏的关闭叉
- **THEN** 底部消息栏不可见
- **THEN** 「底部消息栏」未勾选
- **THEN** 主窗口仍打开
- **THEN** 再次勾选「底部消息栏」后，原先的文字还在
