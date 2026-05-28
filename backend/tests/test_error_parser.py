"""
DockerForge — Unit Tests: Error Parser
Tests error classification and log summarization.
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.error_parser import parse_build_error, _classify_error, _extract_error_lines


class TestErrorClassification:
    """Test error category detection."""

    def test_missing_dependency(self):
        log = "ERROR: No matching distribution found for nonexistent-package"
        assert _classify_error(log) == "missing_dependency"

    def test_module_not_found(self):
        log = "ModuleNotFoundError: No module named 'flask'"
        assert _classify_error(log) == "missing_dependency"

    def test_wrong_package_manager(self):
        log = "npm ERR! code ENOENT\nnpm ERR! syscall open"
        assert _classify_error(log) == "wrong_package_manager"

    def test_missing_copy(self):
        log = "COPY failed: file not found in build context"
        assert _classify_error(log) == "missing_copy"

    def test_invalid_cmd(self):
        log = "exec format error: executable file not found in $PATH"
        assert _classify_error(log) == "invalid_cmd"

    def test_syntax_error(self):
        log = "Dockerfile parse error at line 5: unknown instruction"
        assert _classify_error(log) == "syntax_error"

    def test_permission_denied(self):
        log = "Error: permission denied while trying to connect"
        assert _classify_error(log) == "permission_denied"

    def test_unknown_error(self):
        log = "Some completely unrecognizable error message xyz"
        assert _classify_error(log) == "unknown_error"


class TestErrorLineExtraction:
    """Test relevant error line extraction."""

    def test_extracts_error_lines(self):
        log = "Step 1: OK\nStep 2: OK\nERROR: something failed\nStep 4: OK"
        lines = _extract_error_lines(log)
        assert any("ERROR" in line for line in lines)

    def test_fallback_to_last_lines(self):
        log = "line1\nline2\nline3\nline4\nline5"
        lines = _extract_error_lines(log)
        assert len(lines) > 0

    def test_caps_at_max_lines(self):
        log = "\n".join(f"ERROR line {i}" for i in range(100))
        lines = _extract_error_lines(log, max_lines=10)
        assert len(lines) <= 10


class TestBuildErrorParsing:
    """Test full error parsing pipeline."""

    def test_produces_error_summary(self):
        summary = parse_build_error(
            stdout="Building...",
            stderr="ERROR: No matching distribution found for nonexistent-pkg"
        )
        assert summary.category == "missing_dependency"
        assert len(summary.relevant_lines) > 0
        assert summary.suggestion != ""

    def test_truncates_long_output(self):
        long_stderr = "x" * 10000
        summary = parse_build_error(stdout="", stderr=long_stderr)
        assert len(summary.raw_excerpt) <= 2000


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
