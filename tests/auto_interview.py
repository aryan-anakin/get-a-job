#!/usr/bin/env python3
"""Persona-driven automated interview test. No human input.

Loops interview_turn.py against answers generated from a persona fixture.
Interviewer questions run on the real default model (Opus 4.8) unless
JOB_AGENT_MODEL is set; persona ANSWERS always run on a cheap model.

usage: auto_interview.py [--state PATH] [--max-questions 35] [--stop-after N]
       --stop-after N answers N questions then exits 0 mid-interview
       (used by the resumability test; run again without it to continue)

exit: 0 pass | 1 fail
"""
import argparse
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
INTERVIEW_TURN = os.path.join(REPO, "skills", "career-setup", "scripts",
                              "interview_turn.py")
ASK_OPUS = os.path.join(REPO, "skills", "_shared", "ask_opus.py")
PERSONA = os.path.join(REPO, "fixtures", "persona-priya.md")
ANSWER_MODEL = os.environ.get("PERSONA_MODEL", "claude-haiku-4-5-20251001")


def run_turn(state_path, extra=None, answer=None):
    cmd = [sys.executable, INTERVIEW_TURN, "--state", state_path]
    if answer is not None:
        cmd += ["--answer", answer]
    cmd += extra or []
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"FAIL: interview_turn exited {proc.returncode}: {proc.stderr}")
        sys.exit(1)
    return json.loads(proc.stdout)


def persona_answer(question):
    with open(PERSONA, encoding="utf-8") as f:
        persona = f.read()
    prompt = (persona + "\n\nInterviewer asks:\n" + question +
              "\n\nReply as Priya, nothing but her answer.")
    env = dict(os.environ, JOB_AGENT_MODEL=ANSWER_MODEL)
    proc = subprocess.run([sys.executable, ASK_OPUS], input=prompt,
                          capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        print(f"FAIL: persona answer call exited {proc.returncode}: "
              f"{proc.stderr}")
        sys.exit(1)
    return proc.stdout.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state",
                        default=os.path.expanduser(
                            "~/.job-agent/interview/state-test.json"))
    parser.add_argument("--max-questions", type=int, default=35)
    parser.add_argument("--stop-after", type=int)
    args = parser.parse_args()

    result = run_turn(args.state)
    answered = 0
    while result["action"] == "ask":
        print(f"\nQ{result['question_count']} ({result['topic']}): "
              f"{result['question']}")
        answer = persona_answer(result["question"])
        print(f"A: {answer}")
        answered += 1
        if args.stop_after and answered >= args.stop_after:
            print(f"\nSTOPPED after {answered} answers (as requested); "
                  f"state saved at {args.state}")
            # Feed the pending answer so the state has no dangling question.
            run_turn(args.state, answer=answer)
            return 0
        result = run_turn(args.state, answer=answer)
        if result["question_count"] > args.max_questions:
            print(f"FAIL: exceeded {args.max_questions} questions")
            return 1

    print(f"\nCOMPLETE after {result['question_count']} questions")
    print(f"coverage: {json.dumps(result['coverage'])}")
    missing = [t for t, v in result["coverage"].items() if v == "missing"]
    if missing:
        print(f"FAIL: topics still missing: {missing}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
