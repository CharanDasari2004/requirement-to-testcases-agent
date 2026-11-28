"""
Day 3: Streamlit UI with human checkpoints.

Flow:
  1. Type the client requirement                        -> Agent 1
  2. CHECKPOINT 1: review/edit user stories + answer
     the open questions                                 -> Agent 2
  3. CHECKPOINT 2: review/edit acceptance criteria      -> Agent 3
  4. Review test cases and download them as CSV

Run with:  streamlit run app.py
"""

import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="Requirement to Test Cases", page_icon="🧪", layout="wide")

if not os.getenv("GEMINI_API_KEY"):
    st.error("GEMINI_API_KEY not found. Check your .env file.")
    st.stop()

from agents import (
    CriteriaOutput,
    StoryCriteria,
    UserStory,
    criteria_writer,
    requirement_analyst,
    test_case_generator,
)

STAGES = ["input", "stories", "criteria", "tests"]
STAGE_LABELS = {
    "input": "1. Client requirement",
    "stories": "2. Review user stories",
    "criteria": "3. Review acceptance criteria",
    "tests": "4. Test cases ready",
}

# ---------------------- session state (remembers progress between clicks) ----------------------
DEFAULTS = {
    "stage": "input",
    "requirement": "",
    "open_questions": [],
    "stories_df": None,
    "stories": [],
    "clarifications": "",
    "criteria_df": None,
    "tests_df": None,
}
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)


def go_to(stage: str):
    st.session_state.stage = stage
    st.rerun()


def df_to_stories(df: pd.DataFrame):
    """Turn the (possibly edited) table back into UserStory objects."""
    stories = []
    for _, row in df.fillna("").iterrows():
        text = str(row["story"]).strip()
        if text:
            stories.append(
                UserStory(
                    id=str(row["id"]).strip() or f"US-{len(stories) + 1}",
                    story=text,
                    priority=str(row["priority"]).strip() or "Medium",
                )
            )
    return stories


def df_to_criteria(df: pd.DataFrame) -> CriteriaOutput:
    """Turn the (possibly edited) criteria table back into a CriteriaOutput."""
    grouped = {}
    for _, row in df.fillna("").iterrows():
        text = str(row["criterion"]).strip()
        if text:
            grouped.setdefault(str(row["story_id"]).strip(), []).append(text)
    return CriteriaOutput(items=[StoryCriteria(story_id=sid, criteria=c) for sid, c in grouped.items()])


# ---------------------- sidebar: progress ----------------------
with st.sidebar:
    st.header("Workflow")
    current = STAGES.index(st.session_state.stage)
    for i, key in enumerate(STAGES):
        icon = "✅" if i < current else ("👉" if i == current else "⬜")
        st.write(f"{icon} {STAGE_LABELS[key]}")
    st.divider()
    if st.button("Start over"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

st.title("🧪 Requirement → Test Cases Agent")
st.caption(
    "Three AI agents turn a vague client requirement into user stories, acceptance criteria "
    "and test cases. You review and approve at every checkpoint."
)

stage = st.session_state.stage

# ---------------------- Stage 1: requirement input -> Agent 1 ----------------------
if stage == "input":
    requirement = st.text_area(
        "Client requirement",
        value=st.session_state.requirement,
        height=150,
        placeholder="e.g. Users should be able to reset their password.",
    )
    if st.button("Analyze requirement", type="primary"):
        if not requirement.strip():
            st.warning("Please enter a requirement first.")
        else:
            with st.spinner("Agent 1 (Requirement Analyst) is working..."):
                try:
                    result = requirement_analyst(requirement.strip())
                except Exception as e:
                    st.error(f"Agent 1 failed: {e}")
                    st.stop()
            st.session_state.requirement = requirement.strip()
            st.session_state.open_questions = result.open_questions
            st.session_state.stories_df = pd.DataFrame([s.model_dump() for s in result.user_stories])
            go_to("stories")

# ---------------------- Stage 2: CHECKPOINT 1 -> Agent 2 ----------------------
elif stage == "stories":
    st.subheader("👤 Checkpoint 1: Review user stories")
    st.caption("Edit any cell, add rows, or delete rows. Agents 2 and 3 use exactly what you approve here.")
    edited_stories = st.data_editor(
        st.session_state.stories_df, num_rows="dynamic", key="stories_editor"
    )

    st.markdown("**Open questions for the client**")
    for q in st.session_state.open_questions:
        st.markdown(f"- {q}")

    clarifications = st.text_area(
        "Client answers (type what the client told you; leave empty if unknown)",
        value=st.session_state.clarifications,
        height=120,
    )

    if st.button("Approve and generate acceptance criteria", type="primary"):
        stories = df_to_stories(edited_stories)
        if not stories:
            st.warning("Keep at least one user story.")
        else:
            with st.spinner("Agent 2 (Acceptance Criteria Writer) is working..."):
                try:
                    criteria = criteria_writer(stories, clarifications.strip())
                except Exception as e:
                    st.error(f"Agent 2 failed: {e}")
                    st.stop()
            st.session_state.stories = stories
            st.session_state.clarifications = clarifications.strip()
            st.session_state.criteria_df = pd.DataFrame(
                [{"story_id": it.story_id, "criterion": c} for it in criteria.items for c in it.criteria]
            )
            go_to("criteria")

# ---------------------- Stage 3: CHECKPOINT 2 -> Agent 3 ----------------------
elif stage == "criteria":
    st.subheader("👤 Checkpoint 2: Review acceptance criteria")
    st.caption("Fix wrong criteria, delete invented ones, add anything the AI missed.")
    edited_criteria = st.data_editor(
        st.session_state.criteria_df, num_rows="dynamic", key="criteria_editor"
    )

    left, right = st.columns(2)
    if left.button("Approve and generate test cases", type="primary"):
        criteria = df_to_criteria(edited_criteria)
        if not criteria.items:
            st.warning("Keep at least one acceptance criterion.")
        else:
            with st.spinner("Agent 3 (Test Case Generator) is working..."):
                try:
                    tests = test_case_generator(st.session_state.stories, criteria)
                except Exception as e:
                    st.error(f"Agent 3 failed: {e}")
                    st.stop()
            st.session_state.tests_df = pd.DataFrame(
                [
                    {
                        "id": t.id,
                        "story_id": t.story_id,
                        "type": t.type,
                        "title": t.title,
                        "steps": "\n".join(f"{n}. {s}" for n, s in enumerate(t.steps, 1)),
                        "expected_result": t.expected_result,
                    }
                    for t in tests.test_cases
                ]
            )
            go_to("tests")
    if right.button("Back to user stories"):
        st.session_state.stories_df = pd.DataFrame([s.model_dump() for s in st.session_state.stories])
        go_to("stories")

# ---------------------- Stage 4: results ----------------------
else:
    st.subheader("✅ Test cases")
    tests_df = st.session_state.tests_df
    c1, c2, c3 = st.columns(3)
    c1.metric("User stories", len(st.session_state.stories))
    c2.metric("Test cases", len(tests_df))
    c3.metric("Negative + Edge cases", int(tests_df["type"].isin(["Negative", "Edge"]).sum()))

    st.dataframe(tests_df)
    st.download_button(
        "Download CSV (opens in Excel)",
        data=tests_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="test_cases.csv",
        mime="text/csv",
    )
