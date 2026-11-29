# Tasks

## 1. 默认深色工作区

- [x] 1.1 打开窗口时把画板视口背景设为 `#0f172a`，源码编辑器只用自己的样式表设为背景 `#0f172a`、正文 `#e2e8f0`。工具栏追加可勾选的「深色背景」，默认勾选，且不给菜单栏、工具栏、运行栏、状态栏或运行栏里的三个文本框加样式。验收：`tests/test_theme.py` 在离屏创建空 `MainWindow`，断言视口背景刷和源码编辑器样式表含有上述颜色；`initial_state`、`state_view`、`output_view` 的样式表以及菜单栏、工具栏、状态栏的背景都不是 `#0f172a`；存在文本为「深色背景」且已勾选的工具栏动作。`python -m unittest tests.test_theme` 通过。

## 2. 深色上可读的颜色

- [x] 2.1 边和标签按当前外观就地着色，不清理场景。深色普通边 `#cbd5e1`，条件边和标签 `#7dd3fc`；浅色仍是 `#475569` 和 `#0369a1`。`draw()` 使用窗口当前的深色状态。关键字高亮保留在窗口上，深色 `#93c5fd`，浅色 `#1d4ed8`。验收：把 `tests/fixtures.py` 的 `CONDITIONAL` 载入默认窗口后，普通边、条件边和标签为深色色值，编辑器里 `def` 的前景为 `#93c5fd`。同时改 `tests/test_blank_window.py` 的 `EdgeShapeTests`，去掉对 `#475569` 和 `#0369a1` 的断言，保留实线/虚线。`python -m unittest tests.test_theme tests.test_blank_window` 通过。
- [x] 2.2 不改 `NodeItem.paint` 的填色、文字和断点边框。验收：在 `tests/test_theme.py` 里关闭抗锯齿，把短名字节点画进图像；卡片内部避开文字处，普通节点为 `#f8fafc`，待运行节点为 `#fde68a`；文字像素为 `#1e293b`；断点节点边线上的像素为 `#b91c1c`。`python -m unittest tests.test_theme` 通过。

## 3. 切换且不写文件

- [x] 3.1 取消勾选后视口改回 `NoBrush`、源码编辑器样式表清空，并给已有边和关键字涂回浅色；再次勾选回到深色。切换不得调用 `scene.clear()`，也不得改编辑器文本。已有函数范围时按当前外观重新设置标记：背景始终 `#fde68a`，深色前景 `#1e293b`，浅色不把前景设成 `#e2e8f0`。验收：载入 `SAMPLE`，跳到一个函数节点后切换两次，节点坐标和编辑器文本不变，边的颜色和标记颜色符合规格。`python -m unittest tests.test_theme` 通过。
- [x] 3.2 切换不写文件，窗口之间互不影响。验收：在临时目录载入一份 `.py` 并生成 `layout.json` 后切换外观，该文件字节不变，目录里不出现新文件；另一个新 `MainWindow` 仍是深色，而前一个窗口保持浅色。`python -m unittest tests.test_theme` 通过。

## 4. 串起来核对

- [x] 4.1 确认主题改动没有带坏解析、载入和运行测试。验收：`python -m unittest discover -s tests` 通过。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
