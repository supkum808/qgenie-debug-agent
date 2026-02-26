import os
import json
from pathlib import Path
from typing import List, Dict, Any

from qgenie import QGenieClient  # QGenie SDK core entrypoint
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # Log to stdout
        logging.FileHandler("analyzer.log")  # Also log to file
    ]
)
logger = logging.getLogger(__name__)


def _is_model_available(client: QGenieClient, model_name: str) -> bool:
    """
    Check if a specific model is available through the QGenie SDK.
    
    Args:
        client: QGenieClient instance
        model_name: Name of the model to check
        
    Returns:
        bool: True if the model is available, False otherwise
    """
    logger.info(f"Checking if model '{model_name}' is available...")
    
    # Create a minimal request to check if the model is available
    test_kwargs = {
        "messages": [
            {"role": "user", "content": "test"}
        ],
        "model": model_name,
        "max_tokens": 5  # Minimal tokens to reduce API usage
    }
    
    # Different QGenie SDK versions might have different ways to check model availability
    # Try a few common methods
    
    # Method 1: Some SDKs might have a direct method to check model availability
    if hasattr(client, "get_model_info"):
        try:
            logger.info(f"Trying get_model_info method for '{model_name}'")
            client.get_model_info(model_name)
            logger.info(f"Model '{model_name}' is available via get_model_info")
            return True
        except Exception as e:
            logger.info(f"get_model_info failed for '{model_name}': {str(e)}")
    
    # Method 2: Some SDKs might have a models list
    if hasattr(client, "list_models"):
        try:
            logger.info(f"Trying list_models method")
            models = client.list_models()
            logger.info(f"Available models: {models}")
            if model_name in models:
                logger.info(f"Model '{model_name}' is available in models list")
                return True
            else:
                logger.info(f"Model '{model_name}' is not in models list")
        except Exception as e:
            logger.info(f"list_models failed: {str(e)}")
    
    # Method 3: Make a minimal request as a test
    try:
        logger.info(f"Trying minimal chat request for '{model_name}'")
        client.chat(**test_kwargs)
        logger.info(f"Model '{model_name}' is available via chat request")
        return True
    except Exception as e:
        logger.info(f"Chat request failed for '{model_name}': {str(e)}")
    
    logger.info(f"Model '{model_name}' is not available after trying all methods")
    return False


