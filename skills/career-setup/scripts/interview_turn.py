#!/usr/bin/env python3
"""One turn of the adaptive career interview. Owns the state file.

The orchestrating harness (Claude Code or Codex) is a dumb relay: it runs this
script, shows the emitted question to the user as a plain message, then runs it
again with --answer. All question generation happens in Opus 4.8 via
../_shared/ask_opus.py.

usage: interview_turn.py [--state PATH]
                         [--answer TEXT | --answer-file PATH]
                         [--seed-file PATH]
                         [--finish-early] [--restart]
stdout: one JSON object:
  {"action": "ask"|"complete", "question": str, "topic": str,
   "question_count": int, "progress": str, "coverage": {...}}
exit: 0 ok | 1 state/usage error | otherwise ask_opus's exit code
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
SHARED_DIR = os.path.join(os.path.dirname(SKILL_DIR), "_shared")
ASK_OPUS = os.path.join(SHARED_DIR, "ask_opus.py")
GUIDE_PATH = os.path.join(SKILL_DIR, "references", "interview-guide.md")

DEFAULT_STATE = os.path.expanduser("~/.job-agent/interview/state.json")
TOPICS = ["identity", "targets", "experience", "projects", "skills",
          "education", "metrics", "constraints", "voice"]
HARD_CAP = 35

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["ask", "complete"]},
        "question": {"type": "string"},
        "topic": {"type": "string", "enum": TOPICS},
        "coverage": {
            "type": "object",
            "properties": {t: {"type": "string",
                               "enum": ["done", "partial", "missing"]}
                           for t in TOPICS},
            "required": TOPICS,
            "additionalProperties": False,
        },
    },
    "required": ["action", "coverage"],
}


def load_state(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_state(path, state):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def archive_state(path):
    n = 1
    while os.path.exists(f"{path}.bak-{n}"):
        n += 1
    os.replace(path, f"{path}.bak-{n}")
    return f"{path}.bak-{n}"


def new_state():
    return {"version": 1, "status": "in_progress", "question_count": 0,
            "finish_early": False, "seed": None, "transcript": [],
            "coverage": {t: "missing" for t in TOPICS}}


def progress_line(state):
    done = sum(1 for t in TOPICS if state["coverage"].get(t) == "done")
    return f"{done}/{len(TOPICS)} topics covered, {state['question_count']} questions asked"


def build_prompt(state):
    with open(GUIDE_PATH, encoding="utf-8") as f:
        guide = f.read()
    lines = [
        "You are conducting a career deep-dive interview to build a complete",
        "professional profile and master resume for the person answering.",
        "Follow the guide below exactly.",
        "",
        "<interview_guide>", guide, "</interview_guide>",
        "",
        "<seed_documents>",
        state["seed"] or "(none provided)",
        "</seed_documents>",
        "",
        "<transcript>",
    ]
    for i, turn in enumerate(state["transcript"], 1):
        lines.append(f"Q{i} ({turn.get('topic', '?')}): {turn['q']}")
        lines.append(f"A{i}: {turn.get('a', '(not yet answered)')}")
    lines += [
        "</transcript>",
        "",
        f"Questions asked so far: {state['question_count']} (hard cap {HARD_CAP}).",
    ]
    if state.get("finish_early"):
        lines.append("The person asked to wrap up: at most 2 more questions "
                     "targeting the most damaging gaps, then complete.")
    lines += [
        "",
        "Decide: either ask ONE next question (action=\"ask\", with question",
        "and topic fields) or declare the interview complete",
        "(action=\"complete\") per the guide's completion rules. Always report",
        "coverage for all nine topics.",
        "The question field is shown verbatim to the person, so write it",
        "conversationally and reference their earlier answers where helpful.",
        "Output exactly one JSON object matching the schema.",
    ]
    return "\n".join(lines)


def call_opus(prompt):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as f:
        json.dump(RESPONSE_SCHEMA, f)
        schema_path = f.name
    try:
        proc = subprocess.run(
            [sys.executable, ASK_OPUS, "--schema-file", schema_path],
            input=prompt, capture_output=True, text=True)
    finally:
        os.unlink(schema_path)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit(proc.returncode)
    return json.loads(proc.stdout)


def emit(state, action, question="", topic=""):
    print(json.dumps({
        "action": action,
        "question": question,
        "topic": topic,
        "question_count": state["question_count"],
        "progress": progress_line(state),
        "coverage": state["coverage"],
    }, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default=DEFAULT_STATE)
    parser.add_argument("--answer")
    parser.add_argument("--answer-file")
    parser.add_argument("--seed-file")
    parser.add_argument("--finish-early", action="store_true")
    parser.add_argument("--restart", action="store_true")
    args = parser.parse_args()

    if args.restart and os.path.exists(args.state):
        backup = archive_state(args.state)
        print(f"interview_turn: previous interview archived to {backup}",
              file=sys.stderr)

    state = load_state(args.state) or new_state()

    if state["status"] == "complete":
        emit(state, "complete")
        return 0

    if args.seed_file:
        with open(args.seed_file, encoding="utf-8") as f:
            state["seed"] = f.read()

    if args.finish_early:
        state["finish_early"] = True

    answer = args.answer
    if args.answer_file:
        with open(args.answer_file, encoding="utf-8") as f:
            answer = f.read()

    pending = state["transcript"] and "a" not in state["transcript"][-1]
    if answer is not None:
        if not pending:
            print("interview_turn: got --answer but no question is pending",
                  file=sys.stderr)
            return 1
        state["transcript"][-1]["a"] = answer.strip()
    elif pending and not args.finish_early:
        # Idempotent re-run: re-emit the question we are still waiting on.
        emit(state, "ask", state["transcript"][-1]["q"],
             state["transcript"][-1].get("topic", ""))
        return 0

    if state["question_count"] >= HARD_CAP:
        state["status"] = "complete"
        save_state(args.state, state)
        emit(state, "complete")
        return 0

    response = call_opus(build_prompt(state))
    if isinstance(response.get("coverage"), dict):
        state["coverage"] = response["coverage"]

    if response.get("action") == "ask" and response.get("question", "").strip():
        state["transcript"].append({
            "q": response["question"].strip(),
            "topic": response.get("topic", ""),
        })
        state["question_count"] += 1
        save_state(args.state, state)
        emit(state, "ask", response["question"].strip(),
             response.get("topic", ""))
    else:
        state["status"] = "complete"
        save_state(args.state, state)
        emit(state, "complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
