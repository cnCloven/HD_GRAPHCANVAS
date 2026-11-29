# Design

## Context

见 `proposal.md` 的 Why。行为见 `specs/runner-lifetime/spec.md`。

`MainWindow.closeEvent` 已经调用 `_stop_process`，里面用 `QProcess.kill()`。打包后的 runner 是另一个没有窗口的 `graphcanvas.exe --runner`。窗口进程如果没走到这次 `kill()`，或者 `kill()` 没有把该进程打掉，它会继续占着 exe。`QProcess` 记的是这一扇窗口启动的那一个进程，不是系统里所有的 `graphcanvas.exe`。

## Goals / Non-Goals

**Goals:**

- 进程组的效果可以不打开窗口就测：把一个等待进程放进组，关掉组的句柄后，该进程消失。
- 窗口测试只断言操作系统里的进程号，不只看 `QProcess.state()`。

**Non-Goals:**

- 不扫描系统里所有 `graphcanvas.exe`。
- 不给已经脱离父进程的旧 runner 认领新的父进程。
- 不加 pywin32，也不改打包配置。

## Decisions

### 1. 用 Job Object，并且只装 runner

Windows 上创建一个 Job，设置 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`。runner 的 `processId()` 可用之后，把它 `AssignProcessToJobObject`。句柄挂在这扇窗口上，不挂到全局。

进程退出时操作系统关掉最后一个句柄，组里的 runner 会被一起结束。因此不必单靠 `closeEvent` 里那一次 `kill()`。`closeEvent` 里的 `kill()` 保留，用来在窗口还没销毁时就停掉暂停中的运行。

不把画布进程自己放进这个 Job。放进去会导致关句柄时把自己也结束。

备选：关闭时 `taskkill /IM graphcanvas.exe`。另一扇画布和它的 runner 也会被杀掉，和规格冲突。备选：只保留现在的 `kill()`。窗口进程被直接结束时，runner 仍然会留下。

### 2. 取消关闭不关句柄

未保存询问返回取消时，`closeEvent` 忽略关闭，不调用 `_stop_process`，也不关闭 Job 句柄。runner 继续等下一条命令。

两扇窗口各有一个 Job。关掉一扇只关闭它自己的句柄，另一扇的 runner 不在这个组里。

### 3. 用标准库 ctypes，非 Windows 只保留 kill

`ctypes` 调用 `kernel32`，不增加依赖。不是 Windows 时，辅助函数不做分组，关闭时仍用现有的 `kill()`。当前验收环境是 Windows。

备选：引入 pywin32。打包和测试都会多一个没有必要的包。

## Risks / Trade-offs

- [Job 句柄被提前关掉，暂停中的运行会突然死] → 句柄只在窗口销毁或进程退出时关闭。取消关闭的路径不碰它。
- [把画布进程自己装进 Job] → 上面已排除。测试要看到关闭一扇窗口后，另一个窗口的进程号还在。
- [父进程早已退出的旧 runner 仍然占着 exe] → 规格不要求这次关闭去认领它们。打开新窗口不会顺便清掉上一次崩溃留下的进程。
- [`AssignProcessToJobObject` 失败] → 窗口仍执行原来的 `kill()`，并在状态栏说明这次没能把运行进程收进进程组。不因此阻止运行。

## Migration Plan

没有数据要迁。已经脱离的 runner 不会被自动收走，需要在任务管理器里结束一次。之后新启动的画布会带着自己的 runner 一起退出。若要退回：去掉 Job，只留 `QProcess.kill()`。

## Open Questions

无。只结束本窗口启动的 runner、用 Job 保证进程退出时一起结束，都已经写进上面的决定。
