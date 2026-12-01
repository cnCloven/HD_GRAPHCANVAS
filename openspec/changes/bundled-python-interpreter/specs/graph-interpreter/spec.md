# Spec Delta

## Purpose

让用户选择用来运行图和安装包的 Python。打包后默认使用工具自带的解释器，不要求机器上另外安装 Python。

## ADDED Requirements

### Requirement: Use the matching default interpreter
没有已保存的选择时，打包后的程序 SHALL 用工具目录里的自带解释器运行图，源码方式 SHALL 用启动窗口的那个 Python。系统 MUST NOT 为此搜索系统中的其他 Python。

#### Scenario: Packaged program with no saved choice
- **WHEN** 打包后的程序没有已保存的解释器选择，用户运行图
- **THEN** 执行图的是工具目录里的自带解释器，而不是画布程序自身

#### Scenario: Source launch with no saved choice
- **WHEN** 用源码方式启动，且没有已保存的解释器选择，用户运行图
- **THEN** 执行图的是启动窗口的那个 Python

#### Scenario: No interpreter is searched on PATH
- **WHEN** 没有已保存的选择，且系统 PATH 上存在另一个 Python
- **THEN** 运行图的不是那个 Python

### Requirement: The bundled interpreter is ready without a network
工具目录里的自带解释器 SHALL 为 Python 3.11，并且在不访问网络时就能导入 langgraph、使用 pip。它的包 MUST NOT 安装进窗口程序自己的依赖目录。

#### Scenario: First launch needs no download
- **WHEN** 用户第一次打开打包后的程序，且没有网络，然后运行只依赖 langgraph 的示例图
- **THEN** 示例图能跑完
- **THEN** 窗口没有因为缺少解释器而去下载

#### Scenario: Packages stay out of the window bundle
- **WHEN** 发布包已经备好
- **THEN** 自带解释器能导入 langgraph
- **THEN** 这些包不在窗口程序自己的依赖目录里

### Requirement: Remember a usable interpreter
用户 SHALL 能选择另一个 Python 可执行文件，作为之后运行图和安装包所用的解释器。该文件能导入 langgraph 时，系统 SHALL 记住这一选择。打包后的选择 MUST 记在工具目录。源码方式的选择 MUST 记在用户目录，且 MUST NOT 写进仓库。

#### Scenario: Select a usable interpreter
- **WHEN** 用户选中一个能导入 langgraph 的 Python 可执行文件
- **THEN** 下一次运行图使用这个文件
- **THEN** 重新打开窗口后，这一选择仍然有效

#### Scenario: Source choice stays out of the repository
- **WHEN** 用户在源码方式启动的窗口里选中一个解释器
- **THEN** 仓库里不出现新的配置文件

### Requirement: Refuse an unusable interpreter when it is selected
用户选中的文件无法作为 Python 启动，或不能导入 langgraph 时，系统 SHALL 说明原因。系统 MUST NOT 把它记为当前选择，也 MUST NOT 为此启动一次图运行。

#### Scenario: Selected interpreter has no langgraph
- **WHEN** 用户选中一个不能导入 langgraph 的 Python
- **THEN** 系统说明不能导入 langgraph
- **THEN** 当前选择保持不变
- **THEN** 没有运行进程被启动

#### Scenario: Selected file cannot start
- **WHEN** 用户选中的文件无法作为 Python 启动
- **THEN** 系统说明原因
- **THEN** 当前选择保持不变

### Requirement: Switching interpreters does not move packages
切换解释器时，系统 MUST NOT 把原来解释器里已安装的包复制或迁移到新解释器。

#### Scenario: A package stays on the previous interpreter
- **WHEN** 解释器 A 能导入某个第三方模块而解释器 B 不能，用户从 A 改选到 B，然后运行导入该模块的图
- **THEN** 运行失败，并说明该模块名
- **THEN** 解释器 A 仍能导入该模块

### Requirement: A live run keeps its interpreter
已有运行进程时，用户改选解释器 MUST NOT 结束该进程，也 MUST NOT 让这一次运行改用新解释器。下一次运行 SHALL 使用新选择。

#### Scenario: Switch while paused
- **WHEN** 运行停在某个节点前，用户改选另一个能导入 langgraph 的解释器
- **THEN** 该运行进程仍然存在，且仍是改选前的解释器
- **THEN** 下一次运行使用新解释器

### Requirement: Scrub the runner environment
启动运行器时，系统 SHALL 用绝对路径启动当前解释器。交给该进程的环境 MUST NOT 含有窗口进程带来的 `PYTHONHOME`、`PYTHONEXECUTABLE`、`_MEIPASS2`，也 MUST NOT 含有以 `_PYI_` 开头的变量。`PYTHONPATH` MUST 只包含随工具提供的 runner 源码所在目录。

#### Scenario: Frozen parent environment does not leak
- **WHEN** 窗口进程的环境里 `PYTHONHOME` 指向窗口自己的目录，用户运行图
- **THEN** 运行进程没有 `PYTHONHOME`
- **THEN** 运行进程的可执行文件是当前解释器的绝对路径
- **THEN** 运行进程的 `PYTHONPATH` 只有 runner 源码目录

### Requirement: Install a named package into the selected interpreter
用户 SHALL 能指定一个包，由系统安装进当前选中的解释器。安装过程的输出 SHALL 追加到画布下方的消息框，且 MUST NOT 写进源码。系统 MUST NOT 把包装进窗口程序自己的依赖目录，也 MUST NOT 在缺少模块时自动安装。用户取消且没有给出包名时，系统 MUST NOT 安装任何包。

#### Scenario: Install into the selected interpreter
- **WHEN** 用户指定安装一个包
- **THEN** 该包安装进当前解释器
- **THEN** 消息框出现这次安装的输出
- **THEN** 窗口程序自己的依赖目录里没有这次安装的包

#### Scenario: A missing import does not install
- **WHEN** 图文件导入一个当前解释器没有的模块，用户只是运行它
- **THEN** 系统不安装该模块

#### Scenario: Cancel without a package name
- **WHEN** 用户打开安装但没有给出包名就取消
- **THEN** 当前解释器里的包保持不变

### Requirement: Refuse install while that interpreter is running
当前解释器的运行进程仍在时，系统 MUST NOT 对它安装包，并 SHALL 说明原因。该运行进程 MUST 继续存在。

#### Scenario: Install while paused
- **WHEN** 运行停在某个节点前，用户要求对当前解释器安装包
- **THEN** 安装没有执行
- **THEN** 该运行进程仍然存在

### Requirement: A failed install keeps the window and the choice
安装失败时，系统 SHALL 在消息框显示失败原因。窗口 MUST 保持打开，当前解释器选择 MUST 不变。

#### Scenario: The package cannot be installed
- **WHEN** 用户指定安装一个无法安装的包
- **THEN** 窗口保持打开，消息框含有失败原因
- **THEN** 当前解释器选择不变
