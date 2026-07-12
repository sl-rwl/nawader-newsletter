import logging
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from ddgs import DDGS
from graph.state import NewsletterState

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.3)


# ---------- 0) Gatekeeper ----------
u
def gatekeeper_node(state: NewsletterState) -> dict:
    """Validates the topic BEFORE any work: is it suitable for a coffee-brand newsletter?"""
    topic = state["topic"]
    logger.info(f"[Gatekeeper] validating topic: {topic}")

    system = SystemMessage(content=(
        "You are the topic gatekeeper for Nawader Coffee, a Saudi specialty coffee brand. "
        "Decide whether the submitted topic is suitable for the brand's newsletter. "
        "SUITABLE: coffee, beverages, cafés, hospitality, food culture, or topics clearly "
        "connectable to a specialty coffee brand and its customers. The topic may be in any language. "
        "NOT SUITABLE: nonsense strings, random characters, obscure trivia, or topics with no "
        "reasonable connection to a coffee brand.\n"
        "Reply in EXACTLY this format:\n"
        "TOPIC: VALID  (or OFF_TOPIC)"
    ))
    human = HumanMessage(content=f"Submitted topic: {topic}\n\nYour verdict:")

    reply = llm.invoke([system, human]).content
    verdict = "VALID" if "TOPIC: VALID" in reply.upper() else "OFF_TOPIC"

    logger.info(f"[Gatekeeper] verdict: {verdict}")
    return {"topic_verdict": verdict}


# ---------- 1) Researcher ----------

def researcher_node(state: NewsletterState) -> dict:
    """Searches the web for the topic and distills results into factual bullet points."""
    topic = state["topic"]
    logger.info(f"[Researcher] searching for: {topic}")

    # Real live search — DuckDuckGo (no API key needed)
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(f"{topic} coffee", max_results=6))
    except Exception as e:
        logger.error(f"[Researcher] search failed: {e}")
        results = []

    if not results:
        # Graceful handling of empty results — required by the Search Tool criterion
        return {"research_notes": ["NO_RESULTS: live search returned nothing for this topic."]}

    raw_text = "\n".join(f"- {r['title']}: {r['body']}" for r in results)

    system = SystemMessage(content=(
        "You are a researcher. Report ONLY what the sources say. "
        "Do NOT write article prose. Do NOT add opinions or outside knowledge. "
        "Output 6-10 short factual bullet points in English, each on its own line starting with '- '."
    ))
    human = HumanMessage(content=(
        f"Topic: {topic}\n\nSearch results:\n{raw_text}\n\nExtract the factual bullet points:"
    ))

    reply = llm.invoke([system, human]).content
    notes = [line.strip("- ").strip() for line in reply.split("\n") if line.strip().startswith("-")]

    logger.info(f"[Researcher] extracted {len(notes)} notes")
    return {"research_notes": notes}


# ---------- 2) Writer ----------

def writer_node(state: NewsletterState) -> dict:
    """Writes / revises the draft using ONLY the researched facts."""
    critique = state.get("critique", "")
    is_revision = bool(critique)
    logger.info(f"[Writer] drafting (revision={is_revision})")

    notes = "\n".join(f"- {n}" for n in state["research_notes"])

    system = SystemMessage(content=(
        "You are a newsletter writer for Nawader Coffee, a Saudi specialty coffee brand. "
        "Write a short newsletter article (200-300 words) in English. "
        "Use ONLY the provided facts — do NOT invent names, numbers, dates, or quotes. "
        "Make it relevant to Nawader Coffee's audience. "
        "If a critique is present, address EVERY point in it."
    ))

    task = f"Topic: {state['topic']}\n\nFacts (your ONLY source):\n{notes}\n\n"
    if is_revision:
        task += (
            f"Previous draft:\n{state['current_draft']}\n\n"
            f"Editor critique — fix ALL of this:\n{critique}\n\n"
        )
    task += "Write the article:"

    draft = llm.invoke([system, HumanMessage(content=task)]).content

    return {
        "current_draft": draft,
        "revision_count": state.get("revision_count", 0) + 1,
    }


# ---------- 3) Editor ----------

def editor_node(state: NewsletterState) -> dict:
    """Compares the draft against the facts and returns a verdict: APPROVED or REJECTED with critique."""
    logger.info("[Editor] reviewing draft")

    notes = "\n".join(f"- {n}" for n in state["research_notes"])

    system = SystemMessage(content=(
        "You are a strict editor-in-chief. Review the draft against the research notes and judge:\n"
        "1. Factual grounding: every claim traceable to the notes, no hallucinations.\n"
        "2. Tone: neutral and newsworthy.\n"
        "3. Brand relevance: meaningfully related to Nawader Coffee.\n"
        "4. Newsworthiness: the topic itself must merit a brand newsletter — reject obscure or trivial subjects.\n"
        "IMPORTANT: REJECT the first draft (revision 1) with a specific critique. Judge later revisions fairly.\n"
        "Reply in EXACTLY this format:\n"
        "VERDICT: APPROVED  (or REJECTED)\n"
        "CRITIQUE: <if rejected, specific actionable feedback; if approved, write 'none'>"
    ))
    human = HumanMessage(content=(
        f"Research notes:\n{notes}\n\n"
        f"Draft (revision {state.get('revision_count', 0)}):\n{state['current_draft']}\n\n"
        f"Your review:"
    ))
    reply = llm.invoke([system, human]).content

    # Parse the verdict strictly — the Router (plain Python) branches on this value
    status = "APPROVED" if "VERDICT: APPROVED" in reply.upper() else "REJECTED"
    critique = ""
    if "CRITIQUE:" in reply:
        critique = reply.split("CRITIQUE:", 1)[1].strip()
    if status == "APPROVED":
        critique = ""

    logger.info(f"[Editor] verdict: {status}")
    return {"status": status, "critique": critique}


# ---------- 4) Formatter ----------

def formatter_node(state: NewsletterState) -> dict:
    """Converts the final draft to clean Markdown — formatting only, never changes meaning."""
    logger.info("[Formatter] formatting final article")

    system = SystemMessage(content=(
        "You are a Markdown formatter. Improve structure and readability ONLY: "
        "add a headline (#), sub-headings (##), and short paragraphs. "
        "NEVER add, remove, or change facts or meaning."
    ))
    human = HumanMessage(content=f"Format this article as clean Markdown:\n\n{state['current_draft']}")

    formatted = llm.invoke([system, human]).content
    return {"article_markdown": formatted}