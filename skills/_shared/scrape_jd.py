#!/usr/bin/env python3
"""Fetch a job posting via Anakin's URL Scraper API. Stdlib only.

usage: scrape_jd.py URL --out DIR [--use-browser] [--country us] [--timeout 240]
writes: DIR/jd.html and DIR/jd.md; prints the absolute path of jd.md as the
        last stdout line
env:    ANAKIN_API_KEY (required)
exit:   0 ok | 2 ANAKIN_API_KEY unset | 3 insufficient credits (402)
        4 scrape job failed or poll timed out | 5 extracted text near-empty
        6 rate-limited past retries | 7 network/HTTP error
"""
import argparse
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from html import unescape
from html.parser import HTMLParser

API_BASE = "https://api.anakin.io/v1"
POLL_INTERVAL = 2.0
MAX_429_RETRIES = 5


class TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer",
            "form", "iframe", "head", "button", "select"}
    BLOCK = {"p", "div", "section", "article", "ul", "ol", "table", "tr",
             "main", "aside", "blockquote"}
    HEADINGS = {"h1": "# ", "h2": "## ", "h3": "### ", "h4": "#### "}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
        elif self.skip_depth == 0:
            if tag in self.HEADINGS:
                self.parts.append("\n\n" + self.HEADINGS[tag])
            elif tag == "li":
                self.parts.append("\n- ")
            elif tag == "br":
                self.parts.append("\n")
            elif tag in self.BLOCK:
                self.parts.append("\n\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip_depth = max(0, self.skip_depth - 1)
        elif self.skip_depth == 0 and (tag in self.BLOCK or tag in self.HEADINGS):
            self.parts.append("\n")

    def handle_data(self, data):
        if self.skip_depth == 0:
            self.parts.append(data)

    def text(self):
        raw = unescape("".join(self.parts))
        lines = [re.sub(r"[ \t]+", " ", line).strip()
                 for line in raw.splitlines()]
        out = "\n".join(lines)
        return re.sub(r"\n{3,}", "\n\n", out).strip()


def html_to_markdown(html):
    parser = TextExtractor()
    parser.feed(html)
    return parser.text()


def request(method, path, api_key, body=None):
    req = urllib.request.Request(
        API_BASE + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"X-API-Key": api_key, "Content-Type": "application/json"},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def submit_with_retry(url, api_key, country, use_browser):
    delay = 2.0
    for attempt in range(MAX_429_RETRIES + 1):
        try:
            return request("POST", "/url-scraper/batch", api_key, {
                "urls": [url],
                "country": country,
                "useBrowser": use_browser,
                "generateJson": False,
            })
        except urllib.error.HTTPError as exc:
            if exc.code == 402:
                print("scrape_jd: insufficient Anakin credits (402)",
                      file=sys.stderr)
                sys.exit(3)
            if exc.code == 429 and attempt < MAX_429_RETRIES:
                wait = delay + random.uniform(0, 1)
                print(f"scrape_jd: rate limited, retrying in {wait:.1f}s",
                      file=sys.stderr)
                time.sleep(wait)
                delay *= 2
                continue
            if exc.code == 429:
                sys.exit(6)
            print(f"scrape_jd: HTTP {exc.code} on submit: "
                  f"{exc.read().decode()[:500]}", file=sys.stderr)
            sys.exit(7)
        except urllib.error.URLError as exc:
            print(f"scrape_jd: network error on submit: {exc}", file=sys.stderr)
            sys.exit(7)


def poll(job_id, api_key, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            job = request("GET", f"/url-scraper/{job_id}", api_key)
        except urllib.error.HTTPError as exc:
            print(f"scrape_jd: HTTP {exc.code} while polling", file=sys.stderr)
            sys.exit(7)
        except urllib.error.URLError as exc:
            print(f"scrape_jd: network error while polling: {exc}",
                  file=sys.stderr)
            sys.exit(7)
        status = job.get("status")
        if status == "completed":
            return job
        if status == "failed":
            print(f"scrape_jd: scrape job failed: "
                  f"{json.dumps(job)[:500]}", file=sys.stderr)
            sys.exit(4)
        time.sleep(POLL_INTERVAL)
    print(f"scrape_jd: poll timed out after {timeout}s", file=sys.stderr)
    sys.exit(4)


def scrape(url, api_key, country, use_browser, timeout):
    submitted = submit_with_retry(url, api_key, country, use_browser)
    job_id = submitted.get("jobId") or submitted.get("id")
    if not job_id:
        print(f"scrape_jd: no jobId in submit response: "
              f"{json.dumps(submitted)[:500]}", file=sys.stderr)
        sys.exit(7)
    job = poll(job_id, api_key, timeout)
    results = job.get("results") or []
    if not results or not results[0].get("html"):
        print(f"scrape_jd: completed job has no html result: "
              f"{json.dumps(job)[:500]}", file=sys.stderr)
        sys.exit(4)
    return results[0]["html"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--out", required=True)
    parser.add_argument("--use-browser", action="store_true")
    parser.add_argument("--country", default="us")
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()

    api_key = os.environ.get("ANAKIN_API_KEY", "").strip()
    if not api_key:
        print("scrape_jd: ANAKIN_API_KEY is not set", file=sys.stderr)
        return 2

    html = scrape(args.url, api_key, args.country, args.use_browser,
                  args.timeout)
    text = html_to_markdown(html)

    # JS-rendered boards (Greenhouse, Lever, Workday) often return a shell
    # page without a browser; escalate once automatically.
    if len(text) < 500 and not args.use_browser:
        print("scrape_jd: thin result, retrying with a browser render",
              file=sys.stderr)
        html = scrape(args.url, api_key, args.country, True, args.timeout)
        text = html_to_markdown(html)

    if len(text) < 200:
        print("scrape_jd: extracted text is near-empty; the page may be "
              "bot-blocked. Paste the posting text instead.", file=sys.stderr)
        return 5

    os.makedirs(args.out, exist_ok=True)
    html_path = os.path.join(os.path.abspath(args.out), "jd.html")
    md_path = os.path.join(os.path.abspath(args.out), "jd.md")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(f"<!-- source: {args.url} -->\n\n" + text + "\n")
    print(md_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
