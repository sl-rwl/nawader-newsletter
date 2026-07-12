from langgraph.graph import StateGraph, END
from graph.state import NewsletterState
from graph.nodes import gatekeeper_node, researcher_node, writer_node, editor_node, formatter_node
from graph.router import route_after_gatekeeper, route_after_editor

# 1) Create the graph around the shared state
workflow = StateGraph(NewsletterState)

# 2) Register the nodes (the "employees")
workflow.add_node("gatekeeper", gatekeeper_node)
workflow.add_node("researcher", researcher_node)
workflow.add_node("writer", writer_node)
workflow.add_node("editor", editor_node)
workflow.add_node("formatter", formatter_node)

# 3) Entry point: every topic is validated BEFORE any work happens
workflow.set_entry_point("gatekeeper")

# 4) First conditional edge — the input guard.
#    VALID -> researcher; OFF_TOPIC -> END immediately (no search, no writing).
workflow.add_conditional_edges(
    "gatekeeper",
    route_after_gatekeeper,
    {"researcher": "researcher", "reject": END},
)

# 5) Fixed edges: researcher -> writer -> editor
workflow.add_edge("researcher", "writer")
workflow.add_edge("writer", "editor")

# 6) Second conditional edge — the reflection loop lives here.
workflow.add_conditional_edges(
    "editor",
    route_after_editor,
    {"formatter": "formatter", "writer": "writer"},
)

# 7) The formatter is the last stop
workflow.add_edge("formatter", END)

# 8) Compile ONCE at import time — the API reuses this compiled graph
newsletter_graph = workflow.compile()
