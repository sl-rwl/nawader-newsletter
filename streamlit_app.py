import os
import requests
import streamlit as st

# The UI reaches the workflow ONLY through HTTP — it never imports the graph
API_URL = os.getenv("API_URL", "http://localhost:8001")

st.set_page_config(page_title="Nawader Newsletter", page_icon="📰", layout="centered")

st.title("📰 Nawader Newsletter Writer")
st.caption("A multi-agent team: Gatekeeper → Researcher → Writer → Editor → Formatter (with a reflection loop)")

# --- Input form: one topic field + one button (a form, not a chat) ---
topic = st.text_input("Article topic", placeholder="e.g. Specialty coffee quality and standards")
generate = st.button("Generate article", type="primary")

if generate:
    if not topic.strip():
        st.error("Please enter a topic first.")
    else:
        with st.spinner("The team is working: validating, researching, writing, editing..."):
            try:
                resp = requests.post(
                    f"{API_URL}/generate",
                    json={"topic": topic},
                    timeout=300,  # reflection cycles can take a while
                )
            except requests.exceptions.RequestException:
                st.error("Could not reach the API. Is the FastAPI server running on port 8001?")
                st.stop()

        if resp.status_code != 200:
            st.error(f"API error ({resp.status_code}): {resp.json().get('error', 'unknown error')}")
            st.stop()

        data = resp.json()

        # --- Gatekeeper rejected the topic: nothing was generated ---
        if data["final_status"] == "OFF_TOPIC":
            st.warning("🚧 Topic rejected by the Gatekeeper — not suitable for a Nawader Coffee newsletter. "
                       "No research or writing was performed.")
            st.stop()

        # --- Status row: approved vs. cap reached + how many revisions ran ---
        col1, col2 = st.columns(2)
        with col1:
            if data["final_status"] == "APPROVED":
                st.success("✅ Editor approved")
            else:
                st.warning("⚠️ Revision cap reached (forced exit)")
        with col2:
            st.metric("Revisions", data["revision_count"])

        # --- The final article ---
        st.divider()
        st.markdown(data["article_markdown"])
        st.divider()
        st.download_button(
            "⬇️ Download article (Markdown)",
            data=data["article_markdown"],
            file_name="nawader_newsletter.md",
            mime="text/markdown",
        )
        st.divider()

        # --- Observability: the process behind the article (graded!) ---
        with st.expander("🔎 Research notes (the Writer's only source of facts)"):
            for note in data["research_notes"]:
                st.markdown(f"- {note}")

        with st.expander("📝 Final editor critique"):
            if data["final_critique"]:
                st.markdown(data["final_critique"])
            else:
                st.markdown("_No critique — the draft was approved clean._")
