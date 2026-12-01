# Tasks

## 1. 解释器路径与环境

- [x] 1.1 把运行器参数改成一律 `[解释器绝对路径, "-m", "graphcanvas.runner"]`。没有已保存选择时，打包后的路径是工具目录下的 `python\python.exe`，源码方式是启动窗口的那个 Python，并且不读 PATH。验收：`python -m unittest tests.test_run_gates.RunnerCommandTests` 通过，覆盖这两种默认，以及 PATH 上另有 Python 时也不会选中它。
- [x] 1.2 新增纯函数：从父环境删掉 `PYTHONHOME`、`PYTHONPATH`、`PYTHONEXECUTABLE`、`_MEIPASS2` 和以 `_PYI_` 开头的变量，再把 `PYTHONPATH` 设成唯一的 runner 源码目录；`PATH` 保留。验收：`python -m unittest tests.test_interpreter.EnvironmentTests` 通过。父环境带有指向窗口目录的 `PYTHONHOME` 时，结果里没有该变量，且 `PYTHONPATH` 只有给定的 runner 目录。
- [x] 1.3 选择记在打包后的工具目录，或源码方式的用户目录（Windows 为 `%APPDATA%\graphcanvas\interpreter.json`）。无记录表示默认，不写入自带解释器的绝对路径。记录里的文件已不存在时返回错误，不退回默认。验收：`python -m unittest tests.test_interpreter.ChoiceTests` 通过，临时目录里覆盖「无记录」「自定义路径」「路径丢失」，且源码方式的记录不落在仓库里。

## 2. 窗口改用这个解释器启动

- [x] 2.1 `_launch` 用 1.1 的参数和 1.2 的环境启动，不再发出 `[exe, "--runner"]`。验收：`python -m unittest tests.test_run_window` 通过。原先断言 `--runner` 的用例改为：打包标志为真且没有已保存选择时，命令的第一项是工具目录里的 `python.exe`，其余为 `-m graphcanvas.runner`。
- [x] 2.2 确认图所在目录仍不进入模块搜索路径。验收：`python -m unittest tests.test_runner.SingleFileTests` 通过。

## 3. 选择解释器

- [x] 3.1 用裁剪后的环境检查解释器能否导入 `langgraph.pregel` 和 `langgraph.checkpoint.memory`，不使用 `-I` 或 `-S`。能导入才写入选择；不能则说明原因，不写记录，也不启动图运行。已有运行进程时只更新记录，不替换当前进程。验收：`python -m unittest tests.test_interpreter.ProbeTests` 通过。用当前开发解释器作为成功样本；用不存在的文件和一段不能导入 langgraph 的探针输出作为失败样本。另有用例：运行中改选时，已发出的运行命令不变，下一次解析到新路径。
- [x] 3.2 菜单「工具 → 解释器」调用 3.1，能恢复为默认。验收：`python -m unittest tests.test_run_window.InterpreterMenuTests` 通过。取消或探针失败后，选择文件的内容与打开对话框之前相同。

## 4. 安装包

- [x] 4.1 安装命令是 `[当前解释器, "-m", "pip", "install", 说明符]`，说明符单独一个参数，环境用 1.2 的裁剪。运行进程仍在时拒绝且不启动 pip。没有包名就取消时不安装。安装失败不改变已保存的选择。验收：`python -m unittest tests.test_interpreter.InstallTests` 通过，覆盖这四种输入，且参数列表里没有 shell 元字符被拆开。
- [x] 4.2 菜单「工具 → 安装包」把输出追加到画布下方的消息框，不写入编辑器。缺模块的运行失败路径不调用安装。验收：`python -m unittest tests.test_run_window.InstallMenuTests tests.test_runner.SingleFileTests` 通过。运行中打开安装时消息框说明未执行，且原运行进程的命令仍在。

## 5. 自带解释器与发布目录

- [x] 5.1 打包脚本准备嵌入式 Python 3.11 x64：保留 `python311._pth` 对 `python311.zip` 的引用，打开 `import site`，写上 `Lib\site-packages` 和 `../runner`，并装入与当前环境相同版本的 langgraph。把 `graphcanvas/__init__.py` 和 `graphcanvas/runner.py` 拷到 `runner\graphcanvas\`。验收：脚本在临时目录跑完后，该解释器执行 `import graphcanvas.runner` 与 `import langgraph` 成功，且 `sys.prefix` 位于 `python\` 下。单元测试不下载解释器。
- [x] 5.2 `packaging/graphcanvas.spec` 不再把 langgraph 收进 exe。验收：排除列表含有 `langgraph`，且 `python -m unittest tests.test_blank_window` 仍通过。
- [x] 5.3 更新 README 的打包一节：运行图默认启动旁边的 `python\python.exe`，可用「工具 → 解释器」改选，用「工具 → 安装包」装进当前解释器；图看不到只冻在 `_internal` 里的模块；发布时必须带上整个目录。验收：README 这些句子与 `specs/graph-interpreter/spec.md` 一致，且不再写「再次启动自身」。

## 6. 串起来核对

- [x] 6.1 重新打包并冒烟。验收：`python -m PyInstaller packaging/graphcanvas.spec` 成功后，发布目录含 `python\python.exe` 与 `runner\graphcanvas\runner.py`。用该 exe 在 `QT_QPA_PLATFORM=offscreen` 下运行示例图，最终 state 含有问候后的消息且处理标记为已处理，进程列表里没有第二个画布窗口。再对一份导入缺失模块的图运行，输出含该模块名，且 `python\` 的 site-packages 没有因此多出该模块。
- [x] 6.2 确认其余测试没有被带坏。验收：`python -m unittest discover -s tests` 通过。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
