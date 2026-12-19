#!/usr/bin/env python3
"""Validate JSON Lines without echoing record contents."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, TextIO


class DuplicateKeyError(ValueError):
    """Raised when a JSON object repeats a key."""


class NonStandardConstantError(ValueError):
    """Raised for JavaScript constants that are not valid JSON."""


def _reject_constant(_value: str) -> None:
    raise NonStandardConstantError("non-standard JSON constant")


def _object_without_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError("duplicate object key")
        result[key] = value
    return result


@dataclass(frozen=True)
class CheckResult:
    valid_records: int
    lines: int
    issues: tuple[tuple[int, str], ...]


def check_lines(
    lines: Iterable[str], *, expect_object: bool = False, allow_empty_lines: bool = False
) -> CheckResult:
    """Check each physical line as one independent JSON value."""
    valid_records = 0
    line_count = 0
    issues: list[tuple[int, str]] = []

    for line_count, line in enumerate(lines, start=1):
        if not line.strip():
            if not allow_empty_lines:
                issues.append((line_count, "blank line is not a JSON value"))
            continue
        try:
            value = json.loads(
                line,
                parse_constant=_reject_constant,
                object_pairs_hook=_object_without_duplicate_keys,
            )
        except DuplicateKeyError:
            issues.append((line_count, "duplicate object key"))
        except NonStandardConstantError:
            issues.append((line_count, "non-standard JSON constant"))
        except json.JSONDecodeError as exc:
            issues.append((line_count, f"invalid JSON: {exc.msg}"))
        else:
            if expect_object and not isinstance(value, dict):
                issues.append((line_count, "expected a JSON object at the top level"))
            else:
                valid_records += 1

    return CheckResult(valid_records, line_count, tuple(issues))


def _open_input(path: str) -> tuple[TextIO, bool, str]:
    if path == "-":
        return sys.stdin, False, "<stdin>"
    stream = Path(path).open("r", encoding="utf-8-sig", newline=None)
    return stream, True, path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check a JSON Lines file one record per line without printing record contents."
    )
    parser.add_argument("input", help="UTF-8 JSONL file, or '-' to read standard input")
    parser.add_argument(
        "--expect-object",
        action="store_true",
        help="require each valid record to be a JSON object",
    )
    parser.add_argument(
        "--allow-empty-lines",
        action="store_true",
        help="ignore blank lines (blank lines are errors by default)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    stream: TextIO | None = None
    should_close = False
    label = args.input
    try:
        stream, should_close, label = _open_input(args.input)
        result = check_lines(
            stream, expect_object=args.expect_object, allow_empty_lines=args.allow_empty_lines
        )
    except UnicodeDecodeError:
        print(f"jsonl-audit: {label}: input is not valid UTF-8", file=sys.stderr)
        return 2
    except OSError as exc:
        reason = exc.strerror or "input/output error"
        print(f"jsonl-audit: cannot read {label!r}: {reason}", file=sys.stderr)
        return 2
    finally:
        if should_close and stream is not None:
            stream.close()

    for line_number, message in result.issues:
        print(f"{label}:{line_number}: {message}", file=sys.stderr)
    print(
        f"Checked {label}: {result.lines} line(s): {result.valid_records} valid record(s), "
        f"{len(result.issues)} issue(s)."
    )
    return 1 if result.issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
