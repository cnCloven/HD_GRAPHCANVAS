# canvas-editor-theme Specification

## Purpose

给画板和源码编辑器一套可切换的深色外观，节点卡片为黑底浅灰字，底部信息框为黑色。选择不保留到下次打开。

## Requirements

### Requirement: Open with a dark work surface
窗口打开时，系统 SHALL 把画板视口和源码编辑器的背景设为 `#0f172a`。尚未载入文件时背景也 MUST 是这个颜色。源码编辑器的正文 MUST 是 `#e2e8f0`。

#### Scenario: Empty window is dark
- **WHEN** 用户打开窗口，尚未载入文件
- **THEN** 画板视口背景为 `#0f172a`
- **THEN** 源码编辑器背景为 `#0f172a`，正文颜色为 `#e2e8f0`

### Requirement: Draw black node cards with light gray ink
节点卡片的填色 SHALL 为 `#000000`。节点文字和普通边框 SHALL 为浅灰 `#d1d5db`。待运行节点的填色 MUST 仍是 `#fde68a`，其文字 MUST 为 `#1e293b`。断点边框 MUST 仍是 `#b91c1c`。这些颜色 MUST NOT 因切换到浅色而改变。

#### Scenario: Ordinary and pending nodes
- **WHEN** 画布上有一个普通节点、一个待运行节点和一个断点节点
- **THEN** 普通节点填色为 `#000000`，文字和边框为 `#d1d5db`
- **THEN** 待运行节点填色为 `#fde68a`，文字为 `#1e293b`
- **THEN** 断点节点的边框为 `#b91c1c`

### Requirement: Use readable ink on the dark surface
深色时，系统 SHALL 把画在深色背景上的普通边、条件边、边标签、编辑器正文和关键字改成浅色。函数范围标记的背景 MUST 仍是 `#fde68a`，标记内的文字 MUST 是 `#1e293b`。

#### Scenario: Edges and labels on a dark canvas
- **WHEN** 深色画布上已有一条普通边和一条带标签的条件边
- **THEN** 普通边为 `#cbd5e1`
- **THEN** 条件边和它的标签为 `#7dd3fc`

#### Scenario: Keyword and jump mark on a dark editor
- **WHEN** 深色编辑器里有关键字 `def`，并且一次节点跳转标出了函数范围
- **THEN** 关键字为 `#93c5fd`
- **THEN** 标出范围的背景为 `#fde68a`，该范围内的文字为 `#1e293b`

### Requirement: Switch the work surface without reloading
系统 SHALL 在工具栏提供可勾选的「深色背景」，打开窗口时默认勾选。取消勾选后 MUST 恢复现在的浅色外观，再次勾选 MUST 回到深色。切换 MUST NOT 移动节点、修改编辑器文本或重新载入文件。已经标出的函数范围 MUST 在切换后仍然标出，并且文字在当前外观下可读。

#### Scenario: Uncheck restores the light colors
- **WHEN** 用户取消勾选「深色背景」
- **THEN** 画板视口和源码编辑器不再使用 `#0f172a`
- **THEN** 普通边为 `#475569`，条件边为 `#0369a1`，关键字为 `#1d4ed8`
- **THEN** 节点位置和编辑器文本与切换前相同

#### Scenario: Check again returns to dark
- **WHEN** 用户再次勾选「深色背景」
- **THEN** 画板视口和源码编辑器背景回到 `#0f172a`
- **THEN** 普通边回到 `#cbd5e1`

#### Scenario: An existing jump mark follows the switch
- **WHEN** 深色下已经标出函数范围，用户取消勾选后再勾选「深色背景」
- **THEN** 函数范围仍然标出，背景仍为 `#fde68a`
- **THEN** 深色下该范围文字为 `#1e293b`，浅色下该范围文字不是 `#e2e8f0`

### Requirement: Keep the chrome light and the info box black
菜单栏、工具栏和状态栏的背景 MUST NOT 为 `#0f172a`。系统对话框 MUST 保持系统默认背景。底部信息框 SHALL 使用黑色背景 `#000000` 和浅色正文 `#e2e8f0`，并且 MUST NOT 因取消「深色背景」而变回浅色。

#### Scenario: Info box stays black while the chrome stays light
- **WHEN** 窗口处于默认深色
- **THEN** 底部信息框背景为 `#000000`，正文颜色为 `#e2e8f0`
- **THEN** 菜单栏、工具栏和状态栏的背景都不是 `#0f172a`

#### Scenario: Light mode does not restore the info box
- **WHEN** 用户取消勾选「深色背景」
- **THEN** 底部信息框背景仍为 `#000000`

### Requirement: Use black frames
画板视口、源码编辑器和底部信息框 SHALL 使用 `1px solid #000000` 边框。画板与编辑器之间的分隔条 SHALL 为黑色。深色时，画板和源码编辑器的滚动条 MUST 为黑色。切到浅色后，画板和编辑器的边框 MUST 仍是黑色。

#### Scenario: Frames stay black in both appearances
- **WHEN** 用户取消「深色背景」后再勾选
- **THEN** 画板视口、源码编辑器和底部信息框的边框都含有 `1px solid #000000`
- **THEN** 深色时画板与编辑器之间的分隔条为黑色

### Requirement: Do not remember the choice
切换外观 MUST NOT 写入或修改任何文件。新打开的窗口 MUST 以深色开始。一个窗口的切换 MUST NOT 改变另一个已经打开的窗口。

#### Scenario: A second window stays dark
- **WHEN** 用户在一个窗口里取消「深色背景」，然后打开另一个窗口
- **THEN** 新窗口的画板和源码编辑器背景为 `#0f172a`
- **THEN** 第一个窗口仍然是浅色
- **THEN** 这次切换不产生新文件，也不修改已有的 `layout.json`
