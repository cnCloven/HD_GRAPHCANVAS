# Proposal

## Why

跑图会再起一个没有窗口的 runner。画布窗口关掉之后，这个进程还可能活着，任务管理器里仍是 `graphcanvas.exe`，并且一直占着可执行文件。

## What Changes

- 关闭画布窗口时，结束这个窗口自己启动的 runner。结束后，操作系统里不再有该进程。
- 画布进程一旦退出，它启动的 runner 也必须退出，不能只靠窗口关闭事件里那一次调用。
- 用户取消关闭（未保存修改时选择取消）时，不结束 runner。
- 不结束另一个画布窗口，也不结束那个窗口启动的 runner。
- 不清理父进程已经不在的旧 runner。那些要在任务管理器里单独结束。
- 不修改 `node-state-run` 与 `frozen-graph-runner` 的变更文件。前者已要求关闭窗口时结束当前运行；本变更补上「没有窗口的进程也确实消失」，并且不误伤其他窗口。

## Capabilities

### New Capabilities

- `runner-lifetime`: 画布窗口关闭或画布进程退出时，结束该窗口启动的 runner，且不影响其他画布。

### Modified Capabilities

- 无。`openspec/specs/` 里没有已归档的运行规格。`graph-canvas`、`graph-file-open`、`node-source-editor` 的要求不变。

## Impact

- `graphcanvas/window.py` 在启动 runner 时把它收进随画布进程一起结束的进程组，关闭窗口时仍主动结束它。
- 停跑、再次运行、载入另一份文件时结束当前 runner 的行为保持不变。
- 不新增运行依赖，也不改打包排除列表。源码方式 `python -m graphcanvas` 与打包后的 exe 都要满足。
