# run-arguments Specification

## Purpose

让一次运行把顶部栏里的命令行参数交给已打开文件的 `__main__`。输入框空着时，运行与现在相同。

## Requirements

### Requirement: Argument field stays left of run
参数输入框 SHALL 位于顶部栏、运行按钮的左侧。没有运行进程时和运行进程存活时，它都 MUST 可见。运行进程存活时，调试按钮仍 SHALL 只显示单步、继续、停止。

#### Scenario: Idle layout
- **WHEN** 用户打开画布，尚未运行
- **THEN** 参数输入框在运行按钮左侧可见

#### Scenario: Field stays while a process is live
- **WHEN** 运行进程已经启动
- **THEN** 参数输入框仍可见
- **THEN** 运行按钮不可见，单步、继续、停止可见

### Requirement: An empty field leaves argv unchanged
输入框空着或只有空白时，系统 SHALL 只执行该文件的 `__main__`。系统 MUST NOT 改写用户文件看到的 `sys.argv`，也 MUST NOT 向图提供输入或代为调用图。

#### Scenario: Blank field
- **WHEN** 已识别的图已载入，参数输入框为空，用户运行
- **THEN** 用户文件看到的 `sys.argv` 与不提供参数时相同
- **THEN** 系统不代为调用图

#### Scenario: Whitespace only
- **WHEN** 参数输入框里只有空白，用户运行
- **THEN** 用户文件看到的 `sys.argv` 与输入框为空时相同

### Requirement: Text in the field becomes argv
输入框含有非空白文字时，系统 SHALL 在执行该文件的 `__main__` 之前，使用户文件看到的 `sys.argv` 以该文件路径开头，后面依次是拆开的参数。引号外的空白是分隔。成对的双引号或单引号 SHALL 把其中的文字收进当前参数，引号字符本身 MUST NOT 留下；引号内的空白、反斜杠、井号和另一种引号都是普通字符。引号外的反斜杠和井号也是普通字符。系统 MUST NOT 经过 shell，也 MUST NOT 向图提供输入或代为调用图。

#### Scenario: Two words
- **WHEN** 用户在参数框输入 `alpha beta` 后运行
- **THEN** `sys.argv` 依次为该文件路径、`alpha`、`beta`

#### Scenario: Quoted space
- **WHEN** 用户在参数框输入 `alpha "beta gamma"` 后运行
- **THEN** 第二个参数是 `beta gamma`，不含引号字符

#### Scenario: Single quotes
- **WHEN** 用户在参数框输入 `alpha 'beta gamma'` 后运行
- **THEN** 第二个参数是 `beta gamma`，不含引号字符

#### Scenario: Backslash and hash stay
- **WHEN** 用户在参数框输入 `C:\temp\a #keep` 后运行
- **THEN** 参数依次为 `C:\temp\a` 和 `#keep`

#### Scenario: Empty quoted parameter
- **WHEN** 用户在参数框输入 `alpha "" beta` 后运行
- **THEN** 三个参数依次为 `alpha`、空字符串、`beta`

#### Scenario: Quote glues to the adjacent word
- **WHEN** 用户在参数框输入 `foo"bar baz"` 后运行
- **THEN** 只有一个参数 `foobar baz`

### Requirement: Unbalanced quotes refuse the start
引号没有成对时，系统 MUST NOT 启动运行进程，并 SHALL 在状态栏说明引号没有成对。调试按钮 MUST 保持只显示运行。

#### Scenario: Missing closing quote
- **WHEN** 已识别的图已载入，用户在参数框输入 `"alpha` 后点击运行
- **THEN** 不启动运行进程
- **THEN** 仍然只显示运行
- **THEN** 状态栏说明引号没有成对

### Requirement: A live run does not reread the field
单步、继续和停止 MUST NOT 读取参数输入框。运行进程存活期间对输入框的修改 MUST NOT 改变这次进程里用户文件的 `sys.argv`。

#### Scenario: Edit then step
- **WHEN** 运行停在某个节点前，用户改掉参数框里的字再单步
- **THEN** 沿当前这次运行向前，不另起运行进程
- **THEN** 用户文件的 `sys.argv` 仍是这次启动时的那一份

### Requirement: Switching files clears the field
成功载入另一份路径后，系统 SHALL 清空参数输入框。再次载入同一路径、取消载入或读取失败时，已有文字 MUST 保留。参数 MUST NOT 写入文件。新打开的窗口里，参数输入框 MUST 为空。

#### Scenario: Different file
- **WHEN** 参数框里有字，用户成功打开另一份文件
- **THEN** 参数框为空

#### Scenario: Same path
- **WHEN** 参数框里有字，用户再次载入同一路径且读取成功
- **THEN** 参数框里的字还在

#### Scenario: Cancelled load
- **WHEN** 文本框有未保存修改，参数框里有字，用户打开另一份文件并选择取消
- **THEN** 参数框里的字还在
- **THEN** 当前文件不变

#### Scenario: Read failure
- **WHEN** 参数框里有字，用户打开另一份路径但读取失败
- **THEN** 参数框里的字还在
- **THEN** 当前文件不变

#### Scenario: New window
- **WHEN** 用户新开一个画布窗口
- **THEN** 参数输入框为空
- **THEN** 磁盘上没有为参数新建或改写的文件
