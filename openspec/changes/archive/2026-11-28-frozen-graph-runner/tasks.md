# Tasks

## 1. 启动分流

- [x] 1.1 纯函数按是否打包返回运行器参数：打包后是 `[可执行文件, "--runner"]`，否则是 `[python, "-m", "graphcanvas.runner"]`。验收：`python -m unittest tests.test_run_gates.RunnerCommandTests` 通过，覆盖这两种。
- [x] 1.2 `packaging/entry.py` 在导入 Qt 之前识别 `--runner`，转入 `graphcanvas.runner.main`；没有该参数时仍打开窗口。验收：`python packaging/entry.py --runner` 在收到空 stdin 后退出且退出码为 0，进程输出里不出现窗口标题「LangGraph 画布」；不带参数时仍由现有 `tests/test_cli.py` 覆盖空窗口。

## 2. 只加载一个文件

- [x] 2.1 `load_user_graph` 保留切换工作目录，不再把文件目录插入 `sys.path`。图文件导入同一目录的另一个模块时，`error` 事件的 `message` 含有该模块名，那个模块不被执行。验收：`python -m unittest tests.test_runner.SingleFileTests` 通过。夹具含 `helper.py` 和一个会导入它的图文件；运行后没有 `helper` 的标记文件。
- [x] 2.2 确认原有运行器测试仍按路径加载单个文件。验收：`python -m unittest tests.test_runner` 通过。

## 3. 窗口不再拒绝打包运行

- [x] 3.1 删掉打包后直接拒绝运行的分支。窗口用 1.1 的参数启动运行器。验收：`python -m unittest tests.test_run_window.RefuseTests` 通过。原先「打包后不能运行」的用例改为：打包标志为真、图已识别、初始 state 合法时，发出的命令含 `--runner`，并且不是空命令。
- [x] 3.2 源码方式的运行、断点和继续保持可用。验收：`python -m unittest tests.test_run_window` 通过。

## 4. 打包冒烟

- [x] 4.1 `packaging/graphcanvas.spec` 的 `excludes` 去掉 `langgraph`。验收：该文件的排除列表不再包含 `langgraph`。
- [x] 4.2 重新打包并让 exe 跑完示例图。验收：在仓库根目录执行 `python -m PyInstaller packaging/graphcanvas.spec` 成功；用 `dist/graphcanvas/graphcanvas.exe` 对一份临时的示例图发送运行器启动（`QT_QPA_PLATFORM=offscreen`，且 PATH 中不含 Python），最终 state 含有「你好！世界」且 `processed` 为 true，并且没有第二个窗口进程残留。若冒烟因没收进某个模块而失败，把该模块加入 `hiddenimports` 后重打，直到这次验收通过。

## 5. 串起来核对

- [x] 5.1 确认旧测试和图源码没有被带坏，且没有改到已完成的运行变更。验收：`python -m unittest discover -s tests` 通过，`git diff -- main.py` 为空，且 `openspec/changes/node-state-run` 没有本变更造成的差异。

## Workflow follow-up

- 实现并核对后再执行 `openspec-verify-change`。归档不在本次实现任务内。
