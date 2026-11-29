import unittest

from graphcanvas.parse import ParseSuccess, parse_graph
from tests.fixtures import SAMPLE


class JumpTests(unittest.TestCase):
    def test_sample_jumps_to_function_not_node_name(self):
        result = parse_graph(SAMPLE, "graph")
        self.assertIsInstance(result, ParseSuccess)
        assert isinstance(result, ParseSuccess)
        self.assertEqual(set(result.jumps), {"greet", "process"})
        self.assertNotIn("START", result.jumps)
        self.assertNotIn("END", result.jumps)
        greet = result.jumps["greet"]
        self.assertEqual(greet.kind, "function")
        self.assertEqual((greet.start_line, greet.end_line), (8, 9))
        self.assertEqual(result.jumps["process"].kind, "function")

    def test_node_name_does_not_win_over_binding(self):
        source = "\n".join(
            [
                "def greet(state):",
                "    return state",
                "@decorate",
                "def greet_node(state):",
                "    return state",
                "builder = StateGraph(SimpleState)",
                'builder.add_node("greet", greet_node)',
                "graph = builder.compile()",
            ]
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        jump = result.jumps["greet"]
        self.assertEqual(jump.kind, "function")
        self.assertEqual((jump.start_line, jump.end_line), (3, 5))

    def test_shared_function_has_one_span(self):
        source = "\n".join(
            [
                "def greet_node(state):",
                "    return state",
                "builder = StateGraph(SimpleState)",
                'builder.add_node("a", greet_node)',
                'builder.add_node("b", greet_node)',
                "graph = builder.compile()",
            ]
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        self.assertEqual(result.jumps["a"], result.jumps["b"])
        self.assertEqual(result.jumps["a"].kind, "function")

    def test_lambda_partial_import_and_attribute(self):
        source = "\n".join(
            [
                "from other import imported_fn",
                "def greet_node(state):",
                "    return state",
                "builder = StateGraph(SimpleState)",
                'builder.add_node("lam", lambda state: state)',
                'builder.add_node("part", partial(greet_node, 1))',
                'builder.add_node("ext", imported_fn)',
                'builder.add_node("attr", pkg.fn)',
                "graph = builder.compile()",
            ]
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        self.assertEqual(result.jumps["lam"].kind, "no_body")
        self.assertEqual(result.jumps["part"].kind, "no_body")
        self.assertEqual(result.jumps["ext"].kind, "other_file")
        self.assertEqual(result.jumps["attr"].kind, "other_file")
        self.assertIsNone(result.jumps["lam"].start_line)

    def test_nested_function_is_not_a_jump_target(self):
        source = "\n".join(
            [
                "def outer():",
                "    def greet_node(state):",
                "        return state",
                "builder = StateGraph(SimpleState)",
                'builder.add_node("greet", greet_node)',
                "graph = builder.compile()",
            ]
        )
        result = parse_graph(source, "graph")
        assert isinstance(result, ParseSuccess)
        self.assertEqual(result.jumps["greet"].kind, "no_body")
