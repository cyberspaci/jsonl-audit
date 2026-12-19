# jsonl-audit

A small, dependency-free Python CLI for checking JSON Lines (JSONL) files. It validates one JSON value per physical line, pinpoints issues by line number, and never prints record contents. Handy for checking data exports and pipeline inputs before they go downstream.

## Requirements

- Python 3.10 or newer
- Python standard library only; no installation or network access

## Use

```sh
python3 jsonl_audit.py events.jsonl
python3 jsonl_audit.py events.jsonl --expect-object
cat events.jsonl | python3 jsonl_audit.py -
```

Each non-empty line must contain exactly one valid JSON value. Use `--expect-object` when each record must be an object. Blank lines are errors by default; pass `--allow-empty-lines` to skip them. UTF-8 and UTF-8 with a leading BOM are accepted for files. Standard input is read as text from the current Python process.

Example input:

```json
{"event":"signup","ok":true}
{"event":"purchase","ok":false}
```

A malformed record is reported by source and line, for example:

```text
events.jsonl:3: invalid JSON: Expecting value
events.jsonl: Checked 3 line(s): 2 valid record(s), 1 issue(s).
```

Record values are never included in diagnostics or summaries. File paths are shown to identify the input. The checker rejects duplicate keys in objects and non-standard constants such as `NaN` and `Infinity`, rather than silently accepting ambiguous or non-JSON data.

## Exit codes

- `0`: all checked records are valid
- `1`: one or more blank or invalid records
- `2`: input cannot be read or decoded as UTF-8, or command-line usage is invalid

An empty file is treated as zero records and is valid. The tool reads the input once, line by line, but a single exceptionally long line still has to fit in memory. It checks syntax and the optional top-level-object rule only; it does not validate a schema, enforce record-size limits, or repair files.

## Tests

Run the offline test suite:

```sh
python3 -m unittest discover -s tests -v
```

Tests use temporary files and the standard library only.
