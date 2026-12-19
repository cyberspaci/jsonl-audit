from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "jsonl_audit.py"
sys.path.insert(0, str(ROOT))

from jsonl_audit import check_lines  # noqa: E402


class CheckLinesTests(unittest.TestCase):
    def test_accepts_json_values_one_per_line(self) -> None:
        result = check_lines(['{"x":1}\n', '[true, null]\n', '"text"\n', '4\n'])
        self.assertEqual((result.valid_records, result.lines, result.issues), (4, 4, ()))

    def test_rejects_invalid_json_without_including_record_text(self) -> None:
        result = check_lines(['{"private":"sentinel-value",}\n'])
        self.assertEqual(result.valid_records, 0)
        self.assertEqual(result.issues[0][0], 1)
        self.assertIn("invalid JSON", result.issues[0][1])
        self.assertNotIn("sentinel-value", result.issues[0][1])

    def test_rejects_duplicate_keys_even_when_nested(self) -> None:
        result = check_lines(['{"outer":{"x":1,"x":2}}\n'])
        self.assertEqual(result.issues, ((1, "duplicate object key"),))

    def test_rejects_nonstandard_constants(self) -> None:
        result = check_lines(['NaN\n', '{"x": Infinity}\n'])
        self.assertEqual(result.issues, ((1, "non-standard JSON constant"), (2, "non-standard JSON constant")))

    def test_blank_lines_are_errors_unless_allowed(self) -> None:
        lines = ['{"ok":true}\n', '  \n', '\n']
        strict = check_lines(lines)
        permissive = check_lines(lines, allow_empty_lines=True)
        self.assertEqual(strict.issues, ((2, "blank line is not a JSON value"), (3, "blank line is not a JSON value")))
        self.assertEqual(permissive.issues, ())
        self.assertEqual(permissive.valid_records, 1)

    def test_object_mode_rejects_non_object_top_level(self) -> None:
        result = check_lines(['[]\n', '{"ok":true}\n'], expect_object=True)
        self.assertEqual(result.valid_records, 1)
        self.assertEqual(result.issues, ((1, "expected a JSON object at the top level"),))

    def test_empty_file_has_zero_lines_and_no_issues(self) -> None:
        result = check_lines([])
        self.assertEqual((result.valid_records, result.lines, result.issues), (0, 0, ()))


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            input=input_text,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_valid_file_exits_zero_and_reports_counts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "events.jsonl"
            path.write_text('{"id":1}\n{"id":2}\n', encoding="utf-8")
            result = self.run_cli(str(path), "--expect-object")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2 valid record(s), 0 issue(s)", result.stdout)

    def test_invalid_rows_report_line_numbers_without_values(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "events.jsonl"
            path.write_text('{"private":"sentinel-value",}\n', encoding="utf-8")
            result = self.run_cli(str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn(":1:", result.stderr)
        self.assertNotIn("sentinel-value", result.stderr + result.stdout)

    def test_stdin_is_supported(self) -> None:
        result = self.run_cli("-", input_text='{"ok":true}\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("<stdin>", result.stdout)

    def test_missing_file_exits_two_without_traceback(self) -> None:
        result = self.run_cli("/definitely/not/a/jsonl-file")
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_invalid_utf8_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "invalid.jsonl"
            path.write_bytes(b'{"x":"' + bytes([0xff]) + b'"}\\n')
            result = self.run_cli(str(path))
        self.assertEqual(result.returncode, 2)
        self.assertIn("not valid UTF-8", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_help_is_available(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("--expect-object", result.stdout)


if __name__ == "__main__":
    unittest.main()
