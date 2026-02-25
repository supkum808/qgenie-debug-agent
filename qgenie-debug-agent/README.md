# QGenie Debug Agent

An autonomous C/C++ code debugging agent that uses QGenie SDK to identify bugs in codebases.

## Features

- **Comprehensive Bug Detection**: Analyzes C/C++ code for 7 major bug categories:
  - Memory safety (buffer overflows, use-after-free, null dereferences)
  - Logic errors (incorrect conditions, wrong operators)
  - Concurrency issues (race conditions, deadlocks)
  - Resource management (leaks, missing cleanup)
  - API misuse
  - Integer issues (overflows, underflows)
  - Undefined behavior

- **Batch Processing**: Processes files in batches of 30 to handle large codebases efficiently

- **Incremental Reporting**: Saves progress after each batch to handle timeouts gracefully

- **No Artificial Limits**: Analyzes ALL C/C++ files with full content (no truncation)

- **Best Model Configuration**: Uses GPT-4 by default with 16K token output limit

## Architecture

```
qgenie-debug-agent/
├── agent/
│   ├── main.py       # Entry point
│   └── analyzer.py   # Core analysis logic with batch processing
├── test_cases/       # Test cases for validation
├── Dockerfile        # Container definition
├── requirements.txt  # Python dependencies
└── run.sh           # Container entrypoint script
```

## Usage

### Docker (Recommended)

```bash
# Build the image
docker build -t qgenie-debug-agent:latest .

# Run on a codebase
docker run --rm \
  -v /path/to/code:/app/code \
  -v /path/to/output:/app/output \
  qgenie-debug-agent:latest \
  /app/code /app/output YOUR_QGENIE_API_KEY

# Check results
cat /path/to/output/report.json
```

### Python Direct

```bash
# Install dependencies
pip install -r requirements.txt

# Run analysis
python -m agent.main /path/to/code /path/to/output YOUR_API_KEY
```

## Output Format

The agent generates a `report.json` file with the following structure:

```json
{
  "bugs": [
    {
      "id": "BUG-001",
      "files": ["src/file.c"],
      "line_start": 10,
      "line_end": 15,
      "buggy_code": "...",
      "fixed_code": "...",
      "description": "Detailed explanation of the bug and fix",
      "severity": "HIGH|MEDIUM|LOW",
      "category": "Memory Management"
    }
  ]
}
```

## Configuration

Environment variables:
- `QGENIE_API_KEY` (required): Your QGenie API key
- `QGENIE_ENDPOINT` (optional): Custom QGenie endpoint
- `QGENIE_MODEL` (optional): Override default model (gpt-4)

## Key Improvements

1. **Increased Capacity**: Analyzes 100+ files with full content (vs 40 files, 12KB each)
2. **Better Model**: Defaults to GPT-4 for superior bug detection
3. **Higher Token Limits**: 16K tokens for comprehensive reports
4. **Batch Processing**: Handles large codebases without timeouts
5. **Incremental Saves**: Preserves partial results if interrupted

## Testing

```bash
# Run test cases
cd test_cases
./run_all_local.sh YOUR_API_KEY
```

## License

Proprietary - QGenie Hackathon 2026
