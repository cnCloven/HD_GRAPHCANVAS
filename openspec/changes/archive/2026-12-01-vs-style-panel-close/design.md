# Design

## Context

安装条在 `_build_install_strip`：一行里是输入框、「安装」、文字按钮「关闭」。底部消息栏在 `_build_run_bar`：标题行右侧是「清空」和文字按钮「关闭」。两者的 `clicked` 都只是把对应的可勾选 `QAction` 设为未勾选。`apply_theme` 只改画布和源码编辑器的样式，不碰这两块的黑底。见 proposal.md 的 Why。外观与点击结果见本变更的 `window-panels` 增量规格。

## Goals / Non-Goals

**Goals:**

- 两处关闭控件共用同一种绘制，文字为空，叉和悬停色由控件自己画。
- 点击路径仍是取消对应菜单勾选。

**Non-Goals:**

- 不改主窗口标题栏，不加按下态的更深红色，不改「清空」「安装」和菜单文字。
- 不把面板改成 `QDockWidget`。

## Decisions

### 1. 自绘小按钮，不用文字「×」

在 `graphcanvas/window.py` 增加一个固定 22×22 的按钮子类。`text()` 为空，`toolTip` 为「关闭」。`paintEvent` 不画边框：静止时背景透明，悬停时铺满 `#c42b1c`。叉是内缩约 6 像素的两条对角线，静止 `#e2e8f0`，悬停 `#ffffff`，关闭抗锯齿，避免取样测到半透明边。`enterEvent` / `leaveEvent` 记下悬停并刷新。

安装条上该按钮的对象名是 `installClose`，放在「安装」之后。消息栏上是 `messageClose`，放在「清空」之后、标题行最右。点击仍连接到 `_install_action.setChecked(False)` 或 `_message_action.setChecked(False)`。

备选：按钮文字用「×」，颜色交给样式表。规格要求控件上没有文字，而且字体里的乘号不是标题栏那两笔。备选：`QIcon` 的 Normal / Active。Qt 的 Active 表示窗口是否活动，不是指针悬停，颜色对不上。

### 2. 不接入主题切换

关闭叉的颜色写在这个按钮里，不放进 `apply_theme`。安装条和消息栏本来就不随「深色背景」变，叉也不变。

备选：跟随浅色主题把叉改成深色。规格要求取消「深色背景」后外观不变。

### 3. 测试靠对象名、提示和像素，不靠按钮文字

`tests/test_window_panels.py` 里按 `text() == "关闭"` 找消息栏关闭钮的用例改为找 `messageClose`。另测两处 `text()` 为空、`toolTip` 为「关闭」、`installClose` 是安装条布局的最后一项。颜色用 `grab()`：静止时对角线上的像素为 `#e2e8f0`，按钮边缘不是浅色框；对控件调用 `enterEvent` 后再抓图，背景为 `#c42b1c`、叉为 `#ffffff`。取消「深色背景」后重复静止与悬停各一次。点击 `installClose` 只藏安装条；点击 `messageClose` 只藏消息栏且文字还在。

## Risks / Trade-offs

- [离屏环境下真实鼠标进不了控件] → 测试直接调用 `enterEvent` / `leaveEvent`，走的是同一绘制路径。
- [22×22 比输入框矮，垂直上不在行的最上沿] → 安装条只有一行，按钮仍是该行最右一项，不另起标题行，因此不会把「只剩安装条一行」撑高。
- [抗锯齿会让取样颜色漂移] → 绘制关闭抗锯齿，取样点落在笔画中段而不是端点。

## Migration Plan

无数据迁移。旧的文字按钮删除即可，没有要保留的状态。
