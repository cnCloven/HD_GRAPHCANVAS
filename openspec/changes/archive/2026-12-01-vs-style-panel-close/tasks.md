# Tasks

## 1. 右上角的关闭叉

- [x] 1.1 在 `graphcanvas/window.py` 用固定 22×22 的自绘按钮换掉安装条和底部消息栏上的「关闭」文字按钮。按钮文字为空，提示为「关闭」，对象名分别是 `installClose` 和 `messageClose`。安装条上它是「安装」右侧的最后一项，消息栏上它在标题行「清空」之后、最右侧。点击仍只取消对应的「安装包」或「底部消息栏」勾选。`tests/test_window_panels.py` 里按按钮文字「关闭」查找的用例改为按 `messageClose` 查找。验收：`python -m unittest tests.test_window_panels` 通过。覆盖两处文字为空、提示为「关闭」、`installClose` 是安装条布局最后一项、点击安装叉只藏安装条且消息栏和主窗口仍在、点击消息叉只藏消息栏且再次打开后原文字还在。

- [x] 1.2 同一个按钮画出 Windows 标题栏式的叉，不放进 `apply_theme`。静止时无边框、背景透明，两条对角线为 `#e2e8f0`；`enterEvent` 后背景铺满 `#c42b1c`、叉为 `#ffffff`；`leaveEvent` 后回到静止。绘制关闭抗锯齿。验收：`python -m unittest tests.test_window_panels` 通过，其中用 `grab()` 取样：静止时笔画中段为 `#e2e8f0`、外缘不是浅色框；调用 `enterEvent` 后背景为 `#c42b1c`、叉为 `#ffffff`。取消勾选「深色背景」后，静止和悬停的取样与勾选时相同。

## 2. 串起来核对

- [x] 2.1 确认其余测试没有被带坏。验收：`python -m unittest discover -s tests` 通过。
