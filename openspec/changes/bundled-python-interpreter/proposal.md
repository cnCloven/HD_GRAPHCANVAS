# Proposal

## Why

打包后的程序把运行器收进 exe，图只能导入冻进 `_internal` 的模块。用户不能在工具里给图安装指定的包，也没有一个真正的 `python.exe` 可以切换。自带一份解释器之后，双击使用的人仍然不必另装 Python，跑图和 pip 都有落点。

## What Changes

- **BREAKING** 打包后的程序运行图时不再再次启动自身。默认启动工具目录里自带的 Python 3.11。这次启动不打开第二个画布窗口。
- 自带解释器随发布包一起提供，首次打开不下载。其中预装 pip 和 langgraph。窗口仍是现有的 PyInstaller exe，包装进解释器，不装进 `_internal`。
- 窗口提供解释器选项。默认是自带解释器。用户可以改选另一个 `python.exe`。未改选时，系统不去搜索系统里的 Python。
- 源码方式启动时，默认解释器仍是启动窗口的那个 Python，不在仓库里放一份解释器。
- 启动运行器之前，交给子进程的环境去掉 `PYTHONHOME`、`PYTHONPATH`、`PYTHONEXECUTABLE`、`_MEIPASS2` 以及以 `_PYI_` 开头的变量，再把 `PYTHONPATH` 只指到随工具提供的 runner 源码。解释器用绝对路径启动。
- 运行器仍只执行用户载入的那一个 `.py`，不把该文件所在目录放进模块搜索路径。
- 图的导入只看当前解释器里有的模块，不再看见仅仅冻进 exe 的模块（包括 PySide6）。当前解释器缺少模块时，运行失败并说明模块名，窗口保持打开。
- 用户可以让工具对当前选中的解释器执行 pip 安装指定的包。安装不会自动发生。切换解释器不迁移已经装过的包。
- 另选的解释器若不能导入 langgraph，在选中时说明，不把它当成一次运行失败。
- 解释器选择在打包后记在工具目录，源码启动时记在用户目录，不写进仓库。正在运行时，切换留到下一次运行才生效，也不对正在使用的解释器安装包。

## Capabilities

### New Capabilities

- `graph-interpreter`: 选择跑图和安装包所用的 Python。打包后默认使用工具自带的解释器，启动前裁剪子进程环境，并只把包装进当前解释器。

### Modified Capabilities

- `packaged-graph-run`: 打包程序改为默认启动自带解释器，而不是再次启动 exe。缺模块改为当前解释器里没有的模块。只加载用户打开的那一个文件这一条保持不变。

## Impact

- `graphcanvas/run_gates.py` 的 `runner_arguments` 今天在冻结时返回 `[exe, "--runner"]`。`tests/test_run_gates.py` 与 `tests/test_run_window.py` 锁的是这个命令。
- `graphcanvas/window.py` 的 `_launch` 与 `_runner_environment` 负责启动和子进程环境。菜单目前只有「文件 → 打开」。运行器进程仍由现有的 Job 在关窗时结束。
- `graphcanvas/runner.py` 不导入 PySide6。打包时需要一份可被外部解释器导入的 runner 源码，以及工具目录下的 `python\`。`packaging/graphcanvas.spec` 今天把 langgraph 打进 exe，运行器改走自带解释器之后，exe 不再为了跑图而携带它。
- `requirements.txt` 仍是窗口和测试的依赖。自带解释器另有自己的一组预装包。
- 断点、单步、消息框、关闭窗口结束运行进程这些行为不变，只要钩子仍打在运行图的那一个进程里。
