import tempfile
import unittest
from pathlib import Path

from graphcanvas.parse import ParseSuccess, parse_graph, select_graph_variable


def _names(result: ParseSuccess) -> list[str]:
    return [node.name for node in result.nodes]


class GraphVariableTests(unittest.TestCase):
    def test_graph_is_chosen_when_another_compile_result_exists(self):
        source = "\n".join(
            [
                "def greet_node(state):",
                "    return state",
                "builder = StateGraph(SimpleState)",
                'builder.add_node("greet", greet_node)',
                "builder.add_edge(START, 'greet')",
                "other = StateGraph(SimpleState)",
                'other.add_node("nope", greet_node)',
                "graph = builder.compile()",
                "extra = other.compile()",
            ]
        )
        variable = select_graph_variable(source)
        self.assertEqual(variable, "graph")
        parsed = parse_graph(source, variable)
        self.assertIsInstance(parsed, ParseSuccess)
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("greet", _names(parsed))
        self.assertNotIn("nope", _names(parsed))
        self.assertNotIn("greet_node", _names(parsed))

    def test_unique_compile_result_can_be_named_diagram(self):
        source = "\n".join(
            [
                "def greet_node(state):",
                "    return state",
                "builder = StateGraph(SimpleState)",
                'builder.add_node("greet", greet_node)',
                "builder.add_edge(START, 'greet')",
                "diagram = builder.compile()",
            ]
        )
        variable = select_graph_variable(source)
        self.assertEqual(variable, "diagram")
        parsed = parse_graph(source, variable)
        self.assertIsInstance(parsed, ParseSuccess)
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("greet", _names(parsed))
        self.assertNotIn("greet_node", _names(parsed))

    def test_two_compile_results_without_graph_are_not_guessed(self):
        source = "\n".join(
            [
                "def greet_node(state):",
                "    return state",
                "builder = StateGraph(SimpleState)",
                'builder.add_node("greet", greet_node)',
                "other = StateGraph(SimpleState)",
                'other.add_node("nope", greet_node)',
                "left = builder.compile()",
                "right = other.compile()",
            ]
        )
        self.assertIsNone(select_graph_variable(source))

    def test_module_level_side_effect_is_not_executed(self):
        with tempfile.TemporaryDirectory() as raw:
            marker = Path(raw) / "executed.txt"
            source = "\n".join(
                [
                    "from pathlib import Path",
                    f"Path(r'{marker}').write_text('ran')",
                    "def greet_node(state):",
                    "    return state",
                    "builder = StateGraph(SimpleState)",
                    'builder.add_node("greet", greet_node)',
                    "graph = builder.compile()",
                ]
            )
            variable = select_graph_variable(source)
            self.assertEqual(variable, "graph")
            parsed = parse_graph(source, variable)
            self.assertIsInstance(parsed, ParseSuccess)
            self.assertFalse(marker.exists())

    def test_factory_function_without_module_assignment(self):
        source = "\n".join(
            [
                "def greeting(state):",
                '    return {"message": "hi"}',
                "def build():",
                "    graph = StateGraph(State)",
                '    graph.add_node("greeting", greeting)',
                '    graph.add_edge(START, "greeting")',
                '    graph.add_edge("greeting", END)',
                "    return graph.compile()",
                "if __name__ == '__main__':",
                '    result = build().invoke({"message": ""})',
            ]
        )
        variable = select_graph_variable(source)
        self.assertEqual(variable, "build")
        parsed = parse_graph(source, variable)
        self.assertIsInstance(parsed, ParseSuccess)
        assert isinstance(parsed, ParseSuccess)
        self.assertEqual(_names(parsed), ["greeting", "START", "END"])
        self.assertEqual(
            [(edge.source, edge.target) for edge in parsed.edges],
            [("START", "greeting"), ("greeting", "END")],
        )
        self.assertEqual(parsed.jumps["greeting"].kind, "function")

    def test_factory_may_return_a_compiled_local(self):
        source = "\n".join(
            [
                "def greeting(state):",
                "    return state",
                "def build():",
                "    graph = StateGraph(State)",
                '    graph.add_node("greeting", greeting)',
                "    compiled = graph.compile()",
                "    return compiled",
            ]
        )
        self.assertEqual(select_graph_variable(source), "build")
        parsed = parse_graph(source, "build")
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("greeting", _names(parsed))

    def test_calls_inside_factory_branch_are_not_drawn(self):
        source = "\n".join(
            [
                "def greeting(state):",
                "    return state",
                "def build():",
                "    graph = StateGraph(State)",
                '    graph.add_node("greeting", greeting)',
                "    if True:",
                '        graph.add_node("hidden", greeting)',
                "    return graph.compile()",
            ]
        )
        parsed = parse_graph(source, "build")
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("greeting", _names(parsed))
        self.assertNotIn("hidden", _names(parsed))

    def test_two_factories_without_graph_are_not_guessed(self):
        source = "\n".join(
            [
                "def greeting(state):",
                "    return state",
                "def build_left():",
                "    graph = StateGraph(State)",
                '    graph.add_node("left", greeting)',
                "    return graph.compile()",
                "def build_right():",
                "    graph = StateGraph(State)",
                '    graph.add_node("right", greeting)',
                "    return graph.compile()",
            ]
        )
        self.assertIsNone(select_graph_variable(source))

    def test_graph_binding_picks_one_factory(self):
        source = "\n".join(
            [
                "def greeting(state):",
                "    return state",
                "def build_left():",
                "    graph = StateGraph(State)",
                '    graph.add_node("left", greeting)',
                "    return graph.compile()",
                "def build_right():",
                "    graph = StateGraph(State)",
                '    graph.add_node("right", greeting)',
                "    return graph.compile()",
                "graph = build_left()",
                "extra = build_right()",
            ]
        )
        variable = select_graph_variable(source)
        self.assertEqual(variable, "graph")
        parsed = parse_graph(source, variable)
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("left", _names(parsed))
        self.assertNotIn("right", _names(parsed))

    def test_module_level_graph_wins_over_a_factory(self):
        source = "\n".join(
            [
                "def greeting(state):",
                "    return state",
                "def build():",
                "    graph = StateGraph(State)",
                '    graph.add_node("hidden", greeting)',
                "    return graph.compile()",
                "builder = StateGraph(State)",
                'builder.add_node("greet", greeting)',
                "graph = builder.compile()",
            ]
        )
        variable = select_graph_variable(source)
        self.assertEqual(variable, "graph")
        parsed = parse_graph(source, variable)
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("greet", _names(parsed))
        self.assertNotIn("hidden", _names(parsed))

    def test_ambiguous_module_compiles_do_not_fall_through_to_a_factory(self):
        source = "\n".join(
            [
                "def greeting(state):",
                "    return state",
                "def build():",
                "    graph = StateGraph(State)",
                '    graph.add_node("hidden", greeting)',
                "    return graph.compile()",
                "builder = StateGraph(State)",
                'builder.add_node("greet", greeting)',
                "other = StateGraph(State)",
                'other.add_node("nope", greeting)',
                "left = builder.compile()",
                "right = other.compile()",
            ]
        )
        self.assertIsNone(select_graph_variable(source))

    def test_outer_factory_is_chosen_when_it_calls_the_inner_one(self):
        with tempfile.TemporaryDirectory() as raw:
            marker = Path(raw) / "ran.txt"
            source = "\n".join(
                [
                    "from pathlib import Path",
                    "def step(state):",
                    "    return state",
                    "def inner(agent):",
                    f"    Path(r'{marker}').write_text('inner')",
                    "    graph = StateGraph(State)",
                    '    graph.add_node("inner_step", step)',
                    "    return graph.compile()",
                    "def build(agent=None):",
                    f"    Path(r'{marker}').write_text('build')",
                    "    inner(agent)",
                    "    graph = StateGraph(State)",
                    '    graph.add_node("outer_step", step)',
                    "    return graph.compile()",
                ]
            )
            variable = select_graph_variable(source)
            self.assertEqual(variable, "build")
            parsed = parse_graph(source, variable)
            assert isinstance(parsed, ParseSuccess)
            self.assertIn("outer_step", _names(parsed))
            self.assertNotIn("inner_step", _names(parsed))
            self.assertFalse(marker.exists())

    def test_call_inside_nested_function_still_drops_the_inner_factory(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def inner(agent):",
                "    graph = StateGraph(State)",
                '    graph.add_node("inner_step", step)',
                "    return graph.compile()",
                "def build(agent=None):",
                "    def run():",
                "        inner(agent)",
                "    graph = StateGraph(State)",
                '    graph.add_node("outer_step", step)',
                "    return graph.compile()",
            ]
        )
        self.assertEqual(select_graph_variable(source), "build")
        parsed = parse_graph(source, "build")
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("outer_step", _names(parsed))
        self.assertNotIn("inner_step", _names(parsed))

    def test_single_binding_of_inner_factory_wins_over_unbound_outer(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def inner():",
                "    graph = StateGraph(State)",
                '    graph.add_node("inner_step", step)',
                "    return graph.compile()",
                "def build():",
                "    inner()",
                "    graph = StateGraph(State)",
                '    graph.add_node("outer_step", step)',
                "    return graph.compile()",
                "chain = inner()",
            ]
        )
        self.assertEqual(select_graph_variable(source), "chain")
        parsed = parse_graph(source, "chain")
        assert isinstance(parsed, ParseSuccess)
        self.assertIn("inner_step", _names(parsed))
        self.assertNotIn("outer_step", _names(parsed))

    def test_two_factory_bindings_do_not_fall_through_to_the_outer_rule(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def inner():",
                "    graph = StateGraph(State)",
                '    graph.add_node("inner_step", step)',
                "    return graph.compile()",
                "def build():",
                "    inner()",
                "    graph = StateGraph(State)",
                '    graph.add_node("outer_step", step)',
                "    return graph.compile()",
                "chain = inner()",
                "extra = build()",
            ]
        )
        self.assertIsNone(select_graph_variable(source))

    def test_unrelated_factory_keeps_the_file_ambiguous(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def inner():",
                "    graph = StateGraph(State)",
                '    graph.add_node("inner_step", step)',
                "    return graph.compile()",
                "def build():",
                "    inner()",
                "    graph = StateGraph(State)",
                '    graph.add_node("outer_step", step)',
                "    return graph.compile()",
                "def other():",
                "    graph = StateGraph(State)",
                '    graph.add_node("other_step", step)',
                "    return graph.compile()",
            ]
        )
        self.assertIsNone(select_graph_variable(source))

    def test_factory_that_only_calls_itself_stays_selected(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def inner():",
                "    graph = StateGraph(State)",
                '    graph.add_node("inner_step", step)',
                "    return graph.compile()",
                "def build():",
                "    build()",
                "    inner()",
                "    graph = StateGraph(State)",
                '    graph.add_node("outer_step", step)',
                "    return graph.compile()",
            ]
        )
        self.assertEqual(select_graph_variable(source), "build")

    def test_alias_call_does_not_drop_the_inner_factory(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def inner():",
                "    graph = StateGraph(State)",
                '    graph.add_node("inner_step", step)',
                "    return graph.compile()",
                "def build():",
                "    helper = inner",
                "    helper()",
                "    graph = StateGraph(State)",
                '    graph.add_node("outer_step", step)',
                "    return graph.compile()",
            ]
        )
        self.assertIsNone(select_graph_variable(source))

    def test_attribute_call_does_not_drop_the_inner_factory(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def inner():",
                "    graph = StateGraph(State)",
                '    graph.add_node("inner_step", step)',
                "    return graph.compile()",
                "def build():",
                "    pkg.inner()",
                "    graph = StateGraph(State)",
                '    graph.add_node("outer_step", step)',
                "    return graph.compile()",
            ]
        )
        self.assertIsNone(select_graph_variable(source))
