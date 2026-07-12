# 📰 Nawader Newsletter Team — Multi-Agent Writer with LangGraph

A multi-agent newsletter writer for Nawader Coffee. The user submits a **topic** and receives a clean, fact-checked Markdown article. Instead of one all-purpose agent, a **team of specialist agents** passes work down a fixed line — gatekeep → research → write → edit → format — with a **reflection loop**: a strict Editor rejects weak drafts with actionable critique, and the Writer revises until approval (or a safety cap).

Built with **LangGraph**, **ChatGroq**, **DuckDuckGo search**, **FastAPI**, and **Streamlit**.

---

## Architecture

```
                  ┌───────────────────────────────────────────────────┐
                  │                LangGraph workflow                  │
                  │                                                    │
 Streamlit UI ────► Gatekeeper ──OFF_TOPIC──► END (no work performed)  │
 (form, not chat) │      │ VALID                                       │
      HTTP        │      ▼                                             │
                  │  Researcher ──► Writer ──► Editor                  │
                  │                   ▲           │                    │
                  │                   │        Router                  │
                  │                   │     (plain Python)             │
                  │       REJECTED + critique │                        │
                  │       (revision_count<3)  │ APPROVED or cap hit    │
                  │                   └───────┤                        │
                  │                           ▼                        │
                  │                       Formatter ──► END            │
                  └───────────────────────────────────────────────────┘
```

- **Five nodes, two conditional branches**: an input guard at the gate and the reflection loop after the Editor.
- The **Gatekeeper** validates the topic BEFORE any work: off-topic and nonsense inputs are rejected in seconds — no search, no LLM writing, no wasted resources.
- The **UI never imports the graph** — it reaches the workflow only through an HTTP call to FastAPI.
- Both **Routers are plain Python functions**, not LLMs: they branch on parsed verdicts, and the second one owns the revision cap (3) that guarantees termination.
- The graph is **compiled once at import time**; the API reuses it for every request.

## Shared State

One strictly-typed `TypedDict` flows through every node:

| Field | Type | Written by → purpose |
|---|---|---|
| `topic` | `str` | User input → subject of the article |
| `topic_verdict` | `Literal["VALID","OFF_TOPIC",""]` | Gatekeeper → the value the first Router branches on |
| `research_notes` | `list[str]` | Researcher → factual bullets; the Writer's ONLY source of facts |
| `current_draft` | `str` | Writer → latest article version |
| `critique` | `str` | Editor → feedback the Writer must address next pass |
| `status` | `Literal["APPROVED","REJECTED",""]` | Editor → the value the second Router branches on |
| `revision_count` | `int` | Writer → drafts written so far; caps the loop |
| `article_markdown` | `str` | Formatter → the final output the API returns |

Each node returns only a **partial update dict** (the fields it changed); LangGraph merges it into the state.

## Project Structure

```
NawaderNewsletter/
├── graph/
│   ├── state.py          # TypedDict shared state (strictly typed, Literal verdicts)
│   ├── nodes.py          # gatekeeper, researcher, writer, editor, formatter (distinct personas)
│   ├── router.py         # two plain-Python conditional routers + revision cap
│   └── build_graph.py    # wires nodes/edges, compiles the graph once
├── api/
│   └── main.py           # FastAPI app, POST /generate
├── streamlit_app.py      # form UI that calls the API over HTTP
├── evidence/             # screenshots of all documented test runs
├── .env                  # GROQ_API_KEY (not committed)
├── requirements.txt
└── README.md
```

## How to Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
Create `.env` in the project root:
```
GROQ_API_KEY=your_groq_api_key_here
```
(DuckDuckGo search needs no API key.)

### 3. Start the FastAPI backend (Terminal 1)
```bash
uvicorn api.main:app --reload --port 8001
```
Swagger docs: http://localhost:8001/docs

### 4. Start the Streamlit UI (Terminal 2)
```bash
streamlit run streamlit_app.py
```

Enter a topic (e.g. *Specialty coffee quality and standards*) and press **Generate article**. The status row shows the outcome and revision count; expanders reveal the research notes and the final critique, making the reflection process visible.

## API Reference

**`POST /generate`**

Request body:
```json
{ "topic": "Specialty coffee quality and standards" }
```

Response:
```json
{
  "article_markdown": "# ...",
  "research_notes": ["...", "..."],
  "revision_count": 2,
  "final_status": "APPROVED",
  "final_critique": ""
}
```

- `final_status` is one of three values: `"APPROVED"` (Editor genuinely approved), `"REVISION_CAP_REACHED"` (forced exit at the cap), or `"OFF_TOPIC"` (Gatekeeper rejected the topic before any work).
- Empty or missing topic → **HTTP 400** with `{"error": "topic must be a non-empty string"}`. (An off-topic-but-valid request returns 200 with the `OFF_TOPIC` flag — the request itself is well-formed; the topic is what gets rejected.)
- Workflow failure → **HTTP 500** with a clear JSON error.

## Key Design Choices

