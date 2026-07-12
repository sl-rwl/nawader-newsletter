import logging
from fastapi import FastAPI, Response, status
from pydantic import BaseModel
from graph.build_graph import newsletter_graph  # pre-compiled graph, built once at import

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Nawader Newsletter API",
    description="Multi-agent newsletter writer (LangGraph): gatekeep -> research -> write -> edit -> format",
    version="1.1.0",
)


class TopicRequest(BaseModel):
    topic: str = ""

@app.post("/generate")
@app.post("/get_article")
def generate_article(request: TopicRequest, response: Response):
    """Runs the full workflow (including reflection cycles) and returns the final state."""

    # Input validation: empty topic -> 400 with a clear JSON error
    if not request.topic or not request.topic.strip():
        response.status_code = status.HTTP_400_BAD_REQUEST
        return {"error": "topic must be a non-empty string"}

    initial_state = {
        "topic": request.topic.strip(),
        "topic_verdict": "",
        "research_notes": [],
        "current_draft": "",
        "critique": "",
        "status": "",
        "revision_count": 0,
        "article_markdown": "",
    }

    try:
        final_state = newsletter_graph.invoke(initial_state)
    except Exception as e:
        logger.error(f"Workflow failed: {e}")
        response.status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return {"error": "workflow failed, please try again"}

    # Gatekeeper rejected the topic before any work happened
    if final_state["topic_verdict"] == "OFF_TOPIC":
        return {
            "article_markdown": "",
            "research_notes": [],
            "revision_count": 0,
            "final_status": "OFF_TOPIC",
            "final_critique": "The topic is not suitable for a Nawader Coffee newsletter.",
        }

    # Flag whether the article was genuinely approved or force-exited at the cap
    final_status = "APPROVED" if final_state["status"] == "APPROVED" else "REVISION_CAP_REACHED"

    return {
        "article_markdown": final_state["article_markdown"],
        "research_notes": final_state["research_notes"],
        "revision_count": final_state["revision_count"],
        "final_status": final_status,
        "final_critique": final_state["critique"],
    }
