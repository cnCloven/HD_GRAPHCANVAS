import sys
import tempfile
import unittest
from pathlib import Path

from graphcanvas.parse import ParseFailure, ParseSuccess, parse_graph, select_graph_variable
from tests.fixtures import BROKEN, CONDITIONAL, OTHER_BUILDER, SAMPLE


def _names(result: ParseSuccess) -> list[str]:
    return [node.name for node in result.nodes]


class ParseTests(unittest.TestCase):
    def test_sample_nodes_use_node_names_not_function_names(self):
        before = {key for key in sys.modules if key.startswith("langgraph")}
        result = parse_graph(SAMPLE, "graph")
        after = {key for key in sys.modules if key.startswith("langgraph")}
        self.assertEqual(before, after)
        self.assertIsInstance(result, ParseSuccess)
        assert isinstance(result, ParseSuccess)
        self.assertEqual(_names(result), ["greet", "process", "START", "END"])
        self.assertEqual(
            [(edge.source, edge.target) for edge in result.edges],
            [("START", "greet"), ("greet", "process"), ("process", "END")],
        )
        greet = next(node for node in result.nodes if node.name == "greet")
        self.assertNotEqual(greet.name, "greet_node")
        self.assertFalse(greet.conditional)

    def test_other_builder_and_nested_calls_are_ignored(self):
        result = parse_graph(OTHER_BUILDER, "graph")
        self.assertIsInstance(result, ParseSuccess)
        assert isinstance(result, ParseSuccess)
        self.assertEqual(_names(result), ["greet", "START"])
        self.assertNotIn("nope", _names(result))
        self.assertNotIn("hidden", _names(result))

    def test_side_effect_in_source_is_not_executed(self):
        with tempfile.TemporaryDirectory() as raw:
            marker = Path(raw) / "executed.txt"
            source = (
                f"from pathlib import Path\n"
                f"Path(r'{marker}').write_text('ran')\n"
                "def greet_node(state):\n"
                "    return state\n"
                "builder = StateGraph(SimpleState)\n"
                'builder.add_node("greet", greet_node)\n'
                "builder.add_edge(START, 'greet')\n"
                "graph = builder.compile()\n"
            )
            result = parse_graph(source, "graph")
            self.assertIsInstance(result, ParseSuccess)
            self.assertFalse(marker.exists())

    def test_factory_assigned_to_graph_is_a_builder(self):
        source = (
            "def greet_node(state):\n"
            "    return state\n"
            "def make():\n"
            "    builder = StateGraph(SimpleState)\n"
            "    builder.add_node('greet', greet_node)\n"
            "    return builder.compile()\n"
            "graph = make()\n"
        )
        self.assertEqual(select_graph_variable(source), "graph")
        result = parse_graph(source, "graph")
        self.assertIsInstance(result, ParseSuccess)
        assert isinstance(result, ParseSuccess)
        self.assertIn("greet", _names(result))
        self.assertNotIn("greet_node", _names(result))

    def test_compile_of_outer_builder_inside_function_is_not_a_builder(self):
        source = (
            "def greet_node(state):\n"
            "    return state\n"
            "builder = StateGraph(SimpleState)\n"
            "def make():\n"
            "    builder.add_node('greet', greet_node)\n"
            "    return builder.compile()\n"
            "graph = make()\n"
        )
        self.assertIsNone(select_graph_variable(source))
        result = parse_graph(source, "graph")
        self.assertIsInstance(result, ParseFailure)
        assert isinstance(result, ParseFailure)
        self.assertEqual(result.message, "无法识别构建器")

    def test_list_of_starts_draws_one_normal_edge_each(self):
        source = (
            "builder = StateGraph(SimpleState)\n"
            'builder.add_edge(["code_chain", "step6"], "step5")\n'
            "graph = builder.compile()\n"
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        pairs = [(edge.source, edge.target, edge.conditional) for edge in result.edges]
        self.assertEqual(pairs, [("code_chain", "step5", False), ("step6", "step5", False)])

    def test_unrecognized_list_item_is_skipped(self):
        source = (
            "builder = StateGraph(SimpleState)\n"
            'builder.add_edge(["kept", make_name()], "sink")\n'
            "graph = builder.compile()\n"
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        self.assertEqual(
            [(edge.source, edge.target, edge.conditional) for edge in result.edges],
            [("kept", "sink", False)],
        )
        self.assertNotIn("make_name", _names(result))

    def test_unrecognized_end_draws_no_edge(self):
        source = (
            "builder = StateGraph(SimpleState)\n"
            'builder.add_edge(["left", "right"], make_name())\n'
            "graph = builder.compile()\n"
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        self.assertEqual(result.edges, [])

    def test_list_start_does_not_duplicate_an_existing_normal_edge(self):
        source = (
            "builder = StateGraph(SimpleState)\n"
            'builder.add_edge("code_chain", "step5")\n'
            'builder.add_edge(["code_chain", "step6"], "step5")\n'
            "graph = builder.compile()\n"
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        pairs = [(edge.source, edge.target, edge.conditional) for edge in result.edges]
        self.assertEqual(pairs, [("code_chain", "step5", False), ("step6", "step5", False)])

    def test_outer_factory_and_join_edges_together(self):
        source = "\n".join(
            [
                "def step(state):",
                "    return state",
                "def _compile_code_chain(agent):",
                "    chain = StateGraph(State)",
                '    chain.add_node("step3", step)',
                "    return chain.compile()",
                "def build(agent=None):",
                "    _compile_code_chain(agent)",
                "    graph = StateGraph(State)",
                '    graph.add_node("code_chain", step)',
                '    graph.add_node("step6", step)',
                '    graph.add_node("step5", step)',
                '    graph.add_node("step7", step)',
                '    graph.add_node("step8", step)',
                '    graph.add_edge(["code_chain", "step6"], "step5")',
                '    graph.add_edge(["step5", "step7"], "step8")',
                "    return graph.compile()",
            ]
        )
        variable = select_graph_variable(source)
        self.assertEqual(variable, "build")
        result = parse_graph(source, variable)
        assert isinstance(result, ParseSuccess)
        names = set(_names(result))
        self.assertTrue({"code_chain", "step5", "step6", "step7", "step8"} <= names)
        self.assertNotIn("step3", names)
        joins = [(edge.source, edge.target, edge.conditional) for edge in result.edges]
        self.assertEqual(
            joins,
            [
                ("code_chain", "step5", False),
                ("step6", "step5", False),
                ("step5", "step8", False),
                ("step7", "step8", False),
            ],
        )


class ConditionalEdgeTests(unittest.TestCase):
    def test_conditional_marks_source_and_does_not_draw_targets(self):
        with tempfile.TemporaryDirectory() as raw:
            marker = Path(raw) / "path-ran.txt"
            source_text = (
                "def source_fn(state):\n"
                "    return state\n"
                "def other_fn(state):\n"
                "    return state\n"
                "def path(state):\n"
                f"    open(r'{marker}', 'w').write('ran')\n"
                "    return 'a'\n"
                "builder = StateGraph(SimpleState)\n"
                'builder.add_node("source", source_fn)\n'
                'builder.add_node("other", other_fn)\n'
                'builder.add_edge(START, "source")\n'
                'builder.add_conditional_edges(source, path, {"a": "other"})\n'
                "graph = builder.compile()\n"
            )
            result = parse_graph(source_text, "graph")
        self.assertIsInstance(result, ParseSuccess)
        assert isinstance(result, ParseSuccess)
        source = next(node for node in result.nodes if node.name == "source")
        other = next(node for node in result.nodes if node.name == "other")
        self.assertTrue(source.conditional)
        self.assertFalse(other.conditional)
        labeled = next(edge for edge in result.edges if edge.source == "source" and edge.target == "other")
        self.assertTrue(labeled.conditional)
        self.assertEqual(labeled.label, "a")
        self.assertIn(("START", "source"), [(edge.source, edge.target) for edge in result.edges])
        self.assertFalse(marker.exists())

    def test_keyword_path_map_matches_positional_dict(self):
        source = CONDITIONAL.replace(
            'builder.add_conditional_edges(source, path, {"a": "other"})',
            'builder.add_conditional_edges(source, path, path_map={"a": "other"})',
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        labeled = next(edge for edge in result.edges if edge.target == "other")
        self.assertEqual((labeled.source, labeled.target, labeled.conditional, labeled.label), ("source", "other", True, "a"))

    def test_non_literal_map_draws_no_target(self):
        source = CONDITIONAL.replace(
            'builder.add_conditional_edges(source, path, {"a": "other"})',
            "routes = {'a': 'other'}\nbuilder.add_conditional_edges(source, path, routes)",
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        source_node = next(node for node in result.nodes if node.name == "source")
        self.assertTrue(source_node.conditional)
        self.assertFalse(any(edge.target == "other" for edge in result.edges))

    def test_end_value_becomes_a_conditional_edge(self):
        source = CONDITIONAL.replace('{"a": "other"}', '{"done": END}')
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        self.assertIn("END", _names(result))
        labeled = next(edge for edge in result.edges if edge.target == "END" and edge.source == "source")
        self.assertTrue(labeled.conditional)
        self.assertEqual(labeled.label, "done")

    def test_normal_edge_replaces_conditional_on_the_same_pair(self):
        source = CONDITIONAL.replace(
            "graph = builder.compile()",
            'builder.add_edge("source", "other")\ngraph = builder.compile()',
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        pair = [edge for edge in result.edges if edge.source == "source" and edge.target == "other"]
        self.assertEqual(len(pair), 1)
        self.assertFalse(pair[0].conditional)


class SyntaxErrorTests(unittest.TestCase):
    def test_syntax_error_is_a_failure_not_an_exception(self):
        result = parse_graph(BROKEN, "graph")
        self.assertIsInstance(result, ParseFailure)
        assert isinstance(result, ParseFailure)
        self.assertIn("语法错误", result.message)
