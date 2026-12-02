import inspect
from typing import Optional, TypedDict
from langgraph.graph import StateGraph, START, END
from agents.registry import REGISTRY
from schema import AgentResult

THRESHOLD = 0.6
WEATHER_WORDS = ["weather", "rain", "irrigat", "water", "forecast",
                 "dry", "mvua", "hali ya hewa"]


class State(TypedDict):
    question: str
    farm: dict
    image_path: Optional[str]
    routes: list
    results: list
    decision: str
    final: Optional[dict]


def route(state):
    q = state["question"].lower()
    routes = []
    if state.get("image_path"):
        routes.append("crop_health")
    if any(w in q for w in WEATHER_WORDS):
        routes.append("weather")
    return {"routes": routes}


async def run_agents(state):
    results = []
    for name in state["routes"]:
        fn = REGISTRY.get(name)
        if not fn:
            continue
        try:
            res = fn(state)
            if inspect.isawaitable(res):
                res = await res
            results.append(res)
        except Exception:
            results.append(AgentResult(agent=name, answer="This agent failed.",
                                       confidence=0.0, needs_expert=True))
    return {"results": results}


def validate(state):
    res = state["results"]
    weak = (not res
            or min(r.confidence for r in res) < THRESHOLD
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
graph = g.compile()


async def run(question, farm, image_path=None):
    out = await graph.ainvoke({
        "question": question, "farm": farm, "image_path": image_path,
        "routes": [], "results": [], "decision": "", "final": None})
    return out["final"]