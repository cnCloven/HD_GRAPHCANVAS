"""图源码夹具。解析测试只喂字符串，不执行这些文件。"""

SAMPLE = """from langgraph.graph import StateGraph, START, END
from typing import TypedDict

class SimpleState(TypedDict):
    message: str
    processed: bool

def greet_node(state: SimpleState) -> dict:
    return {"message": state["message"]}

def process_node(state: SimpleState) -> dict:
    return {"processed": True}

builder = StateGraph(SimpleState)
builder.add_node("greet", greet_node)
builder.add_node("process", process_node)
builder.add_edge(START, "greet")
builder.add_edge("greet", "process")
builder.add_edge("process", END)
graph = builder.compile()
"""

OTHER_BUILDER = """def greet_node(state):
    return state

builder = StateGraph(SimpleState)
builder.add_node("greet", greet_node)
builder.add_edge(START, "greet")
other = StateGraph(SimpleState)
other.add_node("nope", greet_node)

def hidden_block():
    builder.add_node("hidden", greet_node)

graph = builder.compile()
"""

CONDITIONAL = """def source_fn(state):
    return state

def other_fn(state):
    return state

def path(state):
    return "a"

builder = StateGraph(SimpleState)
builder.add_node("source", source_fn)
builder.add_node("other", other_fn)
builder.add_edge(START, "source")
builder.add_conditional_edges(source, path, {"a": "other"})
graph = builder.compile()
"""

BROKEN = "def bad(\n    return 1\n"
