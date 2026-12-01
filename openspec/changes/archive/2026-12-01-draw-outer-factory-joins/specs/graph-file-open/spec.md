# Spec Delta

## MODIFIED Requirements

### Requirement: Choose which compiled graph a file defines
载入的文件里，系统 SHALL 使用名为 `graph` 的编译结果。没有 `graph` 时，若只有一处 `compile()` 赋值，系统 SHALL 使用那一处。这些赋值都指模块级的 `名字 = 构建器.compile()`，且构建器在同模块被赋过 `StateGraph`。

若模块级没有这种赋值，系统 SHALL 改认工厂函数：模块级函数在自身的直接语句里把 `StateGraph(...)` 赋给一个名字，并 `return` 该名字的 `.compile()`，或 `return` 事先赋好的那份编译结果。这样的函数恰好一个、且返回值没有赋给模块级名字时，使用函数名。返回值赋给名为 `graph` 的模块级名字时使用 `graph`；没有 `graph` 但只有一处这种赋值时使用那一处。只统计该函数直接语句里的 `add_node`、`add_edge` 与 `add_conditional_edges`；写在 `if` 或循环里的调用不计入。系统 MUST NOT 执行该函数。

这些工厂函数多于一个、并且没有可以唯一确定的模块级赋值时，系统 SHALL 排除被另一个工厂以该函数自己的名字调用的工厂。调用写在该工厂函数体内即可，不必是直接语句；带不带参数都算；自己调用自己不算。通过属性、赋值后的别名或其他表达式发生的调用 MUST NOT 算作这种排除。恰好剩下一个、且它的返回值没有赋给模块级名字时，使用剩下的函数名。剩下的不是恰好一个时，按无法唯一确定处理。

无法唯一确定时，系统 SHALL 仍显示文件全文，并在画布上说明无法识别构建器，且不画出猜测的节点。模块级已经有多个编译结果、且其中没有名为 `graph` 的结果时，系统 MUST NOT 改去猜工厂函数。有多处模块级工厂赋值、且其中没有名为 `graph` 的赋值时，系统 MUST NOT 改用外层工厂这条规则。

#### Scenario: The only compile result has another name
- **WHEN** 文件没有名为 `graph` 的赋值，只有 `diagram = builder.compile()`，且 `builder` 来自 `StateGraph`
- **THEN** 画布画出 `builder` 上声明的节点和普通边

#### Scenario: Two compile results and neither is named graph
- **WHEN** 文件同时有 `left = builder.compile()` 和 `right = other.compile()`，且没有名为 `graph` 的赋值
- **THEN** 编辑器显示该文件全文
- **THEN** 画布说明无法识别构建器，并且没有节点

#### Scenario: graph wins when another compile result exists
- **WHEN** 文件同时有 `graph = builder.compile()` 和 `extra = other.compile()`
- **THEN** 画布只画出 `builder` 上的节点，不画出 `other` 上的节点

#### Scenario: One function builds and returns the graph
- **WHEN** 文件没有模块级 `compile()` 赋值，只有 `def build()`：函数内 `graph = StateGraph(...)`，直接语句里有 `add_node("greeting", greeting)` 和相应 `add_edge`，并 `return graph.compile()`
- **THEN** 画布画出节点 `greeting`，以及 `START` 和 `END`
- **THEN** 该函数没有被执行

#### Scenario: Factory result is assigned to graph
- **WHEN** `def make()` 在函数内创建 `StateGraph` 并 `return builder.compile()`，模块级只有 `graph = make()`
- **THEN** 画布画出 `make` 里声明的节点

#### Scenario: Two factories and neither result is named graph
- **WHEN** 两个函数各自 `return` 自己的 `compile()`，且没有名为 `graph` 的赋值，也没有一个函数以另一个函数的名字调用它
- **THEN** 画布说明无法识别构建器，并且没有节点

#### Scenario: Outer factory calls the inner factory
- **WHEN** 文件没有模块级 `compile()` 赋值，`def inner(agent)` 在直接语句里创建 `StateGraph`、`add_node("inner_step", step)` 并 `return` 它的 `compile()`，`def build(agent=None)` 以 `inner(agent)` 调用它，再在直接语句里创建另一个 `StateGraph`、`add_node("outer_step", step)` 并 `return` 它的 `compile()`
- **THEN** 画布画出节点 `outer_step`，不画出 `inner_step`
- **THEN** 这两个函数都没有被执行

#### Scenario: A bound inner factory wins over an unbound outer factory
- **WHEN** `def inner()` 与 `def build()` 都是工厂函数，`build` 调用 `inner()`，模块级只有 `chain = inner()`，没有名为 `graph` 的赋值
- **THEN** 画布画出 `inner` 里声明的节点，不画出 `build` 里声明的节点

#### Scenario: An unrelated factory stays ambiguous
- **WHEN** 三个工厂函数里，`build` 调用 `inner`，`other` 既不调用它们、也不被它们调用，且没有模块级赋值
- **THEN** 画布说明无法识别构建器，并且没有节点
