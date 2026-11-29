# node-source-editor Specification

## Purpose

在同一个窗口里编辑整份图源码。点击画布上的节点时，编辑器跳到该节点所绑定的函数，而不是另开一份摘出来的函数文本。

## Requirements

### Requirement: Show the whole graph source in one editor
系统 SHALL 在画布旁边的一个文本框中显示图源码文件的全部内容。点击不同节点时 MUST 继续使用这同一份文本，MUST NOT 把单个函数摘出来替换文本框内容。

#### Scenario: Open sample file
- **WHEN** 用户已载入 `main.py`
- **THEN** 文本框显示 `main.py` 的全部内容，包括 import、图构建代码和 `if __name__` 块

#### Scenario: Switch node keeps the buffer
- **WHEN** 用户已在文本框中修改了尚未保存的文字，然后点击另一个节点
- **THEN** 这些修改仍留在同一个文本框中，不被另一段函数文本替换

### Requirement: Jump to the function bound by add_node
用户点击节点时，系统 SHALL 按该节点 `add_node` 的可调用对象绑定定位函数，而不是按节点名查找同名函数。绑定指向当前图源码文件中的函数定义时，系统 SHALL 把光标移到该函数并标出整个函数体。

#### Scenario: Node name differs from function name
- **WHEN** 用户点击节点 `greet`，且该节点由 `add_node("greet", greet_node)` 绑定到当前文件中的 `def greet_node`
- **THEN** 编辑器跳到 `greet_node`，并标出该函数从定义行到函数体结束的范围
- **THEN** 编辑器不跳到名为 `greet` 的定义

#### Scenario: Two nodes share one function
- **WHEN** 两个节点的 `add_node` 绑定到当前文件中的同一个函数
- **THEN** 点击其中任一节点都标出这同一个函数范围

### Requirement: Refuse jumps that are not a function in this file
绑定不是当前图源码文件中的函数定义时，系统 MUST NOT 跳转，MUST NOT 打开其他文件，并 SHALL 说明原因。`START` 与 `END` 没有函数绑定，点击它们 MUST NOT 移动光标。

#### Scenario: Lambda or partial
- **WHEN** 用户点击的节点绑定到 `lambda` 或 `functools.partial`
- **THEN** 编辑器不改变光标位置，并提示该节点没有可跳转的函数体

#### Scenario: Function defined in another file
- **WHEN** 用户点击的节点绑定到其他文件中的函数
- **THEN** 系统提示函数在其他文件，并且不打开那个文件

#### Scenario: Start or end
- **WHEN** 用户点击 `START` 或 `END`
- **THEN** 编辑器中的光标位置保持不变

### Requirement: Save writes the graph source file
系统 SHALL 提供保存操作，把文本框的全部内容写回图源码文件。保存成功后，系统 SHALL 按新的文件内容重新识别节点、边和函数范围。系统 MUST NOT 提供代码补全。

#### Scenario: Save after editing a function
- **WHEN** 用户修改了某个节点函数的正文并保存
- **THEN** 图源码文件的内容与文本框一致
- **THEN** 再次点击该节点时，标出的范围对应该函数保存后的起止行

#### Scenario: No completion
- **WHEN** 用户在文本框中输入
- **THEN** 系统不弹出补全列表，也不查询语言服务

### Requirement: Unsaved edits and syntax errors stay visible
关闭窗口时若文本框与文件不一致，系统 SHALL 先询问是否保存。图源码无法解析时，系统 SHALL 保持文本框可编辑，并在画布上说明当前无法识别图结构；若之前有一次成功的识别结果，画布 SHALL 保留该结果直到解析再次成功。

#### Scenario: Close with unsaved edits
- **WHEN** 用户修改了文本框但未保存，然后关闭窗口
- **THEN** 系统询问保存、丢弃或取消关闭
- **THEN** 用户选择取消时，窗口和未保存文字都还在

#### Scenario: Syntax error keeps the editor
- **WHEN** 保存后的文件存在语法错误
- **THEN** 文本框仍显示该文件内容并可继续编辑
- **THEN** 画布指出无法识别图结构，且不清空上一次成功识别出的节点
