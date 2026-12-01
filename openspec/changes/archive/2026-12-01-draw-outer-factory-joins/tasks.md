# Tasks

## 1. 选出外层工厂

- [x] 1.1 在 `select_graph_variable` 里，仅当模块级 `compile()` 赋值和工厂赋值都无法唯一确定、且工厂赋值不多于一处时，排除被另一个工厂以函数名调用的工厂。遍历该工厂的整个函数体，含嵌套函数和分支；带参数也算；自己调用自己、属性调用、先赋别名再调用都不算。剩下恰好一个则返回它的函数名，否则仍返回 `None`。验收：`python -m unittest tests.test_graph_variable` 通过，并覆盖这些情况：`build` 以 `inner(agent)` 调用内层工厂且没有模块级赋值时选中 `build`，画出 `outer_step`、不画出 `inner_step`，两个函数都没有被执行；调用写在外层工厂的嵌套函数里同样排除内层；`chain = inner()` 这唯一一处无参赋值仍选中 `chain` 而不是未绑定的 `build`；`chain = inner()` 与 `extra = build()` 两处赋值且没有名为 `graph` 的赋值时返回 `None`；三个工厂里有一个既不调用别人也不被调用时返回 `None`；工厂只调用自己时仍选中它；`helper = inner` 再 `helper()` 时不排除，两个互不调用的工厂仍返回 `None`。原有 `test_two_factories_without_graph_are_not_guessed` 保持通过。

## 2. 画出列表起点

- [x] 2.1 `add_edge` 的第一个参数是列表字面量时，为每个字符串字面量或名字各画一条到终点的普通边，并沿用现有的同对节点合并。终点不是一个字符串字面量或名字时这次调用不产生边；列表里无法识别的元素跳过，其余保留。不新增边的种类。验收：`python -m unittest tests.test_parse` 通过。用例含 `add_edge(["code_chain", "step6"], "step5")` 得到两条普通边且 `conditional` 为假；`add_edge(["kept", make_name()], "sink")` 只得到 `kept → sink`；`add_edge(["left", "right"], make_name())` 不产生边；同一对节点上已有普通边时列表再写一次仍然只有一条。

## 3. 串起来核对

- [x] 3.1 用一份与 `orchestrate.py` 相同形状的源码核对两处规则一起生效：外层工厂调用内层工厂，内层声明 `step3`，外层声明 `code_chain` 并用 `add_edge(["code_chain", "step6"], "step5")` 与 `add_edge(["step5", "step7"], "step8")`。验收：`python -m unittest tests.test_parse tests.test_graph_variable` 通过；选中的是外层函数名；节点含 `code_chain`、`step5`、`step6`、`step7`、`step8`，不含 `step3`；上述四条汇合边都在，且都是普通边。不读取仓库外的文件路径。
