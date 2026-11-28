import os
import sys

from dotenv import load_dotenv

load_dotenv()

if not os.getenv("GEMINI_API_KEY"):
    sys.exit("GEMINI_API_KEY not found. Check your .env file.")

from agents import criteria_writer, requirement_analyst, test_case_generator


def read_requirement() -> str:
    print("Paste the client requirement (press Enter on an empty line to finish):")
    lines = []
    while True:
        line = input()
        if not line.strip():
            break
        lines.append(line)
    return " ".join(lines).strip()


def main():
    requirement = read_requirement()
    if not requirement:
        sys.exit("No requirement entered.")

    # ---------- Agent 1 ----------
    print("\n[Agent 1] Requirement Analyst is working...\n")
    analysis = requirement_analyst(requirement)

    print("=== USER STORIES ===")
    for s in analysis.user_stories:
        print(f"[{s.id}] ({s.priority}) {s.story}")

    print("\n=== OPEN QUESTIONS FOR CLIENT ===")
    for i, q in enumerate(analysis.open_questions, 1):
        print(f"{i}. {q}")

    # ---------- Human checkpoint (simple version; Day 3 makes it a UI) ----------
    print("\n--- HUMAN CHECKPOINT ---")
    print("Answer the open questions above in one line (or press Enter to skip):")
    clarifications = input("> ").strip()
    if input("Continue to Agent 2 and 3? (y/n): ").strip().lower() != "y":
        sys.exit("Stopped by user.")

    # ---------- Agent 2 ----------
    print("\n[Agent 2] Acceptance Criteria Writer is working...\n")
    criteria = criteria_writer(analysis.user_stories, clarifications)

    print("=== ACCEPTANCE CRITERIA ===")
    for item in criteria.items:
        print(f"\n{item.story_id}:")
        for c in item.criteria:
            print(f"  - {c}")

    # ---------- Agent 3 ----------
    print("\n[Agent 3] Test Case Generator is working...\n")
    tests = test_case_generator(analysis.user_stories, criteria)

    print("=== TEST CASES ===")
    for t in tests.test_cases:
        print(f"\n[{t.id}] ({t.type}) {t.title}  -> covers {t.story_id}")
        for n, step in enumerate(t.steps, 1):
            print(f"   {n}. {step}")
        print(f"   Expected: {t.expected_result}")

    print(f"\nDone. {len(analysis.user_stories)} stories, "
          f"{sum(len(i.criteria) for i in criteria.items)} criteria, "
          f"{len(tests.test_cases)} test cases.")


if __name__ == "__main__":
    main()
