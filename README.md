# Requirement → Test Cases Agent

A multi-agent workflow that turns a vague client requirement into **user stories, acceptance criteria and test cases**, with a **human approval checkpoint** between every AI step.

Built as a Forward Deployed Engineer style project: understand a messy client request, ask the right questions, use AI agents to do the heavy lifting, and keep a human in charge of the final result.

## The problem

A client says: *"Users should be able to reset their password."*

That is not enough to build or test anything. Before development starts, someone has to:

1. Break it into clear user stories
2. Find what the client has not said (expiry time? password rules? lockout?)
3. Write acceptance criteria
4. Write test cases

Doing this by hand is slow, and details get missed. This project automates the first draft and keeps a person in control of what is accepted.

## How it works

```mermaid
flowchart TD
    A[Client requirement] --> B[Agent 1: Requirement Analyst]
    B --> C[User stories + open questions for the client]
    C --> D{{Human checkpoint 1: edit stories, add client answers}}
    D --> E[Agent 2: Acceptance Criteria Writer]
    E --> F[Given / When / Then criteria]
    F --> G{{Human checkpoint 2: edit or delete criteria}}
    G --> H[Agent 3: Test Case Generator]
    H --> I[Positive / Negative / Edge test cases]
    I --> J[Download as CSV]
```

| Agent | Input | Output |
|---|---|---|
| Requirement Analyst | Raw client requirement | User stories (with priority) and specific open questions |
| Acceptance Criteria Writer | Approved stories + client answers | Given/When/Then criteria linked to each story |
| Test Case Generator | Approved stories + approved criteria | Test cases (Positive, Negative, Edge) linked to stories |

## Screenshots

**Checkpoint 1: review user stories and answer the open questions**

![Checkpoint 1](screenshots/checkpoint1.png)

**Checkpoint 2: review acceptance criteria**

![Checkpoint 2](screenshots/checkpoint2.png)

**Final test cases**

![Test cases](screenshots/test_cases.png)

## Why the human checkpoints matter

In a real run, the AI made two mistakes that a person had to catch:

- **It missed a rule the client gave.** The client said the account locks after 5 failed attempts. The generated criteria did not cover it. At checkpoint 2 the missing criterion was added, and the final test set then included an account lockout test.
- **It invented a rule nobody asked for.** It added "users cannot reuse their previous password" even though neither the requirement nor the client mentioned it. This kind of hallucination is why AI output is reviewed before it moves to the next step.

## Design decisions

- **Plain Python functions, no agent framework.** Each agent is one function, one system prompt and one output schema. Easy to read, easy to debug, easy to explain.
- **Structured output with Pydantic.** The model must answer in a fixed JSON shape, so one agent's output can be fed straight into the next without text parsing.
- **Traceability.** Every criterion and test case carries a `story_id`, so each test can be traced back to a requirement.
- **Low temperature (0.2)** for consistent, repeatable output.
- **Retry with backoff** for temporary API errors (429, 500, 503).
- **Secrets stay out of Git.** The API key lives in `.env`, which is git-ignored; `env.example` shows the format.

## Tech stack

Python, Google Gemini API (`google-genai`), Pydantic, Streamlit, pandas, python-dotenv

## Setup

1. Clone the repo and open the folder
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Create your `.env` file from the example:
   ```
   copy env.example .env        (Windows)
   cp env.example .env          (Mac/Linux)
   ```
4. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey) and paste it into `.env`:
   ```
   GEMINI_API_KEY=your_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```

## Run

**Web UI (recommended):**
```
streamlit run app.py
```

**Command line version:**
```
python main.py
```

## Project structure

```
agents.py          the three agents, their prompts and output schemas
app.py             Streamlit UI with the two human checkpoints
main.py            command line version of the same workflow
requirements.txt   dependencies
env.example        template for the .env file
```

## Roadmap

- [ ] Reviewer agent that compares the output against the client's answers and flags missing or invented items
- [ ] Excel (.xlsx) export with formatting
- [ ] Deploy to Streamlit Community Cloud

## Author

**Dasari Charan**
[LinkedIn](https://www.linkedin.com/in/dasari-charan/) · [GitHub](https://github.com/CharanDasari2004)
