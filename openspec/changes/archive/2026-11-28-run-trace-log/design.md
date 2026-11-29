# Design

## Context

见 `proposal.md` 的 Why。行为见 `specs/run-trace/spec.md`。

`MainWindow` 的主工具栏已经放着运行、单步、继续、停止。底部 `_build_run_bar()` 只剩三块文本：初始 state、只读 state、运行输出。`_begin` 把文本解析成 JSON，放进 `start` 命令的 `state`。运行器以模块名 `graphcanvas_user_graph` 导入文件，因此 `__main__` 不执行，再 `invoke(state)`。空输入就是 `{}`。

节点「将要执行」用 `pending` 底色，断点用另一套边框。协议事件在 stderr，用户打印在 stdout。窗口进程不导入用户文件。图所在目录不放进 `sys.path`。

`node-state-run`、`top-debug-buttons`、`dark-canvas-background` 的变更文件本设计不改。

## Goals / Non-Goals

**Goals:**

- 一次 `__main__` 里的多次 `graph.invoke` 都走带会话检查点的副本，断点能在函数执行前拦住，并且不让脚本继续跑下一次调用。
- 消息框里的「进入某节点」和该节点自己的打印在同一条 stdout 上，顺序不靠两条管道碰运气。

**Non-Goals:**

- 不移动调试按钮，不改它们的显隐。
- 不把消息框的文字送回运行。
- 不从源码解析 `samples`，也不代替 `__main__` 调用图。
- 不因为要跑 `__main__` 就去导入图文件旁边的其他模块。

## Decisions

### 1. 底部只留现有的运行输出框

删掉 `initial_state` 和 `state_view`。留下的 `output_view` 仍是只读，占满底部这条。运行、单步、继续、停止留在主工具栏，不挪回底部。

`_begin` 不再解析 JSON，也不再因为输入不合法而拒绝。`start` 命令去掉 `state`。命令里如果还带着 `state`，运行器忽略。

备选：再新做一个消息控件，把运行输出留着。底部就会还有第二块文本，和规格相反。

### 2. 用独立命名空间执行 `__main__`，不替换运行器自己的模块

`start` 之后、执行用户文件之前，先包住 `Pregel.invoke`。再 `compile` 用户文件，在一个新的字典里执行，其中 `__name__` 为 `"__main__"`，`__file__` 为该文件路径。不把 `sys.modules["__main__"]` 换成用户模块，运行器自己的入口还在。

工作目录仍改到文件所在目录，便于相对路径。该目录仍从 `sys.path` 去掉，旁边的模块不会因为执行 `__main__` 就被导入。

执行放在工作线程里。读命令的循环留在主线程，这样停在断点时还能读到 `resume`。`emit` 写 stderr 时加锁。

执行结束时，若一次 `invoke` 都没有发生，往 stdout 写「这次没有调用图」，再发 `done`。不调用 `invoke({})`。节点或 `__main__` 抛出的异常仍发 `error` 并让运行器退出，窗口不关。

备选：`runpy.run_path`。它会动 `__main__` 模块，和运行器入口撞车。备选：继续用 `graphcanvas_user_graph` 导入后再单独 exec 底部片段。`__main__` 里的名字要对得上模块全局，容易和上面的定义错位。

### 3. 钩住的是用户的 `invoke`，真正跑的是带检查点的副本

钩子不替换、不补充 `invoke` 的参数。传入副本的就是 `__main__` 写在 `invoke(...)` 里的那个对象。`branch_demo.py` 的样本列表留在 `__main__` 里，运行器不读这个列表。

钩子遇到本次执行里的 `Pregel.invoke` 时，对那张图做现有的 `copy(update={"checkpointer": MemorySaver()})`，用新的 `thread_id` 跑这一次调用。`__main__` 里下一次 `invoke` 再用新的 `thread_id`，四条样本不会共用同一次检查点。返回值是这次调用结束时的 state，`branch_demo.py` 里接着读 `result["category"]` 的代码还能用。

钩子内部再调用副本时打开绕过标志，避免重入。用户图自己带的检查点不被写入。

停在断点时，工作线程发 `paused` 后阻塞，不从钩子返回。主线程收到 `resume` 后更新 `interrupt_before` 并放开它。因此 `branch_demo.py` 的循环会停在当前这条样本上，而不是先把后面三条跑完。进程被停止或杀掉时，阻塞的线程一起结束。

`interrupt_before` 仍由窗口计算：运行用断点名单，单步用全部普通节点。单步在没有停下的运行时仍不另起进程，这条不改。

备选：让 `__main__` 直接 `invoke` 原图。断点、单步和当前节点都看不到。备选：只在导入后替换变量 `graph`。`__main__` 若在执行过程中才调用，来不及在调用前换对象；钩住方法可以盖住执行期间的每一次调用。

### 4. 节点名写到 stdout，画布标记走 stderr

`stream_mode="tasks"` 时，带 `input` 且还没有 `result` 的那条是节点开始，带 `result` 的那条是节点结束。`START` 和 `END` 不会以任务出现。`interrupt_before` 拦住时没有任务事件，`get_state().next` 里才是被拦住的节点，此时函数还没跑。

每个普通节点的每一次进入，运行器在该函数开始之前往 stdout 写一行 `进入 <名字>` 并 flush。断点拦住时，这一行按 `next` 立刻写，函数仍不执行。同一次进入在恢复后的任务开始事件里不再写第二行。用户节点的 `print` 也在 stdout，所以消息框里打印排在这一行后面。

同时往 stderr 发 `{"event": "node", "name": "<名字>"}`。窗口只拿它更新画布，不往消息框再追加一行。`paused`、`done`、`error` 仍走 stderr。`error` 的 traceback 追加进同一个消息框。

窗口把 `pending` 当作当前节点：收到 `node` 或 `paused` 时设成这些名字，`done`、`error` 或停止时清空。断点仍是边框，和 `pending` 的底色不同，两套标记可以同时在。不新增第三种标记，这样已有的深色主题不用再选一种颜色。

备选：节点名也用 stderr 事件，由窗口追加文字。stdout 和 stderr 是两条管道，打印可能排到节点名前面，规格里的顺序站不住。

## Risks / Trade-offs

- [LangGraph 改变 `tasks` 事件里用 `input` / `result` 区分开始和结束] → 先用示例图的 `greet` / `process` 锁住这条区分，行为变了先改测试。
- [`__main__` 不调用 `invoke`，而调用 `stream` 或其他入口] → 本变更只钩 `invoke`。这样的文件会走到「这次没有调用图」，不会偷偷用 `{}` 再跑。
- [钩子包住进程里所有 `Pregel.invoke`] → 只在执行用户文件期间生效，副本上的调用走绕过标志。
- [四条样本遇断点会各停一次] → 这是同一次运行里的连续调用，继续只放开当前这一次。消息框按顺序追加，不另开。
- [工作线程阻塞时主线程还在读 stdin] → 停止和关闭仍杀掉整个运行进程，不依赖线程自己退出。
- [`top-debug-buttons` 与 `dark-canvas-background` 仍写着底部三块文本] → 不在本变更里改那些文件。实现时底部只有留下的那一个输出框。

## Migration Plan

没有要迁移的数据。`layout.json` 和用户源码没有新字段。若要退回：底部加回初始 state 和 state 快照，`start` 重新带上 `state`，运行器去掉钩子，改回按模块导入后 `invoke`。

## Open Questions

无。底部留哪一个框、`__main__` 如何执行、断点如何拦住脚本里的 `invoke`、节点名写进哪条管道，都已经写进上面的决定。
