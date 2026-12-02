# Tasks

## 1. 拆分参数

- [x] 1.1 在 `graphcanvas/run_gates.py` 增加纯函数：成功时返回 `list[str]`，未闭合引号时返回明确失败而不是抛给界面。引号外的空白才分隔；成对的双引号或单引号剥掉并把内部收进当前参数；引号内外的反斜杠和 `#` 都是普通字符；空串和只有空白得到空列表；`""` 是一个空参数；`foo"bar baz"` 粘成一个参数。不调用 shell，不用 `shlex`。验收：`python -m unittest tests.test_run_gates` 通过。用例覆盖 `alpha beta`、`alpha "beta gamma"`、`alpha 'beta gamma'`、`C:\temp\a #keep`、`alpha "" beta`、`foo"bar baz"`、只有空白、未闭合的双引号和单引号。

## 2. 运行器设置 sys.argv

- [x] 2.1 `start` 带非空字符串列表 `arguments` 时，在执行用户文件的线程里、`exec` 之前设置 `sys.argv = [path, *arguments]`，`path` 用命令里的同一字符串。字段缺失或空列表时不赋值。元素不是字符串时按现有错误事件结束这次运行，且不执行用户文件。`resume` 不赋值。验收：`python -m unittest tests.test_runner` 通过。用一份在 `__main__` 里打印 `sys.argv` 的文件：不带 `arguments` 与 `"arguments": []` 的打印相同，且第一项不是该文件路径；`["alpha", "beta gamma"]` 时依次为该路径、`alpha`、`beta gamma`。类型不对时有错误事件、标记文件不出现。停下后再 `resume`，已经打印的 `sys.argv` 不变，且不会再打印一份新的。

## 3. 顶部栏输入框

- [x] 3.1 在主工具栏分隔条之后、`run_button` 之前加 `QLineEdit`，占位「命令行参数」，`maximumWidth` 为 320，不放进 `_debug_actions`。回车与点击「运行」都走 `_begin`。验收：`python -m unittest tests.test_run_window` 里新增的布局用例通过，并仍通过原有的只显示运行、运行中显示单步继续停止。用例覆盖：空闲时输入框在运行按钮左侧且可见；进程启动后输入框仍可见而运行按钮不可见；`maximumWidth` 为 320；主工具栏仍有「保存」和「深色背景」。
- [x] 3.2 `_begin` 在已打开、可识别、已保存之后才拆参数。空列表不往 `start` 放 `arguments`；非空才放。未闭合则 `_refuse`，状态栏含「引号没有成对」，不调用 `_launch`。单步和继续仍只发原来的 `resume`。验收：`python -m unittest tests.test_run_window` 通过。用打印 `sys.argv` 的图：空框与只有空白的输出相同，且第一项不是该文件路径；输入 `alpha "beta gamma"` 后依次为该路径、`alpha`、`beta gamma`；输入 `"alpha` 后不启动进程、只显示运行、状态栏含「引号没有成对」。停在节点前改掉输入框再单步，已打印的 `sys.argv` 不变，并且没有新的运行进程。
- [x] 3.3 仅在 `_read_into_window` 读取成功且路径与当前不同时清空输入框。同一路径、取消未保存询问、读取失败都保留。新窗口为空，不把参数写入文件。验收：`python -m unittest tests.test_run_window` 通过。用例覆盖：成功打开另一份文件后框为空；再次载入同一路径后文字还在；未保存并取消后文字和当前文件都不变；无效 UTF-8 读取失败后文字和当前文件都不变；新窗口 `text()` 为空，打开窗口不创建 `layout.json`。

## 4. 串起来核对

- [x] 4.1 确认原有运行、调试按钮和运行器测试没有被带坏。验收：`python -m unittest discover -s tests` 通过。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
