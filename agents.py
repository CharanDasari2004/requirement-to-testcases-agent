"""
Day 2: three agents in a chain.

Agent 1 - Requirement Analyst : requirement  -> user stories + open questions
Agent 2 - Criteria Writer     : user stories -> acceptance criteria (Given/When/Then)
Agent 3 - Test Case Generator : stories + criteria -> test cases

Each agent = one function + one system prompt + one fixed output shape.
The output of one agent becomes the input of the next.
"""

import json
import os
import time
from typing import List

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(api_version="v1beta"),
)


# ======================= Output shapes (Pydantic) =======================
class UserStory(BaseModel):
    id: str          # "US-1"
    story: str       # "As a <user>, I want <goal> so that <benefit>."
    priority: str    # High / Medium / Low


class AnalystOutput(BaseModel):
    user_stories: List[UserStory]
    open_questions: List[str]


class StoryCriteria(BaseModel):
    story_id: str            # links back to a user story, e.g. "US-1"
    criteria: List[str]      # each one: "Given ... When ... Then ..."


class CriteriaOutput(BaseModel):
    items: List[StoryCriteria]


class TestCase(BaseModel):
    id: str                  # "TC-1"
    story_id: str            # which user story this tests
    title: str
    type: str                # Positive / Negative / Edge
    steps: List[str]
    expected_result: str


class TestCaseOutput(BaseModel):
    test_cases: List[TestCase]


# ======================= Shared helper =======================
def _call_llm(system_prompt: str, content: str, schema):
    """Send one request to Gemini. Retries if Google is busy (503/429/500)."""
    for attempt in range(1, 5):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=content,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0.2,  # low = consistent, less creative
                ),
            )
            if response.parsed is None:
                raise RuntimeError(
                    f"Model did not return valid structured output. Raw text:\n{response.text}"
                )
            return response.parsed
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or attempt == 4:
                raise
            wait = 5 * attempt
            print(f"  Model busy (attempt {attempt}/4). Retrying in {wait}s...")
            time.sleep(wait)


# ======================= Agent 1: Requirement Analyst =======================
ANALYST_PROMPT = """You are a Requirement Analyst working with a client.

Given a client's requirement, do two things:
1. Break it into clear user stories in the format:
   "As a <user type>, I want <goal> so that <benefit>."
   Give each story an id (US-1, US-2, ...) and a priority (High/Medium/Low).
2. List open questions: important details the client has NOT specified
   (missing rules, edge cases, constraints, user roles, security needs).

Rules:
- Only use what the requirement says or clearly implies. Do not invent features.
- Keep each story small and testable.
- Open questions must be specific, not generic.
"""


def requirement_analyst(requirement: str) -> AnalystOutput:
    return _call_llm(ANALYST_PROMPT, requirement, AnalystOutput)


# ======================= Agent 2: Acceptance Criteria Writer =======================
CRITERIA_PROMPT = """You are a QA-minded Business Analyst.

For EACH user story you are given, write acceptance criteria in Given/When/Then format.
Example: "Given a registered user, When they submit a valid email on the reset page,
Then a reset link is sent to that email."

Rules:
- Write 2 to 4 criteria per story.
- Every criterion must be specific and verifiable (a tester can say pass or fail).
- Cover the happy path and at least one failure/edge condition per story.
- Use the same story_id as the input (US-1, US-2, ...).
- If clarifications from the client are provided, follow them. If a detail is still
  unknown, do NOT invent exact numbers; keep the criterion generic.
"""


def criteria_writer(stories: List[UserStory], clarifications: str = "") -> CriteriaOutput:
    payload = {
        "user_stories": [s.model_dump() for s in stories],
        "client_clarifications": clarifications or "None provided",
    }
    return _call_llm(CRITERIA_PROMPT, json.dumps(payload, indent=2), CriteriaOutput)


# ======================= Agent 3: Test Case Generator =======================
TESTCASE_PROMPT = """You are a Test Engineer.

You are given user stories and their acceptance criteria. Write test cases.

Rules:
- Every acceptance criterion must be covered by at least one test case.
- Include all three types across the set: Positive, Negative, and Edge.
- Each test case has: id (TC-1, TC-2, ...), story_id, title, type, steps (short list),
  and expected_result.
- Steps must be concrete actions a tester can follow.
- Do not invent features that are not in the stories or criteria.
"""


def test_case_generator(stories: List[UserStory], criteria: CriteriaOutput) -> TestCaseOutput:
    payload = {
        "user_stories": [s.model_dump() for s in stories],
        "acceptance_criteria": criteria.model_dump(),
    }
    return _call_llm(TESTCASE_PROMPT, json.dumps(payload, indent=2), TestCaseOutput)