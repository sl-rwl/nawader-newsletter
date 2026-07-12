from typing import TypedDict, Literal


class NewsletterState(TypedDict):
    """Shared state that flows through every node — each node reads from and writes to it."""
    topic: str  # article subject (user input)
    topic_verdict: Literal["VALID", "OFF_TOPIC", ""]  # Gatekeeper verdict (first conditional branch)
    research_notes: list[str]  # factual bullet points (written by Researcher)
    current_draft: str  # latest article version (written by Writer)
    critique: str  # editor feedback (empty if no rejection)
    status: Literal["APPROVED", "REJECTED", ""]  # editor verdict (Router branches on it)
    revision_count: int  # revision cycles completed (caps the loop)
    article_markdown: str  # final formatted article (written by Formatter)
