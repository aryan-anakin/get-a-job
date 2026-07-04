#!/usr/bin/env python3
"""Mechanical enforcement of writing-rules.md: em-dashes and AI-slop vocabulary.

usage: check_prose.py [--latex] FILE [FILE...]
  --latex  also flag TeX dash ligatures "--" (en-dash) and "---" (em-dash),
           which render as banned dashes; use only a single ASCII hyphen.
           LaTeX comments (after an unescaped "%") are ignored since they
           never render.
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

# In LaTeX source, a run of 2+ ASCII hyphens is a dash ligature ("--" en-dash,
# "---" em-dash), both banned. Only flagged with --latex.
TEX_DASH = re.compile(r"-{2,}")

# A bare "~" before a digit is almost always a mis-transliterated
# "approximately": in LaTeX "~" is a non-breaking space, so the approx marker
# silently vanishes in the PDF. Write "about 40", not "~40". Only with --latex.
TEX_TILDE_NUM = re.compile(r"~(?=\d)")

# Non-ASCII currency glyphs do not render under a stock pdflatex + T1 preamble
# and need a package; write the ASCII name instead (INR, EUR, GBP, JPY). Only
# with --latex.
TEX_CURRENCY = {
    "₹": "rupee glyph (write INR)",
    "€": "euro glyph (write EUR)",
    "£": "pound glyph (write GBP)",
    "¥": "yen glyph (write JPY)",
}
# \textrupee / \rupee are not defined by the template's packages and break the
# build; write the ASCII name instead. Only with --latex.
TEX_UNDEFINED = re.compile(r"\\(?:textrupee|rupee)\b")


def strip_tex_comment(line):
    """Cut a LaTeX line at its comment start. A "%" begins a comment unless it
    is escaped (preceded by an odd number of backslashes, e.g. "25\\%").
    Comments never render, so nothing after the cut can violate a rule."""
    for i, ch in enumerate(line):
        if ch == "%":
            backslashes = 0
            j = i - 1
            while j >= 0 and line[j] == "\\":
                backslashes += 1
                j -= 1
            if backslashes % 2 == 0:
                return line[:i]
    return line


def check_file(path, latex=False):
    violations = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as exc:
        print(f"{path}: unreadable: {exc}", file=sys.stderr)
        return None
    for lineno, line in enumerate(lines, 1):
        # In LaTeX, only the rendered part matters; comments are invisible.
        scan = strip_tex_comment(line) if latex else line
        for char, reason in BANNED_CHARS.items():
            for col, ch in enumerate(scan, 1):
                if ch == char:
                    violations.append((path, lineno, col, reason))
        for pattern, reason in COMPILED:
            for match in pattern.finditer(scan):
                violations.append((path, lineno, match.start() + 1, reason))
        if latex:
            for match in TEX_TILDE_NUM.finditer(scan):
                violations.append((path, lineno, match.start() + 1,
                                   "bare '~' before a number renders as a "
                                   "space, not 'approximately' (write 'about')"))
            for cur_col, cur_ch in enumerate(scan, 1):
                if cur_ch in TEX_CURRENCY:
                    violations.append((path, lineno, cur_col,
                                       TEX_CURRENCY[cur_ch]))
            for match in TEX_UNDEFINED.finditer(scan):
                violations.append((path, lineno, match.start() + 1,
                                   f"undefined macro '{match.group()}' breaks "
                                   "the build (write the ASCII currency name)"))
            for match in TEX_DASH.finditer(scan):
                run = match.group()
                kind = "em-dash" if len(run) >= 3 else "en-dash"
                violations.append((path, lineno, match.start() + 1,
                                   f"TeX {kind} ligature '{run}' (use a single "
                                   "ASCII hyphen)"))
    return violations


def main(argv):
    args = argv[1:]
    latex = False
    if "--latex" in args:
        latex = True
        args = [a for a in args if a != "--latex"]
    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    all_violations = []
    for path in args:
        result = check_file(path, latex=latex)
        if result is None:
            return 2
        all_violations.extend(result)
    for path, lineno, col, reason in sorted(all_violations):
        print(f"{path}:{lineno}:{col}: {reason}")
    return 1 if all_violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
