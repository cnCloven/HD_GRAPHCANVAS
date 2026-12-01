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

### Requirement: Offer a find bar above the source editor
系统 SHALL 在画布右侧、源码编辑器上方提供查找条，其中有一个输入框和「下一个」。打开窗口时查找条 MUST NOT 可见。查找 MUST 只针对这一份图源码，MUST NOT 改动画布、安装条或底部消息栏的内容。

#### Scenario: The bar starts hidden above the editor
- **WHEN** 用户打开窗口
- **THEN** 查找条不可见
- **WHEN** 用户让查找条显示
- **THEN** 查找条位于源码编辑器上方，并且不覆盖画布

#### Scenario: Other panes are not searched
- **WHEN** 一段文字只出现在底部消息栏、不出现在源码编辑器中，用户把这段文字放入查找条并按「下一个」
- **THEN** 源码编辑器的光标和选区不变
- **THEN** 底部消息栏的文字不变

### Requirement: Show and hide the find bar
`Ctrl+F` 或「编辑」菜单中的「查找」SHALL 显示查找条，并把焦点放进输入框。此时若源码编辑器有非空选区，系统 SHALL 把选区文字填入输入框，且 MUST NOT 移动编辑器光标。`Esc` SHALL 只隐藏查找条，MUST NOT 改变编辑器文字、光标或选区。「编辑」菜单 SHALL 还有「查找下一个」，其快捷键为 `F3`。

#### Scenario: Ctrl+F copies the selection and does not jump
- **WHEN** 用户在源码编辑器中选中 `greet` 并按 `Ctrl+F`
- **THEN** 查找条可见，输入框获得焦点，文字为 `greet`
- **THEN** 编辑器中的选区仍是原来的 `greet`

#### Scenario: The edit menu lists both actions
- **WHEN** 用户打开「编辑」菜单
- **THEN** 其中有「查找」，快捷键为 `Ctrl+F`
- **THEN** 其中有「查找下一个」，快捷键为 `F3`

#### Scenario: Escape only hides the bar
- **WHEN** 查找条可见，用户按 `Esc`
- **THEN** 查找条不可见
- **THEN** 编辑器文字、光标和选区与按下之前相同

### Requirement: Take the F3 query from the selection
源码编辑器有非空选区时，`F3` SHALL 以该选区文字为查找串，写入查找条并显示查找条，再跳到下一处匹配。没有选区时，`F3` SHALL 使用查找条里已有的文字。查找条为空且编辑器没有选区时，`F3` MUST NOT 移动光标。

#### Scenario: F3 replaces an old query with the selection
- **WHEN** 查找条里已有 `old`，编辑器文字在选区之后还有一处 `next`，用户选中一处 `next` 并按 `F3`
- **THEN** 查找条可见且文字为 `next`
- **THEN** 编辑器选中的是后面那一处 `next`，而不是 `old`

#### Scenario: F3 without a selection uses the bar
- **WHEN** 查找条文字为 `greet`，编辑器没有选区，光标在第一处 `greet` 之前
- **THEN** 按 `F3` 后编辑器选中第一处 `greet`

#### Scenario: F3 does nothing without a query
- **WHEN** 查找条为空，编辑器没有选区，用户按 `F3`
- **THEN** 光标和选区不变

### Requirement: Jump to the previous literal with Shift+F3
`Shift+F3` 或「编辑」菜单中的「查找上一个」SHALL 使用与 `F3` 相同的查找串，跳到起点位于当前选区起点之前的最后一处匹配；没有选区时，起点 MUST 是光标位置，且 MUST NOT 选中从光标起才开始的匹配。前面没有匹配时，系统 SHALL 从文档末尾继续查找，并在状态栏显示「已从末尾继续查找」。全文没有匹配时，行为与「下一个」未找到时相同。没有绕回的成功查找 SHALL 清掉「已从末尾继续查找」。

#### Scenario: Shift+F3 replaces the query and moves backward
- **WHEN** 查找条里已有 `old`，编辑器文字为 `aa aa aa`，用户选中中间的 `aa` 并按 `Shift+F3`
- **THEN** 查找条可见且文字为 `aa`
- **THEN** 编辑器选中的是第一处 `aa`

#### Scenario: The search continues from the end
- **WHEN** 查找条为 `aa`，编辑器文字为 `aa xx aa`，光标在开头且没有选区
- **THEN** 按 `Shift+F3` 后编辑器选中末尾那处 `aa`
- **THEN** 状态栏显示「已从末尾继续查找」

#### Scenario: The edit menu lists find previous
- **WHEN** 用户打开「编辑」菜单
- **THEN** 其中有「查找上一个」，快捷键为 `Shift+F3`

