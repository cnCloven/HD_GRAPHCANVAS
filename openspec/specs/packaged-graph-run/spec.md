# packaged-graph-run Specification

## Purpose

让打包后的程序用当前解释器运行已经载入的单个 Python 图文件。没有另选时使用工具自带的解释器，并且只导入用户打开的那一个文件。

## Requirements

### Requirement: A packaged program runs a loaded graph
打包后的程序 SHALL 运行已经识别的图。系统 MUST NOT 因打包而拒绝运行，也 MUST NOT 去寻找另一个 Python 解释器。

#### Scenario: Sample graph finishes
- **WHEN** 用户用打包后的程序打开含有 `greet` 与 `process` 的示例图，初始 state 为 `{"message": "世界", "processed": false}`，且没有断点，然后运行
- **THEN** 显示的最终 state 含有问候后的消息，且处理标记为已处理
- **THEN** 窗口保持打开

### Requirement: The runner does not open another window
打包后的程序运行图时，系统 SHALL 再次启动自身来执行图。这次启动 MUST NOT 再打开一个画布窗口。

#### Scenario: Only one window
- **WHEN** 打包后的程序正在运行一张图
- **THEN** 仍然只有原来那一个画布窗口

### Requirement: Load only the selected file
运行时，系统 SHALL 只导入用户载入的那一个 `.py`。系统 MUST NOT 因该文件所在目录里还有其他模块而去导入它们。打开或拖入文件时，系统 MUST NOT 执行该文件。

#### Scenario: Opening still does not run
- **WHEN** 用户用打包后的程序打开一份在模块级会创建标记文件的 `.py`，但没有运行
- **THEN** 该标记文件不出现

#### Scenario: A neighbor module is not imported
- **WHEN** 图文件导入同一目录中的另一个模块，用户运行它
- **THEN** 运行失败，并说明缺少的模块名
- **THEN** 那个模块没有被执行

### Requirement: A missing bundled import is reported
图文件导入了程序没有带上的模块时，系统 SHALL 结束这一次运行，说明缺少的模块名，并且 MUST NOT 关闭画布窗口，也 MUST NOT 打开第二个窗口。

#### Scenario: Third-party import is absent
- **WHEN** 图文件导入一个程序没有带上的第三方模块，用户运行它
- **THEN** 窗口保持打开，运行输出含有该模块名
- **THEN** 这次运行不再处于停下等待继续的状态
