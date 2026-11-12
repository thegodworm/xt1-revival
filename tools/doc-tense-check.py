#!/usr/bin/env python3
"""doc-tense-check — find predictions written in the indicative.

Why: `F066` records a sentence in `F052` that read like an observation — "the version screen
still offers `NEW 5.54` from the card" — while sitting one line below the word *Predictions:*.
A text search cannot see that context, so it quotes the sentence as evidence, and the datum gets
manufactured. The rule adopted there is that predictions use *would* and observations use the past
tense; this tool enforces it so the rule does not depend on memory.

One detector, deliberately narrow: a paragraph that labels itself hypothetical (`Predictions:`,
`Two readings`, `Ranked explanations`, `possible outcomes`, `would imply`) must not contain a
third-person present-tense claim about a run's behaviour, unless that clause is conditional.

Units and exclusions that were each found by a false positive:

  * A BULLET is its own paragraph. Joining a whole list let a marker in one bullet condemn an
    observation in another (`F052` §8).
  * A BLOCKQUOTE (`>`) is skipped. Findings quote the body's own text and, in two places, quote
    this very bad sentence as an example — a quotation is not the author's claim.
  * A `rung + present-tense verb` detector was built and RETIRED: all four of its hits were honest
    observations of a present state ("the version screen still offers `5.53`", "the camera reports
    5.52"). It could not distinguish an observation from a prediction, which is the whole problem.

Exit 1 if anything is flagged, so it can be a standing check.
`--self-test` is mandatory: it carries the known-bad sentence from `F052`, two known-good rewrites,
and an observed present-tense state that must NOT fire.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

# Verbs that describe what a body does. `offers` and `shows` belong here: the sentence that
# started all this used `offers`, and an earlier version of this list omitted it, so the tool
# passed the real case while its self-test used a rewritten one. Caught by running the checker
# against the historical revision instead of only against its own fixture.
VERB = r"refuses|accepts|rejects|boots|displays|resets|forgets|fails|errors|offers|shows"
# Body nouns only. Bare `it`/`they` are excluded: "§6 shows the blockade can clear" is a citation,
# not a claim about the camera, and it was the only false positive this list ever produced.
SUBJECT = r"body|camera|screen|updater|firmware|image|container|card|lcd|viewfinder"
HYPOTHETICAL = re.compile(
    r"(?i)\bpredictions?:|\btwo readings\b|\branked explanations\b|\bpossible outcomes\b|"
    r"\bwould imply\b|\bwhat each .{0,40}(?:changes|would mean)\b"
)
# `no` is NOT a conditional marker: "no completion message, and the screen still offers NEW" is
# precisely the sentence that must be caught, and its first clause contains "no". The first run of
# this tool passed it for that reason; the self-test is what found it.
CONDITIONAL = re.compile(
    r"(?i)\bwould\b|\bwill\b|\bshould\b|\bnever\b|\bcannot\b|\bif\b|\bwhen\b|\bunless\b|"
    r"\bcould\b|\bmight\b|→|⇒"
)
BULLET = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
# A markdown table row is a discrete entry for the same reason a bullet is: a marker in one row
# must not condemn a quotation in another. Found by the checker flagging this project's own
# write-up of the sweep, which lists `Predictions:` in one row and a quoted example in the next.
TABLE_ROW = re.compile(r"^\s*\|")


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def paragraphs(lines: list[str]) -> list[tuple[int, list[str]]]:
    """Blank line, a new bullet, or a blockquote boundary starts a unit."""
    out: list[tuple[int, list[str]]] = []
    start, buf, quoted = 1, [], False
    for n, ln in enumerate(lines, 1):
        is_q = ln.lstrip().startswith(">")
        if not ln.strip():
            if buf:
                out.append((start, buf))
            buf, quoted = [], False
            continue
        if buf and (BULLET.match(ln) or TABLE_ROW.match(ln) or is_q != quoted):
            out.append((start, buf))
            buf = []
        if not buf:
            start, quoted = n, is_q
        buf.append(ln)
    if buf:
        out.append((start, buf))
    return out


def scan(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for start, buf in paragraphs(text.splitlines()):
        if buf[0].lstrip().startswith(">"):
            continue  # a quotation is not a claim
        body = " ".join(buf)
        if not HYPOTHETICAL.search(body):
            continue
        for s in sentences(body):
            if not re.search(VERB, s, re.I) or not re.search(SUBJECT, s, re.I):
                continue
            if CONDITIONAL.search(s):
                continue
            out.append((start, s.strip()))
    return out


def self_test() -> int:
    cases = [
        # Verbatim from F052 at f39653f, the sentence that was nearly quoted as evidence.
        ("known-bad", "Predictions: **no** clock/language reset, **no** completion message, and the\n"
                      "version screen still offers `NEW 5.54` from the card.\n", 1),
        ("would-rewrite", "Predictions: no clock/language reset, and the version screen would still\n"
                          "offer `NEW 5.54` from the card.\n", 0),
        ("past-tense", "The image was refused in seconds, and the version screen still offered\n"
                       "`NEW 5.57` afterwards.\n", 0),
        ("observed-state", "The version screen still offers `5.53`, which requires the file to be\n"
                           "there.\n", 0),
        ("quoted-example", "> the version screen still refuses `NEW 5.54` from the card\n", 0),
        ("bullet-isolation", "- Predictions: nothing is written.\n- The body boots normally.\n", 0),
    ]
    fails = 0
    for name, text, want in cases:
        got = len(scan(text))
        ok = got == want
        print(f"  self-test {name:16s} want {want} got {got}  {'PASS' if ok else 'FAIL'}")
        fails += 0 if ok else 1
    return fails


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    if a.self_test:
        fails = self_test()
        print(f"self-test: {'PASS' if fails == 0 else 'FAIL'}")
        return 1 if fails else 0

    files: list[str] = []
    for p in a.paths or ["docs/findings"]:
        if os.path.isdir(p):
            files.extend(sorted(glob.glob(os.path.join(p, "*.md"))))
        else:
            files.append(p)

    total = 0
    for f in files:
        try:
            text = open(f, encoding="utf-8").read()
        except OSError as e:
            print(f"{f}: {e}", file=sys.stderr)
            continue
        for line, excerpt in scan(text):
            total += 1
            print(f"{f}:{line}: {excerpt[:150]}")
    print(f"\n{total} claim(s) written in the indicative inside hypothetical prose" if total
          else "\nno indicative claims inside hypothetical prose")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
