import sys
import tempfile
import unittest
from pathlib import Path

from graphcanvas.parse import ParseFailure, ParseSuccess, parse_graph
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

    def test_wrapped_compile_is_not_a_builder(self):
        source = (
            "def greet_node(state):\n"
            "    return state\n"
            "def make():\n"
            "    builder = StateGraph(SimpleState)\n"
            "    builder.add_node('greet', greet_node)\n"
            "    return builder.compile()\n"
            "graph = make()\n"
        )
        result = parse_graph(source, "graph")
        self.assertIsInstance(result, ParseFailure)
        assert isinstance(result, ParseFailure)
        self.assertEqual(result.message, "无法识别构建器")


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