def _collect_code_files(
    repo_path: str, 
    max_files: int = None, 
    max_bytes_per_file: int = None,
    batch_size: int = None
) -> List[Dict[str, Any]]:
    """
    Collect source files for analysis with token optimization.
    Implements smart file selection and content truncation.
    """
    repo = Path(repo_path)
    files: List[Dict[str, Any]] = []
    total_tokens = 0
    max_total_tokens = 100000  # Keep total tokens under model limits
    
    # Estimate tokens (rough approximation: 1 token ≈ 4 chars)
    def estimate_tokens(text: str) -> int:
        return len(text) // 4

    for p in repo.rglob("*"):
        # NOTE: current implementation focuses on C/C++; consider extending to other languages as needed.
        if p.is_file() and p.suffix.lower() in [".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".hh"]:
            try:
                data = p.read_text(errors="ignore")
            except Exception:
                continue

            # Smart content truncation
            if max_bytes_per_file:
                data = data[:max_bytes_per_file]
            
            # Estimate tokens for this file
            file_tokens = estimate_tokens(data)
            
            # Skip if this file would exceed our token budget
            if total_tokens + file_tokens > max_total_tokens:
                continue
                
            files.append({
                "path": str(p.relative_to(repo)),
                "content": data,
                "estimated_tokens": file_tokens
            })
            
            total_tokens += file_tokens
            
            # Stop if we hit either limit
            if (max_files and len(files) >= max_files) or total_tokens >= max_total_tokens:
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

    # Get optimization settings from environment variables with more conservative defaults
    batch_size = int(os.getenv('BATCH_SIZE', '10'))
    max_files_per_batch = int(os.getenv('MAX_FILES_PER_BATCH', '15'))
    max_bytes_per_file = int(os.getenv('MAX_BYTES_PER_FILE', '25000'))
    cleanup_interval = int(os.getenv('CLEANUP_INTERVAL', '3'))

    code_files = _collect_code_files(
        repo_path,
        max_files=max_files_per_batch,
        max_bytes_per_file=max_bytes_per_file,
        batch_size=batch_size
    )
    
    # Process in batches to avoid timeouts and enable incremental reporting
    BATCH_SIZE = batch_size  # Use environment variable setting
    all_bugs = []
    bug_counter = 1
    
    # Track consecutive failures to exit gracefully
    consecutive_failures = 0
    MAX_CONSECUTIVE_FAILURES = 3  # Exit after 3 consecutive batch failures

    try:
        for batch_idx in range(0, len(code_files), BATCH_SIZE):
            batch = code_files[batch_idx:batch_idx + BATCH_SIZE]
        
            # REQUIRED output schema for evaluation:
            prompt = {
            "task": "autonomous_code_debugging",
            "language": "C/C++",
            "instructions": [
                "You are an elite C/C++ security and quality auditor with extensive experience in identifying critical vulnerabilities and subtle bugs in complex codebases.",
                "",
                "COMPREHENSIVE BUG CATEGORIES TO ANALYZE:",
                "",
                "1. MEMORY SAFETY ISSUES:",
                "   - Buffer overflows: stack/heap overflows, array bounds violations, strcpy/memcpy without bounds checking",
                "   - Use-after-free: accessing memory after deallocation, returning pointers to freed memory",
                "   - Double-free: calling free() twice on the same pointer",
                "   - Null dereferences: dereferencing NULL/nullptr without validation",
                "   - Memory leaks: allocated memory never freed, especially in error paths and loops",
                "   - Invalid free: freeing stack memory, static memory, or invalid pointers",
                "",
                "2. LOGIC ERRORS:",
                "   - Off-by-one errors: loop boundaries incorrect by 1, buffer sizes miscalculated",
                "   - Incorrect conditionals: wrong comparison operators, missing cases in if/else chains",
                "   - Operator precedence issues: missing parentheses causing unexpected evaluation order",
                "   - Wrong operators: using && when || intended, = instead of ==, etc.",
                "   - Inverted logic: incorrect negation, reversed conditions",
                "   - Missing break in switch statements: causing unintended fall-through",
                "",
                "3. CONCURRENCY ISSUES:",
                "   - Race conditions: unsynchronized access to shared data",
                "   - Deadlocks: circular wait conditions between threads",
                "   - Missing locks: failure to protect shared resources",
                "   - Lock granularity problems: too coarse/fine locking causing performance/safety issues",
                "   - Thread safety violations: functions not safe for concurrent calls",
                "",
                "4. RESOURCE MANAGEMENT:",
                "   - File handle leaks: files opened but never closed",
                "   - Socket/network resource leaks: connections not properly closed",
                "   - Missing cleanup: temporary resources not released",
                "   - Resource exhaustion: unbounded resource consumption",
                "",
                "5. API MISUSE:",
                "   - Incorrect function calls: wrong parameters, wrong order",
                "   - Ignoring return values: especially error codes and status indicators",
                "   - Misunderstanding function contracts: violating preconditions/postconditions",
                "   - Deprecated API usage: using outdated or unsafe functions",
                "",
                "6. INTEGER ISSUES:",
                "   - Integer overflows/underflows: calculations exceeding type limits",
                "   - Signedness issues: mixing signed/unsigned values in comparisons",
                "   - Truncation errors: assigning larger types to smaller ones",
                "   - Division by zero: missing validation before division",
                "",
                "7. UNDEFINED BEHAVIOR:",
                "   - Uninitialized variables: reading variables before assignment",
                "   - Dangling pointers: pointers to out-of-scope variables",
                "   - Strict aliasing violations: improper type punning",
                "   - Signed integer overflow: relying on specific overflow behavior",
                "",
                "OUTPUT FORMAT - For EACH bug found, output JSON following this exact schema:",
                '{"id": "BUG-NNN", "files": ["path"], "line_start": N, "line_end": N, "buggy_code": "...", "fixed_code": "...", "description": "...", "severity": "HIGH|MEDIUM|LOW", "category": "..."}',
                "",
                "CRITICAL REQUIREMENTS:",
                "",
                "1. THOROUGHNESS: Analyze EVERY line of code meticulously. Look for ALL bugs, not just obvious ones.",
                "",
                "2. PRECISE IDENTIFICATION:",
                "   - Use sequential IDs starting from BUG-001",
                "   - Include exact line numbers where bugs occur (line_start and line_end)",
                "   - Extract the exact buggy code snippet",
                "   - Provide working fixed code that resolves the issue completely",
                "",
                "3. CLEAR EXPLANATIONS:",
                "   - Write detailed descriptions explaining:",
                "     * What the bug is",
                "     * Why it's problematic (potential consequences)",
                "     * How the fix addresses the root cause",
                "     * Any additional context needed to understand the issue",
                "",
                "4. ACCURATE SEVERITY CLASSIFICATION:",
                "   - HIGH: Security vulnerabilities, crashes, data corruption, memory safety issues",
                "   - MEDIUM: Logic errors, performance problems, maintainability issues",
                "   - LOW: Style issues, minor optimizations, edge cases with minimal impact",
                "",
                "5. CROSS-REFERENCE RELATED BUGS: If bugs are related or interdependent, mention this in descriptions",
                "",
                "6. VALID JSON OUTPUT ONLY: Return ONLY valid JSON in the format {\"bugs\": [...]}",
                "   - No markdown formatting",
                "   - No code fences",
                "   - No explanatory text outside the JSON structure",
                "",
                "7. PRIORITIZE HIGH-SEVERITY BUGS: Focus especially on memory safety and security issues",
                "",
                "8. CONSIDER CONTEXT: Analyze how functions interact with each other across files",
                "",
                "9. CHECK EDGE CASES: Consider boundary conditions, error paths, and exceptional cases",
                "",
                "10. VALIDATE FIXES: Ensure proposed fixes don't introduce new bugs or break existing functionality",
            ],
                "files": batch,
            }

            chat_kwargs: Dict[str, Any] = {
            "messages": [
                {
                    "role": "system",
                    "content": "You are an elite C/C++ security auditor and debugging expert with decades of experience finding critical vulnerabilities in complex systems. You specialize in memory safety issues, undefined behavior, concurrency bugs, and subtle logic errors that other tools miss. Your analysis is thorough, precise, and actionable, focusing on providing complete and accurate bug reports with validated fixes. You have deep knowledge of C/C++ standards, common vulnerabilities (CWEs), secure coding practices, and platform-specific behaviors. Your output is always valid JSON without any extraneous text.",
                },
                {"role": "user", "content": json.dumps(prompt)},
            ]
            }
            
            # Reduce token limits to prevent context length errors
            chat_kwargs["max_tokens"] = 8000  # Reduced from 16000
            chat_kwargs["temperature"] = 0.1

            # Try models in order optimized for code debugging
            preferred_models = [
            model,  # User specified model has highest priority
            "Pro",  # Proven strong debugging capabilities
            "anthropic::claude-3-7-sonnet",
            "QGenie-Coder"  # Specialized for code analysis
            ]

            # Maximum retries to prevent infinite loops
            MAX_RETRIES = 2
            retry_count = 0
            resp = None
            
            while resp is None and retry_count < MAX_RETRIES:
                retry_count += 1
                logger.info(f"Attempt {retry_count}/{MAX_RETRIES} for batch {batch_idx // BATCH_SIZE + 1}")
                
                # Try preferred models first
                for try_model in preferred_models:
                    if try_model:  # Skip None/empty values
                        logger.info(f"Trying preferred model: {try_model}")
                        chat_kwargs["model"] = try_model
                        try:
                            resp = client.chat(**chat_kwargs)
                            logger.info(f"Successfully used model: {try_model}")
                            break  # Found a working model
                        except Exception as e:
                            logger.warning(f"Model '{try_model}' failed: {str(e)}")
                            continue

                # If preferred models didn't work, try SDK default
                if resp is None:
                    logger.info("Preferred models failed, trying SDK default model")
                    if "model" in chat_kwargs:
                        del chat_kwargs["model"]  # Let SDK use its default model
                    try:
                        resp = client.chat(**chat_kwargs)
                        logger.info("Successfully used SDK default model")
                    except Exception as e:
                        logger.error(f"SDK default model failed: {str(e)}")
                        if retry_count >= MAX_RETRIES:
                            logger.error(f"Max retries ({MAX_RETRIES}) reached for batch {batch_idx // BATCH_SIZE + 1}. Skipping this batch.")
                            break
            
            # If all retries failed, skip this batch and continue
            if resp is None:
                consecutive_failures += 1
                logger.warning(f"Skipping batch {batch_idx // BATCH_SIZE + 1} after {MAX_RETRIES} failed attempts (consecutive failures: {consecutive_failures})")
                
                # Exit gracefully if too many consecutive failures
                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    logger.error(f"Reached {MAX_CONSECUTIVE_FAILURES} consecutive batch failures. Exiting gracefully with {len(all_bugs)} bugs found so far.")
                    break
                continue
            
            # Reset consecutive failures on success
            consecutive_failures = 0

            # Parse response and cleanup
            try:
                if isinstance(resp, str):
                    raw = resp
                elif hasattr(resp, "first_content"):
                    raw = resp.first_content
                elif hasattr(resp, "content"):
                    raw = resp.content
                else:
                    raw = str(resp)
                
                # Force garbage collection after processing each batch
                if batch_idx % cleanup_interval == 0:
                    import gc
                    gc.collect()
                    
                # Clear response object to free memory
                resp = None
            except Exception as e:
                logger.error(f"Error parsing response: {str(e)}")
                continue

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
            except Exception as e:
                logger.error(f"Error extracting bugs from response: {str(e)}")
                # Skip malformed responses, continue processing
                pass
    
    except KeyboardInterrupt:
        logger.warning("Process interrupted by user. Saving results collected so far...")
    except Exception as e:
        logger.error(f"Unexpected error during analysis: {str(e)}")
    finally:
        # ALWAYS save final report, even if interrupted or error occurred
        if output_path and all_bugs:
            logger.info(f"Saving final report with {len(all_bugs)} bugs")
            _save_incremental_report(output_path, all_bugs)
        elif output_path:
            logger.warning("No bugs found to save in final report")
            # Save empty report
            _save_incremental_report(output_path, [])
    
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
        logger.info(f"Saving incremental report to {output_path}")
        report_path = Path(output_path) / "report.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create report content
        report_content = json.dumps({"bugs": bugs}, indent=2) + "\n"
        logger.info(f"Report contains {len(bugs)} bugs")
        
        # Write to file
        report_path.write_text(report_content)
        logger.info(f"Successfully saved report to {report_path}")
        
    except Exception as e:
        logger.error(f"Failed to save incremental report: {str(e)}")
        # Don't fail if incremental save fails, but log the error
