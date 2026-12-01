# Design

## Context

见 `proposal.md` 的 Why。行为见 `specs/graph-interpreter/spec.md` 与 `specs/packaged-graph-run/spec.md`。

窗口在 `graphcanvas/window.py` 里用 `QProcess` 启动运行器。`runner_arguments` 在冻结时返回 `[exe, "--runner"]`，源码时返回 `[python, "-m", "graphcanvas.runner"]`。`_runner_environment` 复制窗口进程的环境，再把仓库根目录加进 `PYTHONPATH`。`graphcanvas/runner.py` 不导入 PySide6，钩子打在本进程的 `Pregel.invoke` 上，并且会把图所在目录从 `sys.path` 去掉。关窗时由 `Job` 结束这个子进程。

## Goals / Non-Goals

**Goals:**

- 解释器路径、环境裁剪、选择记在哪里，都可以不打包就测。真正的 exe 和自带解释器只做一次冒烟。
- 跑图的进程和装包的进程是同一个解释器。钩子和图仍在这个进程里。

**Non-Goals:**

- 不把窗口改成由自带解释器启动。窗口仍用现有的 PyInstaller exe。
- 不在第一次打开时下载 Python，也不在缺模块时自动 pip。
- 不迁移已装的包，不提供卸载，不把用户输入当成完整的 pip 命令行。
- 不支持 conda 的激活脚本。用户选的是一个 `python.exe`。
- 不把图所在目录放回 `sys.path`。

## Decisions

### 1. 两条启动方式用同一种命令

运行器参数一律是 `[解释器的绝对路径, "-m", "graphcanvas.runner"]`。冻结与否不再改变参数形状。打包后的默认解释器是工具目录里的 `python\python.exe`，源码方式的默认解释器是 `sys.executable`。窗口不再用 `[exe, "--runner"]` 跑图。`packaging/entry.py` 的 `--runner` 可以留下，但窗口不走它。

备选：打包后仍启动 exe，只把 `user-site` 加进 `sys.path`。冻住的导入器不读普通 site-packages，带 `.pyd` 的包也对不上，这是上一轮否掉的做法。

### 2. 自带解释器用官方嵌入式包，并改 `python311._pth`

发布目录：

```
graphcanvas/
    graphcanvas.exe
    _internal/          窗口自己的依赖。不往这里 pip
    python/             嵌入式 Python 3.11 x64，含 python.exe 与 python311.dll
    runner/graphcanvas/ 只有 __init__.py 和 runner.py
```

嵌入式包有 `python311._pth` 时会忽略环境变量 `PYTHONPATH`。因此 `._pth` 里要留下 `python311.zip` 和 `.`，打开 `import site`，并写上 `Lib\site-packages` 与 `../runner`。打包脚本在有网络的机器上，把当前环境里已安装的 langgraph 版本装进这份解释器，再把 runner 源码从仓库拷过去。zip 本身不再下载。

exe 的 Analysis 可以不再收集 langgraph。窗口进程不导入它。钩子要用的那一份在自带解释器里，版本与打包当时的开发环境一致，避免和测试里的钩子接口分叉。

备选：再带一份完整的官方安装目录。它认 `PYTHONPATH`，但体积更大，而且和嵌入式包要维护两套布局。用户另选的系统解释器才靠 `PYTHONPATH`，自带的那份靠 `._pth`。

### 3. 环境裁剪是纯函数

从窗口环境复制一份，删掉 `PYTHONHOME`、`PYTHONPATH`、`PYTHONEXECUTABLE`、`_MEIPASS2`，以及所有以 `_PYI_` 开头的名字，然后把 `PYTHONPATH` 设成唯一的 runner 源码目录。`PATH` 保留。`QProcess` 用这份环境，并以绝对路径启动解释器，这样先加载解释器自己目录里的 `python311.dll`。

源码方式的 runner 目录就是仓库根（里面有 `graphcanvas` 包）。打包后的 runner 目录是 exe 旁边的 `runner\`。检查解释器能不能用、以及 pip，都用同一份裁剪，不用 `-I` 或 `-S`，否则 site-packages 里的 langgraph 会被隔离掉。

备选：只在发现启动失败后再清环境。那样用户选中的系统解释器会先被窗口的 `PYTHONHOME` 带崩，失败信息也不像缺模块。

### 4. 选择记成「默认」或「一条绝对路径」

没有记录，或记录为默认，就用第 1 条的默认解释器。不把自带解释器的绝对路径写进文件，避免整夹移动后路径失效。用户选中的路径原样保存。

打包后写在 exe 所在目录的 `interpreter.json`。源码方式写在用户目录下的 `graphcanvas\interpreter.json`（Windows 用 `%APPDATA%`），不写进仓库。记录写失败时说明原因，不改去搜索 PATH。

选中时用裁剪后的环境执行 `import langgraph.pregel` 和 `import langgraph.checkpoint.memory`。失败则说明原因，不写记录，也不启动图。运行时若记录里的文件已经不在，说明原因并拒绝这一次运行，不悄悄退回默认解释器。

已有运行进程时，新选择只写入记录。当前 `QProcess` 不动，下一次 `_launch` 才读新路径。

备选：把选择写进图旁边的 `layout.json`。那会把本机解释器路径放进可以跟着图走的文件里。

### 5. 安装包只接受一个要求说明符

「安装包」对当前解释器执行 `[python, "-m", "pip", "install", 说明符]`，说明符是单独一个参数，不经 shell。输出追加到现有消息框，不写入编辑器，也不另开窗口。当前运行进程仍在时直接拒绝，不调用 pip。缺模块的运行失败路径不调用 pip。

备选：允许用户输入任意 pip 参数。那和「指定一个包」不是同一件事，也更难判断装进了哪里。

## Risks / Trade-offs

- [嵌入式包的 `._pth` 漏了 `../runner`，图能启动解释器但找不到运行器] → 打包脚本写完 `._pth` 后，用这份解释器执行一次 `import graphcanvas.runner`，不过就不把目录当发布产物。
- [自带解释器里的 langgraph 和钩子所用的接口不一致] → 按打包机器上已安装的版本安装，不用未固定的最新版。冒烟仍跑示例图的断点停下。
- [只检查 `import langgraph` 仍可能在真正跑图时接口不符] → 检查的是钩子实际导入的那两个模块，而不是包名是否存在。
- [工具目录不可写（例如放进 Program Files）导致选择存不下] → 发布形态仍是用户目录里的 zip。写失败时说明，不搜索系统 Python。
- [exe 不再携带 langgraph 后，旧图若依赖冻进包里的 PySide6，会变成缺模块] → 这是提案里的破坏性变更。README 写明图的导入以当前解释器为准，需要 PySide6 时对当前解释器安装。
- [`tests/test_run_gates.py` 和 `tests/test_run_window.py` 仍期望 `--runner`] → 改成期望绝对路径加 `-m graphcanvas.runner`。不把旧的 `dist/graphcanvas` 当验收对象。

## Migration Plan

没有要迁移的用户数据。发布时用带 `python\` 和 `runner\` 的整夹替换旧的 `dist/graphcanvas/`。只拷贝 exe 仍然不够。

退回：恢复 `runner_arguments` 的 `[exe, "--runner"]`，运行器继续打进 exe，并重新把 langgraph 收进 Analysis。`interpreter.json` 没有别的读者，留在目录里无害。

## Open Questions

无。自带解释器的布局、环境裁剪、选择的存放位置，以及安装时不接受任意 pip 参数，都已经写进上面的决定。
