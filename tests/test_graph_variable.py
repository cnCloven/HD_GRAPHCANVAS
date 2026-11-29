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
