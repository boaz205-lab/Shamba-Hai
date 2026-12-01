from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from schema import AgentResult
from agents import REGISTRY

THRESHOLD = 0.6

class State(TypedDict):
    question: str
    farm: dict
    image_path: Optional[str]
    routes: list
    results: list
    decision: str
    final: Optional[dict]

def route(state):
    routes = []
    if state.get("image_path"):
        routes.append("crop_health")
    # add rules here as agents arrive, e.g. weather words -> "weather"
    if not routes:
        routes = ["crop_health"]
    return {"routes": routes}

def run_agents(state):
    results = []
    for name in state["routes"]:
        fn = REGISTRY.get(name)
        if not fn:
            continue
        try:
            results.append(fn(state))
        except Exception:
            results.append(AgentResult(agent=name, answer="This agent failed.",
                                       confidence=0.0, needs_expert=True))
    return {"results": results}

def validate(state):
    res = state["results"]
    weak = (not res or min(r.confidence for r in res) < THRESHOLD
            or any(r.needs_expert for r in res))
    return {"decision": "needs_review" if weak else "approved"}

def respond(state):
    res = state["results"]
    review = state["decision"] == "needs_review"
    return {"final": {
        "decision": state["decision"],
        "answer": ("I am not confident. Please show this to your extension officer."
                   if review else " ".join(r.answer for r in res)),
        "confidence": min((r.confidence for r in res), default=0.0),
        "sources": sorted({s for r in res for s in r.sources}),
        "agents": [r.agent for r in res],
    }}

g = StateGraph(State)
g.add_node("route", route)
g.add_node("run_agents", run_agents)
g.add_node("validate", validate)
g.add_node("respond", respond)
g.add_edge(START, "route")
g.add_edge("route", "run_agents")
g.add_edge("run_agents", "validate")
g.add_edge("validate", "respond")
g.add_edge("respond", END)
app = g.compile()

def run(question, farm, image_path=None):
    out = app.invoke({"question": question, "farm": farm,
                      "image_path": image_path, "routes": [],
                      "results": [], "decision": "", "final": None})
    return out["final"]