# Test cases for QGenie debugging agent

This folder contains self-contained buggy C/C++ codebases + expected `report.json` outputs to validate your agent locally.

## How to run a case (Linux / Docker)

From the repo root (adjust image name):

```bash
CASE=tc01_stack_overflow
docker run --rm \
  -v "$PWD/test_cases/$CASE/input:/data/input" \
  -v "$PWD/test_cases/$CASE/output:/data/output" \
  my-agent-image /data/input /data/output "$QGENIE_API_KEY"

cat "test_cases/$CASE/output/report.json"
diff -u "test_cases/$CASE/expected/report.json" "test_cases/$CASE/output/report.json"
```

Notes:
- Your agent must write **exactly** `report.json` in the output directory.
- The evaluator may pick the latest timestamped JSON; for local tests we diff against `report.json`.
- These cases are intentionally small but cover common bug classes: buffer overflow, UAF, leaks, NULL deref, off-by-one, double free, integer overflow, uninitialized read, data race, deadlock, wrong format specifier.
