import logging
from graph.state import NewsletterState

logger = logging.getLogger(__name__)

MAX_REVISIONS = 3


def route_after_gatekeeper(state: NewsletterState) -> str:
    """
    Plain Python router (NOT an LLM) — first conditional branch in the graph.
    OFF_TOPIC topics never enter the pipeline: no search, no writing, no wasted calls.
    """
    if state["topic_verdict"] == "VALID":
        logger.info("[Router] topic valid -> researcher")
        return "researcher"

    logger.info("[Router] topic off-topic -> workflow ends immediately")
    return "reject"


def route_after_editor(state: NewsletterState) -> str:
    """
    Plain Python router (NOT an LLM) — second conditional branch.
    Decides the next node based on the Editor's verdict and the revision count.
    Owns the safety cap that guarantees the workflow always terminates.
    """
    if state["status"] == "APPROVED":
        logger.info("[Router] draft approved -> formatter")
        return "formatter"

    if state.get("revision_count", 0) >= MAX_REVISIONS:
        logger.info(f"[Router] revision cap ({MAX_REVISIONS}) reached -> formatter (forced exit)")
        return "formatter"

    logger.info("[Router] draft rejected -> back to writer with critique")
    return "writer"
