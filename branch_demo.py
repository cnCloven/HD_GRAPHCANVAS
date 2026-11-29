from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Literal

# 循环必须有出口，否则图会一直转
MAX_TRIES = 3

# Step 1: 定义 State
class TicketState(TypedDict):
    text: str
    category: str
    urgent: bool
    tries: int
    fixed: bool
    reply: str


# Step 2: 定义节点函数
def classify_node(state: TicketState) -> dict:
    """分类节点：按关键词把工单分成 bug / question / other"""
    text = state["text"]
    print(f"[classify] 收到: {text}")
    if "崩溃" in text or "报错" in text:
        category = "bug"
    elif "怎么" in text or "?" in text or "？" in text:
        category = "question"
    else:
        category = "other"
    return {"category": category}


def severity_node(state: TicketState) -> dict:
    """严重程度节点：只有 bug 会走到这里"""
    urgent = "崩溃" in state["text"] or "无法" in state["text"]
    print(f"[severity] 紧急={urgent}")
    return {"urgent": urgent}


def escalate_node(state: TicketState) -> dict:
    """升级节点：紧急 bug 转人工"""
    print("[escalate] 转给值班同学")
    return {"reply": f"已升级处理：{state['text']}"}


def auto_fix_node(state: TicketState) -> dict:
    """自动修复节点：普通 bug 每进来一次算试一次"""
    n = state["tries"] + 1
    print(f"[auto_fix] 第{n}次尝试")
    return {"tries": n, "reply": f"第{n}次：请重启后再试。"}


def verify_node(state: TicketState) -> dict:
    """复查节点：第 2 次起算修好。没修好就会绕回 auto_fix"""
    fixed = state["tries"] >= 2
    print(f"[verify] 第{state['tries']}次复查 修好={fixed}")
    return {"fixed": fixed}


def faq_node(state: TicketState) -> dict:
    """问答节点：常见问题直接回答"""
    print("[faq] 匹配常见问题")
    return {"reply": "打开设置页，点「帮助」即可查看步骤。"}


def manual_node(state: TicketState) -> dict:
    """人工节点：分不出来的留给人工"""
    print("[manual] 放入人工队列")
    return {"reply": f"已记录，稍后人工回复：{state['text']}"}


# Step 3: 路由函数（只看 state，不改 state）
def route_by_category(state: TicketState) -> Literal["bug", "question", "other"]:
    if state["category"] == "bug":
        return "bug"
    if state["category"] == "question":
        return "question"
    return "other"


def route_by_urgency(state: TicketState) -> Literal["urgent", "normal"]:
    if state["urgent"]:
        return "urgent"
    return "normal"


def route_after_verify(state: TicketState) -> Literal["retry", "done"]:
    """没修好且还没到上限：回到 auto_fix，形成环"""
    if state["fixed"] or state["tries"] >= MAX_TRIES:
        return "done"
    return "retry"


# Step 4: 构建图
#                  ┌─ urgent → escalate ────────────────────────→ END
#   START → classify ┤
#                  │              ┌──── retry ────┐
#                  │              ▼               │
#                  ├─ bug → severity ─ normal → auto_fix → verify ─ done → END
#                  ├─ question → faq ─────────────────────────────→ END
#                  └─ other    → manual ──────────────────────────→ END
builder = StateGraph(TicketState)

builder.add_node("classify", classify_node)
builder.add_node("severity", severity_node)
builder.add_node("escalate", escalate_node)
builder.add_node("auto_fix", auto_fix_node)
builder.add_node("verify", verify_node)
builder.add_node("faq", faq_node)
builder.add_node("manual", manual_node)

builder.add_edge(START, "classify")
builder.add_conditional_edges(
    "classify",
    route_by_category,
    {"bug": "severity", "question": "faq", "other": "manual"},
)
builder.add_conditional_edges(
    "severity",
    route_by_urgency,
    {"urgent": "escalate", "normal": "auto_fix"},
)
# 环就这一条：verify --retry--> auto_fix，再由 auto_fix 走回 verify
builder.add_edge("auto_fix", "verify")
builder.add_conditional_edges(
    "verify",
    route_after_verify,
    {"retry": "auto_fix", "done": END},
)
builder.add_edge("escalate", END)
builder.add_edge("faq", END)
builder.add_edge("manual", END)

# Step 5: 编译图
graph = builder.compile()

# Step 6: 直接运行本文件时才执行；langgraph dev 导入 graph 时不跑
if __name__ == "__main__":
    samples = ["程序崩溃，无法保存", "保存时偶尔报错", "怎么导出？", "谢谢"]
    empty = {"category": "", "urgent": False, "tries": 0, "fixed": False, "reply": ""}
    for text in samples:
        result = graph.invoke({"text": text, **empty})
        print(
            f"分类={result['category']} 紧急={result['urgent']} "
            f"次数={result['tries']} 修好={result['fixed']} 回复={result['reply']}\n"
        )
