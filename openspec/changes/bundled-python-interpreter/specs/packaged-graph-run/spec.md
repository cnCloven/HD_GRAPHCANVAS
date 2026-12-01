# Spec Delta

## MODIFIED Requirements

### Requirement: A packaged program runs a loaded graph
打包后的程序 SHALL 运行已经识别的图。系统 MUST NOT 因打包而拒绝运行。用户没有另选解释器时，系统 MUST 使用工具自带的解释器，且 MUST NOT 去搜索系统中的 Python。

#### Scenario: Sample graph finishes
- **WHEN** 用户用打包后的程序打开含有 `greet` 与 `process` 的示例图，初始 state 为 `{"message": "世界", "processed": false}`，且没有断点，然后运行
- **THEN** 显示的最终 state 含有问候后的消息，且处理标记为已处理
- **THEN** 窗口保持打开

#### Scenario: Default launch is the bundled interpreter
- **WHEN** 用户没有另选解释器，用打包后的程序运行一张图
- **THEN** 执行图的进程是工具目录里的自带解释器
- **THEN** 画布程序自身没有作为运行器再启动一次

### Requirement: The runner does not open another window
打包后的程序运行图时，系统 SHALL 启动当前解释器来执行图。没有另选时，这个解释器是工具自带的。这次启动 MUST NOT 再打开一个画布窗口。

#### Scenario: Only one window
- **WHEN** 打包后的程序正在运行一张图
- **THEN** 仍然只有原来那一个画布窗口

### Requirement: A missing bundled import is reported
图文件导入了当前解释器里没有的模块时，系统 SHALL 结束这一次运行，说明缺少的模块名，并且 MUST NOT 关闭画布窗口，也 MUST NOT 打开第二个窗口。

#### Scenario: Third-party import is absent
- **WHEN** 图文件导入一个当前解释器里没有的第三方模块，用户运行它
- **THEN** 窗口保持打开，运行输出含有该模块名
- **THEN** 这次运行不再处于停下等待继续的状态
