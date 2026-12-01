# Tasks

## 1. 可关闭、可调高度的消息栏

- [x] 1.1 中央区域改为竖直分隔：上面保持画布与源码的左右分隔，下面是现有消息框。分隔子项不可折叠，消息框保留最小高度，手柄为黑色。验收：`python -m unittest tests.test_window_panels.MessageBarLayoutTests` 通过。把分隔条设到最小后消息框仍然可见，且「底部消息栏」仍勾选。
- [x] 1.2 「工具」之后增加「窗口」，其中「底部消息栏」可勾选，并与消息框可见性绑定。消息框标题行在「清空」旁有「关闭」，关闭即取消勾选。打开窗口时消息框可见。关闭不清文字、不另开消息框、不写文件。一个窗口的开关和高度不影响另一个。验收：`python -m unittest tests.test_window_panels.MessageBarVisibilityTests tests.test_blank_window` 通过。覆盖关闭后再勾选、两个窗口互不影响、以及开关前后仓库与临时图目录都没有新文件。
- [x] 1.3 运行开始时若消息框隐藏则显示并勾选菜单；开始之后的输出追加不再改变可见性。验收：`python -m unittest tests.test_window_panels.MessageBarRevealTests` 通过。隐藏后开始运行，消息框变为可见；运行已经开始后再关闭，随后追加的输出留在框里且框保持不可见。

## 2. 嵌在主窗口里的安装条

- [x] 2.1 去掉「工具」里的「安装包」和包名对话框。「解释器」仍在「工具」。「窗口」增加可勾选的「安装包」。安装条嵌在消息框上方：左输入框、右「安装」、旁有「关闭」。空输入时占位为「请输入要安装的python包」、颜色 `#64748b`，且不是正文。安装条背景 `#000000`，取消「深色背景」后不变。两个都隐藏时下面不占高度；只隐藏消息框时下面只留安装条一行。验收：`python -m unittest tests.test_window_panels.InstallStripTests tests.test_theme` 通过。断言「工具」没有「安装包」、占位文字与颜色、浅色下背景仍为 `#000000`。
- [x] 2.2 安装改用独立的 `QProcess`，参数与环境仍来自 `plan_install` 和跑图同一套环境，不放进跑图的 `Job`。标准输出和标准错误追加到消息框，开始时不清空；返回码非 0 时追加「安装失败」。进行中禁用「安装」。回车与按钮同一路径。空白输入不启动进程、不追加文字、不因此打开消息框。跑图进程仍在时不启动进程，拒绝原因追加到消息框并打开消息框，原运行命令不变。关掉安装条不结束这次安装；关闭窗口时结束安装进程。验收：`python -m unittest tests.test_run_window.InstallMenuTests tests.test_interpreter.InstallTests` 通过。运行中安装不启动 pip，消息框保留原有输出并含有未执行。另有用例：含空格的输入仍是参数列表的最后一项，且没有经过 shell。
- [x] 2.3 安装开始时若消息框隐藏则显示。更新 README：运行图一节改为从「窗口」打开安装条，不再写「工具 → 安装包」；消息框一句说明可以关闭，关闭后文字还在，运行或安装开始时会再显示。验收：`python -m unittest tests.test_window_panels.MessageBarRevealTests` 通过，且 README 与 `specs/window-panels/spec.md`、`specs/run-trace/spec.md` 的上述句子一致。

## 3. 串起来核对

- [x] 3.1 确认其余测试没有被带坏。验收：`python -m unittest discover -s tests` 通过。
- [x] 3.2 全部任务完成后重新打包。先运行 `python -m PyInstaller packaging/graphcanvas.spec --noconfirm`，成功后再运行 `python packaging/bundle_python.py --dest dist/graphcanvas`。验收：两条命令都成功，且 `dist/graphcanvas` 里同时有画布可执行文件和 `python\python.exe`。任一条失败就停，不把产物说成已更新。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
