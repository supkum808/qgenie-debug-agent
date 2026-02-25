import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

from .analyzer import analyze_repo


def _write_report(output_dir: str, report: Dict[str, Any]) -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    out_path = Path(output_dir) / "report.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n")
    return str(out_path)


if __name__ == "__main__":
    # Contract: container invoked with exactly 3 args:
    #   input_code_path output_result_path qgenie_api_key
    repo_path = sys.argv[1] if len(sys.argv) > 1 else "/workspace"
    output_path = sys.argv[2] if len(sys.argv) > 2 else "/workspace/output"

    # Allow either argv[3] or env var to supply the key.
    if len(sys.argv) > 3 and sys.argv[3]:
        os.environ["QGENIE_API_KEY"] = sys.argv[3]

    # Always write report.json even if the backend call fails (e.g., invalid key).
    # Pass output_path for incremental reporting
    try:
        result = analyze_repo(repo_path, output_path)
    except Exception as e:
        result = {"status": "error", "error": str(e), "repo_path": repo_path}

    # Convert analyzer output into required report.json shape.
    report: Dict[str, Any] = {"bugs": []}
    if isinstance(result, dict) and result.get("status") == "ok":
        model_out = result.get("result") if isinstance(result.get("result"), dict) else None
        if model_out and isinstance(model_out.get("bugs"), list):
            report["bugs"] = model_out["bugs"]

    _write_report(output_path, report)

    # Keep stdout useful for debugging runs.
    print(json.dumps({"repo_path": repo_path, "output_path": output_path, "report": report, "status": result.get("status") if isinstance(result, dict) else "unknown"}, indent=2))
