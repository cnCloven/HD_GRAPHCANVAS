# HD_GRAPHCANVAS

在本机打开一份 LangGraph 的 Python 文件，从语法树画出节点和边，并在另一个进程里运行这份文件的 `__main__`。可以在普通节点上打断点，停在该节点执行之前，查看运行消息。

窗口进程不导入、不执行用户文件。打开或拖入文件只做解析。只有点击「运行」才会执行。

## 能做什么

- 打开或拖入一个 `.py`。识别其中的 `StateGraph`、`add_node` 和边，画到画布上。
- 左键点击节点，跳到对应函数。拖动节点后，坐标写入该文件旁边的 `layout.json`。
- 在普通节点上右键设置或取消断点。`START` 和 `END` 不能作为断点。断点不写入源码。
- 「运行」在独立进程中执行该文件的 `__main__`。没有断点时一直跑完。
- 停在断点前时，可以用「单步」走到下一个普通节点前，或用「继续」跑到下一个断点或结束。单步和继续不会另起一次运行，也不会把消息框里的文字送回图。
- 节点名、节点自己的打印和未捕获异常出现在画布下方的消息框里，不写入源码编辑器。消息框可以关闭，关闭后文字还在；运行或安装开始时会再显示。
- 文本框有未保存修改时，运行前只询问保存或取消。取消则不运行。
- 关闭窗口时结束这次运行进程。

画布不向图提供初始 state。样本由文件自己的 `__main__` 定义并调用 `invoke`。条件边实际走到哪里，不会被画成新的边。

## 示例

- `main.py`：`greet` → `process` 的直线图。直接运行时用 `{"message": "世界", "processed": false}`。
- `branch_demo.py`：工单分类，含条件边和 `auto_fix` → `verify` 的环。直接运行时会依次跑四条样本。

在画布里打开其中一个文件，再点「运行」。

## 从源码启动

需要 Python 3.11。

```bash
pip install -r requirements.txt
python -m graphcanvas
```

运行测试：

```bash
python -m unittest discover -s tests
```

## Windows 打包程序

Release 里的 `graphcanvas-windows-x64.zip` 是已经打好的窗口程序。解压整个文件夹，运行其中的 `graphcanvas.exe`。不要只拷贝 exe。它依赖旁边的 `_internal`，还依赖同目录的 `python` 和 `runner`。发布时必须带上整个目录。

打包程序运行图时，默认启动旁边的 `python\python.exe`，不会再开一个画布窗口，也不会去搜索系统里的 Python。它只执行你打开的那一个 `.py`，不会去导入该文件旁边的其他模块。图能导入的模块以当前解释器为准，只冻在 `_internal` 里的模块（包括 PySide6）图是看不见的。自带解释器已有 langgraph。菜单「工具 → 解释器」可以改选另一个 `python.exe`。「窗口」里的「安装包」打开安装条，把指定的包装进当前解释器。

在另一台 64 位 Windows 上打包并发行时，用 Python 3.11，在仓库根目录执行。这台机器要能访问 pypi.org、www.python.org，上传附件时还要能连上 uploads.github.com。只通 api.github.com 不够，附件传不上去。

```bash
pip install -r requirements.txt
pip install pyinstaller
python -m unittest discover -s tests
python -m PyInstaller packaging/graphcanvas.spec --noconfirm
python packaging/bundle_python.py --dest dist/graphcanvas
```

两条打包命令的顺序不能反。PyInstaller 会清空 `dist/graphcanvas`，捆绑脚本必须在它后面。`bundle_python.py` 下载 Python 3.11.9 的 embed-amd64（缓存在临时目录的 `graphcanvas-python-cache`），打开 `import site`，把 `Lib\site-packages` 和 `../runner` 写进 `python311._pth`，再装上 pip 以及与当前环境相同版本的 langgraph，并把 `graphcanvas/__init__.py`、`graphcanvas/runner.py` 拷到 `runner\graphcanvas\`。脚本结束前会用自带解释器检查 `import graphcanvas.runner` 和 `import langgraph`。检查失败就不要发行。

打成 zip 时，压缩包里要有一层 `graphcanvas` 文件夹，其中直接放着 `graphcanvas.exe`、`_internal`、`python`、`runner`。不要只压 exe。

```bash
python -c "import zipfile; from pathlib import Path; root=Path('dist/graphcanvas'); out=Path('dist/graphcanvas-windows-x64.zip'); out.unlink(missing_ok=True); z=zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6); [z.write(p, Path('graphcanvas')/p.relative_to(root)) for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts]; z.close()"
```

产物是 `dist/graphcanvas-windows-x64.zip`。发行页已有 v0.2.0、但没有附件时，不要再建一个同名 Release，把 zip 传上去即可：

```bash
gh release upload v0.2.0 dist/graphcanvas-windows-x64.zip --clobber
```

以后发新版本再新建。把 `vX.Y.Z` 换成新标签，标签会指向当时的 `main`：

```bash
gh release create vX.Y.Z dist/graphcanvas-windows-x64.zip --target main --title "vX.Y.Z" --notes "说明"
```

## 规格

行为规格在 `openspec/specs/`：

| 规格 | 内容 |
| --- | --- |
| `graph-canvas` | 从语法树画节点和边，点击跳转，拖动保存坐标 |
| `node-source-editor` | 源码编辑与保存 |
| `graph-file-open` | 空白画布上打开或拖入文件，打开时不执行 |
| `run-trace` | 运行 `__main__`，消息框，断点前停下 |
| `debug-controls` | 顶部的运行、单步、继续、停止 |
| `runner-lifetime` | 关闭窗口时结束运行进程 |
| `packaged-graph-run` | 打包程序如何运行单个图文件 |
| `graph-interpreter` | 选择解释器，并把包装进当前解释器 |
| `canvas-editor-theme` | 深色画布和编辑器 |

这些规格的提案和设计归档在 `openspec/changes/archive/`。
