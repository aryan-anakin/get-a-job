#!/usr/bin/env python3
"""Single choke point for every model call made by the job-agent skills.

Shells out to the locally installed Claude Code CLI pinned to Opus 4.8, so the
skills behave identically whether the orchestrating harness is Claude Code or
Codex. Stdlib only.

usage: ask_opus.py [--prompt-file PATH] [--schema-file PATH] [--max-seconds N]
  prompt is read from --prompt-file, else stdin
  stdout: model text; with --schema-file, a single validated JSON object
  exit:   0 ok | 1 claude CLI error | 2 claude binary not found
          7 timeout | 8 invalid JSON after one retry

env: JOB_AGENT_MODEL      model override, exists only for cheap test runs
     JOB_AGENT_CLAUDE_BIN explicit path to the claude binary
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

DEFAULT_MODEL = "claude-opus-4-8"
WORKDIR = os.path.expanduser("~/.job-agent")
TRANSPORT_RETRY_DELAYS = [2, 5, 10]
TRANSIENT_MARKERS = ("api error", "connection", "overloaded", "timed out",
                     "econnreset", "socket", "500", "502", "503", "529")

JSON_RETRY_SUFFIX = (
    "\n\nYour previous output was not valid JSON matching the schema. "
    "Output only the JSON object, nothing else."
)


def find_claude():
    candidates = [
        os.environ.get("JOB_AGENT_CLAUDE_BIN"),
        shutil.which("claude"),
        os.path.expanduser("~/.local/bin/claude"),
    ]
    for cand in candidates:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def scrubbed_env():
    # The nested CLI must not think it is a child of this session. Keep
    # CLAUDE_CONFIG_DIR (auth lookup) but drop session markers.
    env = {}
    for key, value in os.environ.items():
        if key == "CLAUDECODE" or key == "CLAUDE_EFFORT" or key.startswith("CLAUDE_CODE_"):
            continue
        env[key] = value
    return env


def extract_json(text):
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(text[i:])
                return obj
            except ValueError:
                continue
    return None


def run_claude(binary, prompt, schema_json, timeout):
    cmd = [
        binary,
        "--model", os.environ.get("JOB_AGENT_MODEL", DEFAULT_MODEL),
        "-p",
        "--output-format", "json",
        "--no-session-persistence",
        "--disable-slash-commands",
        "--tools", "",
        "--setting-sources", "",
    ]
    if schema_json:
        cmd += ["--json-schema", schema_json]
    os.makedirs(WORKDIR, exist_ok=True)
    return subprocess.run(
        cmd,
        input=prompt,
        capture_output=True,
        text=True,
        env=scrubbed_env(),
        cwd=WORKDIR,
        timeout=timeout,
    )


def result_text(proc):
    """Parse the --output-format json envelope; return (text, structured, err)."""
    if proc.returncode != 0:
        return None, None, (proc.stderr or proc.stdout or "").strip()[:2000]
    try:
        envelope = json.loads(proc.stdout)
    except ValueError:
        return None, None, "claude CLI did not emit a JSON envelope: " + proc.stdout[:500]
    if envelope.get("is_error"):
        return None, None, "claude CLI error envelope: " + json.dumps(envelope)[:2000]
    return envelope.get("result", ""), envelope.get("structured_output"), None


def call_with_retry(binary, prompt, schema_json, timeout):
    """Run the CLI, retrying transient transport failures with backoff."""
    last_err = "unknown error"
    for i in range(len(TRANSPORT_RETRY_DELAYS) + 1):
        if i:
            delay = TRANSPORT_RETRY_DELAYS[i - 1]
            print(f"ask_opus: transient error, retrying in {delay}s: "
                  f"{last_err[:200]}", file=sys.stderr)
            time.sleep(delay)
        proc = run_claude(binary, prompt, schema_json, timeout)
        text, structured, err = result_text(proc)
        if err is None:
            return text, structured, None
        last_err = err
        if not any(marker in err.lower() for marker in TRANSIENT_MARKERS):
            return None, None, err
    return None, None, last_err


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt-file")
    parser.add_argument("--schema-file")
    parser.add_argument("--max-seconds", type=int, default=240)
    args = parser.parse_args()

    if args.prompt_file:
        with open(args.prompt_file, encoding="utf-8") as f:
            prompt = f.read()
    else:
        prompt = sys.stdin.read()
    if not prompt.strip():
        print("ask_opus: empty prompt", file=sys.stderr)
        return 1

    schema_json = None
    if args.schema_file:
        with open(args.schema_file, encoding="utf-8") as f:
            schema_json = json.dumps(json.load(f))  # normalize/validate

    binary = find_claude()
    if not binary:
        print("ask_opus: claude CLI not found (set JOB_AGENT_CLAUDE_BIN)", file=sys.stderr)
        return 2

    attempt_prompt = prompt
    for attempt in (1, 2):
        try:
            text, structured, err = call_with_retry(
                binary, attempt_prompt, schema_json, args.max_seconds)
        except subprocess.TimeoutExpired:
            print(f"ask_opus: timed out after {args.max_seconds}s", file=sys.stderr)
            return 7
        if err is not None:
            print("ask_opus: " + err, file=sys.stderr)
            return 1
        if not schema_json:
            print(text)
            return 0
        obj = structured if structured is not None else extract_json(text or "")
        if obj is not None:
            print(json.dumps(obj, ensure_ascii=False))
            return 0
        if attempt == 1:
            attempt_prompt = prompt + JSON_RETRY_SUFFIX

    print("ask_opus: model output was not valid JSON after retry", file=sys.stderr)
    return 8


if __name__ == "__main__":
    sys.exit(main())