### Requirement: Jump to the next case-sensitive literal
「下一个」和查找条内的回车 SHALL 使用查找条中的文字作为查找串。查找条为空时，二者 MUST NOT 移动光标，也 MUST NOT 把编辑器选区写进查找条。查找 MUST 区分大小写，并且 MUST 按字面量匹配，不得按正则解释。已有选区时 MUST 从选区结束之后开始；没有选区时 MUST 从光标位置开始，光标正位于一处匹配的开头则选中该处。

#### Scenario: The next button starts after the selection
- **WHEN** 查找条文字为 `aa`，编辑器选中的是第一处 `aa`，其后还有一处 `aa`
- **THEN** 按「下一个」后选中的是后面那一处 `aa`

#### Scenario: An empty bar does not consume the selection
- **WHEN** 查找条为空，编辑器选中了 `greet`，用户按「下一个」
- **THEN** 选区仍是原来的 `greet`
- **THEN** 查找条仍为空

#### Scenario: Enter does the same thing as the button
- **WHEN** 焦点在查找条输入框，文字为 `greet`，光标在编辑器中一处 `greet` 之前且没有选区
- **THEN** 按回车后编辑器选中的范围，与在同样起点按「下一个」相同

#### Scenario: Case and a dot are literal
- **WHEN** 编辑器文字为 `Name nameX`，查找条为 `name.`，光标在开头且没有选区
- **THEN** 按「下一个」后光标和选区不变

#### Scenario: The cursor already at a match selects it
- **WHEN** 查找条为 `greet`，没有选区，光标位于一处 `greet` 的第一个字符
- **THEN** 按 `F3` 选中的就是这一处 `greet`

### Requirement: Wrap to the start and report a miss
从起点向后没有匹配时，系统 SHALL 从文档开头继续查找，并在状态栏显示「已从开头继续查找」。全文没有匹配时，系统 MUST NOT 移动光标或选区，并 SHALL 在状态栏显示「未找到」。没有绕回的成功查找 SHALL 清掉状态栏上的查找消息。

#### Scenario: The search continues from the beginning
- **WHEN** 文档前部有一处 `greet`，用户选中的是文档后部唯一的另一处 `greet` 并按 `F3`
- **THEN** 编辑器改为选中前部那一处 `greet`
- **THEN** 状态栏显示「已从开头继续查找」

#### Scenario: Nothing in the document matches
- **WHEN** 查找条为 `missing`，源码编辑器中没有这串文字，用户按「下一个」
- **THEN** 光标和选区不变
- **THEN** 状态栏显示「未找到」

#### Scenario: A forward hit clears the find status
- **WHEN** 状态栏显示「未找到」，随后一次查找在起点之后找到匹配
- **THEN** 状态栏不再显示「未找到」或「已从开头继续查找」

### Requirement: Finding leaves the source unchanged
查找 MUST NOT 改变源码编辑器的文字，也 MUST NOT 因此把文档标成已修改。成功选中匹配后，节点跳转留下的函数范围标记 MUST NOT 继续显示；之后切换「深色背景」也 MUST NOT 把该标记画回来。未找到时，已有的函数范围标记 MUST 保持。选区跨行时，下一处 MUST 是换行也相同的另一段文本。

#### Scenario: The buffer is not edited
- **WHEN** 用户对已打开的图源码执行一次成功的查找
- **THEN** 编辑器文字与查找前相同
- **THEN** 文档不因此变成未保存

#### Scenario: A hit drops the function mark
- **WHEN** 用户点击节点从而标出函数范围，然后一次查找成功选中该函数体内另一处更短的匹配
- **THEN** 函数范围标记不再显示
- **THEN** 取消再勾选「深色背景」后，该函数范围标记仍不显示

#### Scenario: A miss keeps the function mark
- **WHEN** 函数范围已经标出，用户查找一个文档中不存在的字符串
- **THEN** 函数范围标记仍在
- **THEN** 编辑器光标仍落在原来标出的范围内

#### Scenario: Two lines match only with the same break
- **WHEN** 用户选中连续两行 `alpha` 和 `beta`，文档后部有同样相邻的两行，并按 `F3`
- **THEN** 编辑器选中后部的 `alpha` 与 `beta` 两行

### Requirement: The find bar follows the editor colors
深色时查找条背景 SHALL 为 `#0f172a`，输入框文字 SHALL 为 `#e2e8f0`。取消「深色背景」后，查找条背景 MUST NOT 为 `#0f172a`，也 MUST NOT 为 `#000000`。

#### Scenario: Dark mode matches the editor
- **WHEN** 窗口处于默认深色，用户按 `Ctrl+F`
- **THEN** 查找条背景为 `#0f172a`
- **THEN** 输入框文字颜色为 `#e2e8f0`

#### Scenario: Light mode does not keep a dark bar
- **WHEN** 用户取消勾选「深色背景」后按 `Ctrl+F`
- **THEN** 查找条背景不是 `#0f172a`
- **THEN** 查找条背景不是 `#000000`
