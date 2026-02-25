import os
import json
from pathlib import Path
from typing import List, Dict, Any

from qgenie import QGenieClient  # QGenie SDK core entrypoint


def _collect_code_files(
    repo_path: str, max_files: int = None, max_bytes_per_file: int = None
) -> List[Dict[str, Any]]:
    """
    Collect ALL source files for comprehensive analysis.
    No artificial limits - analyze everything to maximize bug detection.
    """
    repo = Path(repo_path)
    files: List[Dict[str, Any]] = []
    for p in repo.rglob("*"):
        # NOTE: current implementation focuses on C/C++; consider extending to other languages as needed.
        if p.is_file() and p.suffix.lower() in [".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".hh"]:
            try:
                data = p.read_text(errors="ignore")
            except Exception:
                continue

            # Include full file content (no truncation) unless limit specified
            content = data if max_bytes_per_file is None else data[:max_bytes_per_file]
            
            files.append(
                {
                    "path": str(p.relative_to(repo)),
                    "content": content,
                }
            )

            # Only stop if max_files limit is explicitly set
            if max_files is not None and len(files) >= max_files:
                break
    return files


def analyze_repo(repo_path: str, output_path: str = None) -> Dict[str, Any]:
    """
    Analyze a repository by processing files in batches with incremental reporting.
    This ensures graceful handling of timeouts and large codebases.

    Environment variables:
      - QGENIE_API_KEY (required)
      - QGENIE_ENDPOINT (optional)
      - QGENIE_MODEL (optional, if supported by SDK)
    """
    api_key = os.getenv("QGENIE_API_KEY")
    endpoint = os.getenv("QGENIE_ENDPOINT")  # optional
    model = os.getenv("QGENIE_MODEL")

    if not api_key:
        return {
            "status": "error",
            "error": "QGENIE_API_KEY not set",
            "repo_path": repo_path,
        }

    client = QGenieClient(api_key=api_key, endpoint=endpoint) if endpoint else QGenieClient(api_key=api_key)

    code_files = _collect_code_files(repo_path)
    
    # Process in batches to avoid timeouts and enable incremental reporting
    BATCH_SIZE = 30  # Process 30 files at a time
    all_bugs = []
    bug_counter = 1

    for batch_idx in range(0, len(code_files), BATCH_SIZE):
        batch = code_files[batch_idx:batch_idx + BATCH_SIZE]
        
        # REQUIRED output schema for evaluation:
        prompt = {
            "task": "autonomous_code_debugging",
            "language": "C/C++",
            "instructions": [
                "You are an expert C/C++ security and quality auditor.",
                "Analyze ALL provided files thoroughly for bugs including:",
                "- Memory safety: buffer overflows, use-after-free, double-free, null dereferences, memory leaks",
                "- Logic errors: incorrect conditions, off-by-one, wrong operators (&&/||), inverted logic",
                "- Concurrency: race conditions, deadlocks, missing locks",
                "- Resource management: file/handle leaks, missing cleanup",
                "- API misuse: incorrect function calls, wrong parameters",
                "- Integer issues: overflows, underflows, signedness",
                "- Undefined behavior: uninitialized variables, dangling pointers",
                "",
                "For EACH bug found, output JSON following this schema:",
                '{"id": "BUG-NNN", "files": ["path"], "line_start": N, "line_end": N, "buggy_code": "...", "fixed_code": "...", "description": "...", "severity": "HIGH|MEDIUM|LOW", "category": "..."}',
                "",
                "CRITICAL REQUIREMENTS:",
                "- Find ALL bugs in these files. Aim for comprehensive coverage.",
                "- Use sequential IDs starting from BUG-001.",
                "- Include exact line numbers where bugs occur.",
                "- Provide concise buggy_code and fixed_code snippets.",
                "- Write clear descriptions explaining the bug and fix.",
                "- Assign appropriate severity (HIGH for security/crashes, MEDIUM for logic, LOW for style).",
                "- Return ONLY valid JSON: {\"bugs\": [...]}, no markdown, no code fences.",
            ],
            "files": batch,
        }

        chat_kwargs: Dict[str, Any] = {
            "messages": [
                {
                    "role": "system",
                    "content": "You are a senior C/C++ debugging agent for quality control engineering.",
                },
                {"role": "user", "content": json.dumps(prompt)},
            ]
        }
        
        # Always use the best available model for comprehensive bug detection
        if model:
            chat_kwargs["model"] = model
        else:
            chat_kwargs["model"] = "gpt-4"
        
        # Maximize token limits for comprehensive analysis
        chat_kwargs["max_tokens"] = 16000
        chat_kwargs["temperature"] = 0.1

        try:
            resp = client.chat(**chat_kwargs)
        except Exception as e:
            # If gpt-4 fails, try without model specification
            if "model" in chat_kwargs:
                del chat_kwargs["model"]
            try:
                resp = client.chat(**chat_kwargs)
            except Exception:
                # Skip this batch on error, continue with next
                continue

        # Parse response
        if isinstance(resp, str):
            raw = resp
        elif hasattr(resp, "first_content"):
            raw = resp.first_content
        elif hasattr(resp, "content"):
            raw = resp.content
        else:
            raw = str(resp)

        # Extract bugs from this batch
        try:
            out = json.loads(raw)
            if isinstance(out, dict) and isinstance(out.get("bugs"), list):
                # Renumber bugs to maintain global sequence
                for bug in out["bugs"]:
                    bug["id"] = f"BUG-{bug_counter:03d}"
                    bug_counter += 1
                    all_bugs.append(bug)
                
                # Incremental save after each batch
                if output_path:
                    _save_incremental_report(output_path, all_bugs)
        except Exception:
            # Skip malformed responses, continue processing
            pass
    
    # Return final aggregated results
    return {
        "status": "ok",
        "engine": "QGenieSDK",
        "repo_path": repo_path,
        "result": {"bugs": all_bugs},
    }


def _save_incremental_report(output_path: str, bugs: List[Dict[str, Any]]) -> None:
    """Save bugs incrementally to handle timeouts gracefully."""
    try:
        report_path = Path(output_path) / "report.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps({"bugs": bugs}, indent=2) + "\n")
    except Exception:
        pass  # Don't fail if incremental save fails
