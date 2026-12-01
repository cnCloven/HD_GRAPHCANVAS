# Spec Delta

## Purpose

让用户从「窗口」菜单关闭或打开底部消息栏和安装条，并单独调整消息栏高度。安装条留在主窗口里，只收集一个要安装的包。

## ADDED Requirements

### Requirement: Add a window menu for the two panels
菜单栏 SHALL 有「窗口」，其中有可勾选的「底部消息栏」和「安装包」。勾选 MUST 与对应面板是否可见一致。「工具」里 MUST NOT 再有「安装包」。「解释器」MUST 仍在「工具」。

#### Scenario: Both panels start checked
- **WHEN** 用户打开窗口
- **THEN** 「窗口」里「底部消息栏」和「安装包」都已勾选
- **THEN** 「工具」里没有「安装包」，仍有「解释器」

#### Scenario: Uncheck hides only that panel
- **WHEN** 用户取消勾选「安装包」
- **THEN** 安装条不可见
- **THEN** 底部消息栏仍可见，且其菜单项仍勾选

### Requirement: Open with both panels and forget the layout
新打开的窗口 SHALL 显示底部消息栏和安装条。面板开关和消息栏高度 MUST NOT 写入任何文件。一个窗口的开关或高度 MUST NOT 改变另一个已经打开的窗口。

#### Scenario: A new window does not keep the previous layout
- **WHEN** 用户关掉底部消息栏和安装条后，再打开一个新窗口
- **THEN** 新窗口里这两块都可见
- **THEN** 没有任何文件因这次开关而被写入或修改

#### Scenario: Two windows stay independent
- **WHEN** 两个窗口都开着，用户只关掉其中一个的底部消息栏
- **THEN** 另一个窗口的底部消息栏仍然可见

### Requirement: Resize the message bar without closing it
用户 SHALL 能用分隔条改变底部消息栏的高度。把分隔条拖到极限 MUST NOT 使消息栏消失。消息栏消失 MUST 只来自关闭。

#### Scenario: Dragging does not remove the bar
- **WHEN** 用户把消息栏的分隔条拖到最小
- **THEN** 底部消息栏仍然可见
- **THEN** 「底部消息栏」仍勾选

### Requirement: Collect one package specifier on an embedded strip
安装条 SHALL 嵌在消息框上方，而 MUST NOT 是独立窗口。左边 SHALL 是输入框，右边 SHALL 是「安装」。输入框没有正文时 SHALL 显示灰色占位「请输入要安装的python包」，颜色为 `#64748b`。该占位 MUST NOT 成为输入内容。安装条背景 SHALL 为 `#000000`，并且 MUST NOT 因取消「深色背景」而改变。

#### Scenario: Empty field shows the placeholder
- **WHEN** 用户打开窗口，尚未在安装条输入
- **THEN** 安装条在消息框上方，输入框的正文为空
- **THEN** 占位文字是「请输入要安装的python包」，颜色为 `#64748b`
- **THEN** 安装条背景为 `#000000`

#### Scenario: Light mode leaves the strip black
- **WHEN** 用户取消勾选「深色背景」
- **THEN** 安装条背景仍为 `#000000`，占位颜色仍为 `#64748b`

### Requirement: Install only a non-blank specifier without freezing
输入为空或只有空白时，按「安装」或在输入框按回车 MUST NOT 安装任何包，也 MUST NOT 往消息框追加文字。有非空说明符时，系统 SHALL 把整个输入当作单独一个说明符，在窗口进程之外安装，不经 shell。输出 SHALL 追加到那一个消息框，且 MUST NOT 写进源码。安装进行中「安装」MUST NOT 可用，窗口 MUST 仍能操作。关掉安装条 MUST NOT 中止这次安装。回车 MUST 与按「安装」相同。

#### Scenario: Blank input does nothing
- **WHEN** 安装条输入为空或只有空白，用户按「安装」
- **THEN** 没有安装发生
- **THEN** 消息框文字与按下之前相同

#### Scenario: Enter installs the same way as the button
- **WHEN** 用户在安装条输入一个非空说明符并按回车
- **THEN** 安装发生在窗口进程之外
- **THEN** 这次安装的输出追加到消息框
- **THEN** 源码编辑器的内容不变

#### Scenario: The window stays usable while installing
- **WHEN** 一次安装尚未结束
- **THEN** 「安装」不可用
- **THEN** 窗口没有停在无法操作的状态

#### Scenario: Closing the strip does not cancel the install
- **WHEN** 一次安装尚未结束，用户关掉安装条
- **THEN** 这次安装仍会结束
- **THEN** 输出仍追加到消息框

#### Scenario: The field is one specifier
- **WHEN** 用户输入含有空格的一段文字并安装
- **THEN** 这段文字作为一个说明符传给安装，而不是一条 shell 命令
