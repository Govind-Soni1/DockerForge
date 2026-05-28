"""
DockerForge — Structured Error Parser
Classifies Docker build errors into categories and creates summarized
error reports for the LLM retry loop. Prevents sending raw massive logs.
"""

import re
from dataclasses import dataclass
from typing import Optional


# =============================================================================
# Error Categories
# =============================================================================

ERROR_CATEGORIES = {
    "missing_dependency": [
        r"no such package",
        r"module not found",
        r"cannot find module",
        r"ModuleNotFoundError",
        r"ImportError",
        r"No matching distribution",
        r"Could not find a version",
        r"Package .+ is not installed",
        r"ERROR: Could not find",
    ],
    "wrong_package_manager": [
        r"npm ERR!",
        r"yarn: not found",
        r"pip.*not found",
        r"pip.*No such file",
        r"npx: not found",
        r"pnpm: not found",
    ],
    "incorrect_workdir": [
        r"WORKDIR.*no such file",
        r"can't cd to",
        r"No such file or directory",
    ],
    "invalid_cmd": [
        r"CMD.*not found",
        r"ENTRYPOINT.*not found",
        r"exec format error",
        r"executable file not found",
        r"not found in \$PATH",
    ],
    "missing_build_step": [
        r"command not found",
        r"make.*Error",
        r"npm run build.*failed",
        r"tsc.*not found",
    ],
    "missing_requirements_file": [
        r"requirements\.txt.*No such file",
        r"package\.json.*No such file",
        r"Could not open requirements file",
        r"ENOENT.*package\.json",
    ],
    "incompatible_base_image": [
        r"exec format error",
        r"platform",
        r"no matching manifest for",
        r"image .+ not found",
    ],
    "port_mismatch": [
        r"EADDRINUSE",
        r"address already in use",
        r"port is already allocated",
    ],
    "missing_copy": [
        r"COPY failed",
        r"file not found",
        r"lstat .* no such file",
        r"source can't be empty",
    ],
    "build_context_error": [
        r"build context",
        r"forbidden path",
        r"Dockerfile.*not found",
        r"unable to prepare context",
    ],
    "network_error": [
        r"Could not resolve host",
        r"network is unreachable",
        r"temporary failure in name resolution",
        r"timeout",
        r"TLS handshake",
    ],
    "permission_denied": [
        r"permission denied",
        r"EACCES",
        r"Operation not permitted",
    ],
    "syntax_error": [
        r"Dockerfile parse error",
        r"unknown instruction",
        r"SyntaxError",
    ],
}


@dataclass
class ErrorSummary:
    """Structured error analysis for LLM consumption."""
    category: str
    relevant_lines: list[str]
    suggestion: str
    raw_excerpt: str  # Truncated portion of the original error


def parse_build_error(stdout: str, stderr: str) -> ErrorSummary:
    """
    Analyze Docker build output and produce a structured error summary.
    This is what gets sent to the LLM — not the raw 10K-line log.
    """
    combined = (stderr + "\n" + stdout).strip()

    # Classify error
    category = _classify_error(combined)

    # Extract relevant error lines
    relevant = _extract_error_lines(combined)

    # Generate suggestion based on category
    suggestion = _get_suggestion(category)

    # Truncated excerpt for context (max 2000 chars)
    excerpt = combined[-2000:] if len(combined) > 2000 else combined

    return ErrorSummary(
        category=category,
        relevant_lines=relevant,
        suggestion=suggestion,
        raw_excerpt=excerpt,
    )


def _classify_error(log: str) -> str:
    """Match log against error category patterns."""
    log_lower = log.lower()
    for category, patterns in ERROR_CATEGORIES.items():
        for pattern in patterns:
            if re.search(pattern, log, re.IGNORECASE):
                return category
    return "unknown_error"


def _extract_error_lines(log: str, max_lines: int = 30) -> list[str]:
    """Extract the most relevant error lines from the build log."""
    lines = log.strip().split("\n")
    error_lines = []

    # Collect lines containing error indicators
    error_indicators = [
        "error", "ERROR", "Error", "failed", "FAILED",
        "not found", "No such", "cannot", "Cannot",
        "denied", "DENIED", "fatal", "FATAL",
    ]

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if any(indicator in stripped for indicator in error_indicators):
            error_lines.append(stripped)

    # If we found error lines, return them (capped)
    if error_lines:
        return error_lines[:max_lines]

    # Fallback: return last N lines
    return [l.strip() for l in lines[-max_lines:] if l.strip()]


def _get_suggestion(category: str) -> str:
    """Return a fix suggestion based on error category."""
    suggestions = {
        "missing_dependency": (
            "A required package or module is missing. Check that all dependencies "
            "are installed in the Dockerfile (pip install / npm install). Verify "
            "the requirements file is properly COPY'd before the install step."
        ),
        "wrong_package_manager": (
            "The wrong package manager is being used or it's not installed. "
            "Ensure the correct package manager (npm/yarn/pip/pipenv) is available "
            "in the base image and used in the install step."
        ),
        "incorrect_workdir": (
            "The WORKDIR path doesn't exist or files are being referenced from the "
            "wrong directory. Verify WORKDIR is set correctly and COPY commands "
            "place files where expected."
        ),
        "invalid_cmd": (
            "The CMD or ENTRYPOINT command is invalid. The executable might not "
            "exist at the specified path, or the format is wrong. Use exec form: "
            'CMD ["executable", "arg1"].'
        ),
        "missing_build_step": (
            "A build step is missing. The project may need a compile or build step "
            "(npm run build, tsc, make, etc.) before it can run."
        ),
        "missing_requirements_file": (
            "A dependency file (requirements.txt, package.json) is not found. "
            "Ensure it's properly COPY'd into the container before the install step."
        ),
        "incompatible_base_image": (
            "The base image is incompatible with the target architecture or doesn't "
            "exist. Try a different base image (e.g., python:3.11-slim, node:20-alpine)."
        ),
        "port_mismatch": (
            "A port conflict was detected. Ensure the EXPOSE port matches what the "
            "application actually listens on."
        ),
        "missing_copy": (
            "A COPY command failed because the source file doesn't exist in the "
            "build context. Verify the file paths and .dockerignore."
        ),
        "build_context_error": (
            "There's an issue with the Docker build context. Check that the "
            "Dockerfile is in the correct location and all referenced files exist."
        ),
        "network_error": (
            "A network error occurred during build. This may be transient — retry "
            "may help. Check DNS and network connectivity."
        ),
        "permission_denied": (
            "A permission error occurred. Try adding appropriate chmod/chown "
            "commands or running as root during build."
        ),
        "syntax_error": (
            "There's a syntax error in the Dockerfile. Check for unknown "
            "instructions or malformed commands."
        ),
        "unknown_error": (
            "An unclassified error occurred. Review the error output carefully "
            "and fix the most likely issue."
        ),
    }
    return suggestions.get(category, suggestions["unknown_error"])


def format_error_for_llm(error: ErrorSummary) -> str:
    """Format the error summary as context for the LLM fix prompt."""
    lines_str = "\n".join(f"  > {line}" for line in error.relevant_lines[:20])
    return (
        f"Error Category: {error.category}\n"
        f"Suggestion: {error.suggestion}\n\n"
        f"Relevant error lines:\n{lines_str}\n\n"
        f"Build output excerpt:\n{error.raw_excerpt}"
    )
