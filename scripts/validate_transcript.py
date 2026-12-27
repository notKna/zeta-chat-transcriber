#!/usr/bin/env python3
"""Validate Zeta-formatted transcript text before generating the HTML viewer.

Checks:
- No full-width '@', ':', or '*' characters at speaker prefixes or markers
  ('＠', '：', '＊').
- Every '@name:' or '@:' line has exactly one half-width space after ':'.
- Every paragraph has an even number of half-width '*' characters.
- No unexpected metadata headers/footers (titles, markdown headings, timestamps).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

FULLWIDTH_PREFIX_RE = re.compile(r"^[＠]|^@[^:\n]*：")
PREFIX_RE = re.compile(r"^@([^:\n]*):")
METADATA_HEADING_RE = re.compile(r"^#{1,6}\s+\S+")
METADATA_LABEL_RE = re.compile(
    r"^(タイトル|Title|作成日時|日時|Date|Generated|文字起こし|Transcript|フッター|Footer)\s*[:：]",
    re.IGNORECASE,
)


def validate_transcript(text: str) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for the given Zeta-formatted transcript."""
    errors: list[str] = []
    warnings: list[str] = []

    if not text.strip():
        errors.append("Transcript is empty.")
        return errors, warnings

    # Check line-level rules first.
    lines = text.splitlines()
    for lineno, line in enumerate(lines, start=1):
        if "＊" in line:
            errors.append(f"Line {lineno}: full-width asterisk '＊' found: {line}")

        if FULLWIDTH_PREFIX_RE.match(line):
            errors.append(f"Line {lineno}: full-width '＠' or '：' in speaker prefix: {line}")
            continue

        if line.startswith("@"):
            m = PREFIX_RE.match(line)
            if not m:
                errors.append(f"Line {lineno}: '@' line is missing ':' separator: {line}")
                continue
            rest = line[m.end() :]
            if not rest:
                errors.append(f"Line {lineno}: missing text after '@{m.group(1)}:': {line}")
            elif not rest.startswith(" "):
                errors.append(
                    f"Line {lineno}: missing half-width space after '@{m.group(1)}:': {line}"
                )
            elif rest.startswith("  "):
                errors.append(
                    f"Line {lineno}: multiple spaces after '@{m.group(1)}:' (expected 1): {line}"
                )

        if METADATA_HEADING_RE.match(line):
            warnings.append(f"Line {lineno}: markdown heading looks like metadata: {line}")
        elif METADATA_LABEL_RE.match(line):
            warnings.append(f"Line {lineno}: line looks like metadata header/footer: {line}")

    # Check paragraph-level asterisk balance (paragraphs separated by blank lines).
    para_lines: list[str] = []
    para_start = 1

    def flush_paragraph(start_line: int, buf: list[str]) -> None:
        if not buf:
            return
        body = "\n".join(buf)
        star_count = body.count("*")
        if star_count % 2 != 0:
            preview = buf[0] if len(buf[0]) <= 60 else buf[0][:57] + "..."
            errors.append(
                f"Paragraph starting at line {start_line}: odd number of '*' ({star_count}): {preview}"
            )
        if len(buf) > 1:
            warnings.append(
                f"Paragraph starting at line {start_line}: contains {len(buf)} consecutive lines "
                "(check whether wrapped lines should be joined or separated by a blank line)."
            )

    for lineno, line in enumerate(lines, start=1):
        if line.strip() == "":
            flush_paragraph(para_start, para_lines)
            para_lines = []
            para_start = lineno + 1
        else:
            if not para_lines:
                para_start = lineno
            para_lines.append(line)
    flush_paragraph(para_start, para_lines)

    return errors, warnings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate a Zeta-formatted transcript file."
    )
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        default=Path("./work/transcript.txt"),
        help="Path to transcript text file (default: ./work/transcript.txt).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors (exit non-zero if any warning is found).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.input.is_file():
        sys.stderr.write(f"Error: file not found: {args.input}\n")
        return 1

    text = args.input.read_text(encoding="utf-8")
    errors, warnings = validate_transcript(text)

    for msg in warnings:
        print(f"[WARN]  {msg}")
    for msg in errors:
        print(f"[ERROR] {msg}")

    if not errors and not warnings:
        print(f"OK: {args.input} passed all checks.")
        return 0

    print(f"Summary: {len(errors)} error(s), {len(warnings)} warning(s).")
    if errors or (args.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