| Choice | Rationale |
|---|---|
| **Gatekeeper as the entry node** | Input validation before resource use: nonsense topics are rejected in one cheap LLM call instead of triggering search + multiple writing/editing calls |
| **DuckDuckGo (`ddgs`) for live search** | Real web search with zero signup and no API key — freshly gathered data on every run |
| **Graceful empty-search handling** | If search fails or returns nothing, the Researcher emits a `NO_RESULTS` note instead of crashing |
| **Gatekeeper & Editor reply in forced formats** (`TOPIC: ...` / `VERDICT: ...`) | The Routers are plain Python and need exact values to branch on — formats are parsed strictly in code |
| **Same Writer node for drafting and revising** | It checks whether a critique exists: empty → first draft; present → revision pass addressing every point |
| **Routers as plain functions** | Deterministic control flow should not depend on an LLM; the cap guarantees termination |
| **Graph compiled once at import** | The API calls the pre-compiled graph per request instead of rebuilding it |
| **Editor sees the revision number** | The draft is labeled `Draft (revision N)` so judgment can account for revision history |
| **`temperature=0.3`** | Factual, grounded writing matters more than creativity in a fact-checked newsletter |
| **All prompts in English** | The output article is English and the forced verdict formats must be parsed exactly |

## Anti-Hallucination & Quality Guardrails

- The **Gatekeeper** blocks unsuitable topics before any content is generated.
- The **Researcher** reports only what sources say — no prose, no opinions.
- The **Writer** uses ONLY `research_notes` — inventing names, numbers, dates, or quotes is prohibited by its persona.
- The **Editor** checks four criteria: factual grounding, tone, brand relevance, and newsworthiness of the subject itself.
- The **Formatter** may change structure only — never meaning.
- Each persona lives in its own system prompt with hard task boundaries.

---

## Test Cases (actual observed runs)

> Testing methodology: for tests 2 and 3 we temporarily injected a strictness instruction into the **Editor's system prompt only** — demonstrating that node behavior is fully controlled by its persona prompt. The injected line was removed after testing and a clean run confirmed normal behavior. Tests 1-3 were performed on v1.0 (before the Gatekeeper was added); tests 4-6 on v1.1. Screenshots for every run are in `evidence/`.

### Test 1 — Clean run ✅
- **Topic:** `Specialty coffee quality and standards`
- **Result:** Editor **APPROVED**, `revision_count = 1`
- Every claim in the article traces back to the research notes (SCA standards, Q-grading with the 80-point threshold, cupping protocol). Terminal log shows the full chain. **Re-verified on v1.1** after adding the Gatekeeper (regression check passed — normal topics are unaffected by the gate).

### Test 2 — Revision in action 🔁
- **Result:** REJECTED → revised → REJECTED → revised → **APPROVED**, `revision_count = 3`
- Terminal log shows the loop working twice: `verdict: REJECTED → [Router] back to writer with critique → [Writer] drafting (revision=True)` — then final approval.
- **Natural confirmation (no injection, v1.0):** the borderline topic `The history of tea in the Middle East` was naturally rejected twice by the ordinary Editor (weak brand relevance) and approved on the third draft.

### Test 3 — Safety cap ⚠️
- **Result:** REJECTED ×3 → `[Router] revision cap (3) reached -> formatter (forced exit)` → `final_status = "REVISION_CAP_REACHED"`, populated critique.
- The UI clearly displayed the forced exit distinctly from genuine approval. Proves the workflow **always terminates**.

### Test 4 — Newsworthiness criterion (Editor) 🚫
- **Topic:** `xyzabc123 qwerty` on v1.0 (no Gatekeeper yet): the pipeline stayed factually grounded but wrote a newsletter about whatever the search surfaced — factual, yet not newsletter-worthy.
- **Fix #1:** added a 4th Editor criterion (newsworthiness). The trivial framing then got REJECTED; in one observed run the Writer reframed the input into an online-security article tied to the brand (approved at revision 2) — the criterion filters trivial framings, but a clever Writer can still elevate weak inputs.
- **Conclusion:** draft-level checks are not enough for bad inputs → led directly to the Gatekeeper (Test 5).

### Test 5 — Gatekeeper input guard (v1.1) 🚧
- **Topic:** `xyzabc123 qwerty`
- **Result:** rejected at the gate **in seconds** — `[Gatekeeper] verdict: OFF_TOPIC → workflow ends immediately`. No search, no writing, `final_status = "OFF_TOPIC"`, and the UI explains that no work was performed.
- **Regression checks:** `Specialty coffee quality and standards` still approves cleanly (revision 1); an Arabic topic (`جودة القهوة المختصة`) passes the gate and produces a normal article — the gate accepts any language.
- **Observed borderline behavior (documented honestly):** the tea-history topic that flowed through the full pipeline on v1.0 is now filtered at the gate — the Gatekeeper judged a tea-history piece unsuitable for a coffee-brand newsletter even though "beverages" are listed as acceptable. Borderline topics are where LLM judgment varies; the gate's strictness is tunable in one prompt line, and the v1.0 runs remain documented evidence of the reflection loop.

### Edge cases
- **Empty topic** → `POST /generate` with `{"topic": ""}` returns **400** with a clear JSON error.
- **Empty search results** → Researcher returns a `NO_RESULTS` note; the workflow completes without crashing.
- **Backend down** → the UI shows a friendly "Could not reach the API" message instead of crashing.

## Assumptions

- The output newsletter is written in **English**, matching the assignment's example topics and response shape; input topics may be in any language.
- `revision_count` counts **drafts written** (first draft = 1); the cap of 3 means at most three drafts are produced before forced exit.
- Two extra state fields were added beyond the six required (the spec says "at least these fields"): `article_markdown` (the Formatter's output) and `topic_verdict` (the Gatekeeper's verdict).
- The backend runs on port **8001** to avoid conflicts with other local services.
- DuckDuckGo was chosen over Tavily to keep the project runnable with zero extra signup; swapping in Tavily would only change the Researcher's search call.
