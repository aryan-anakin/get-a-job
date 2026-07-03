#!/usr/bin/env python3
"""Mechanical enforcement of writing-rules.md: em-dashes and AI-slop vocabulary.

usage: check_prose.py FILE [FILE...]
stdout: one "path:line:col: reason" per violation
exit:   0 clean | 1 violations found | 2 file unreadable
"""
import re
import sys

BANNED_CHARS = {
    "—": "em-dash (use a comma, colon, or new sentence)",
    "–": "en-dash (use an ASCII hyphen)",
    "―": "horizontal bar (use a comma, colon, or new sentence)",
}

# Word-boundary, case-insensitive; inflections covered explicitly.
BANNED_PATTERNS = [
    (r"spearhead(?:ed|ing|s)?", "banned word: spearhead*"),
    (r"leverag(?:e|ed|es|ing)", "banned word: leverage*"),
    (r"passionate", "banned word: passionate"),
    (r"delv(?:e|ed|es|ing)", "banned word: delve*"),
    (r"utiliz(?:e|ed|es|ing|ation)", "banned word: utilize*"),
    (r"honed", "banned word: honed"),
    (r"robust", "banned word: robust"),
    (r"seamless(?:ly)?", "banned word: seamless*"),
    (r"cutting-edge", "banned phrase: cutting-edge"),
    (r"synerg(?:y|ies|istic)", "banned word: synergy*"),
    (r"dynamic", "banned word: dynamic"),
    (r"results-driven", "banned phrase: results-driven"),
    (r"detail-oriented", "banned phrase: detail-oriented"),
    (r"self-starter", "banned phrase: self-starter"),
    (r"fast-paced", "banned phrase: fast-paced"),
    (r"responsible\s+for", "banned phrase: responsible for"),
    (r"proven\s+track\s+record", "banned phrase: proven track record"),
    (r"think(?:ing)?\s+outside\s+the\s+box", "banned phrase: think outside the box"),
    (r"wore\s+many\s+hats", "banned phrase: wore many hats"),
]
COMPILED = [(re.compile(r"\b" + pat + r"\b", re.IGNORECASE), reason)
            for pat, reason in BANNED_PATTERNS]


def check_file(path):
    violations = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as exc:
        print(f"{path}: unreadable: {exc}", file=sys.stderr)
        return None
    for lineno, line in enumerate(lines, 1):
        for char, reason in BANNED_CHARS.items():
            for col, ch in enumerate(line, 1):
                if ch == char:
                    violations.append((path, lineno, col, reason))
        for pattern, reason in COMPILED:
            for match in pattern.finditer(line):
                violations.append((path, lineno, match.start() + 1, reason))
    return violations


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    all_violations = []
    for path in argv[1:]:
        result = check_file(path)
        if result is None:
            return 2
        all_violations.extend(result)
    for path, lineno, col, reason in sorted(all_violations):
        print(f"{path}:{lineno}:{col}: {reason}")
    return 1 if all_violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
