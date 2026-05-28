"""
DockerForge — Unit Tests: Repo Analyzer
Tests framework detection matrix and URL validation.
"""

import pytest
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.repo_analyzer import sanitize_github_url, GITHUB_URL_PATTERN


class TestURLValidation:
    """Test GitHub URL sanitization."""

    def test_valid_url(self):
        url = sanitize_github_url("https://github.com/user/repo")
        assert url == "https://github.com/user/repo"

    def test_valid_url_with_git(self):
        url = sanitize_github_url("https://github.com/user/repo.git")
        assert url == "https://github.com/user/repo"

    def test_valid_url_with_trailing_slash(self):
        url = sanitize_github_url("https://github.com/user/repo/")
        assert url == "https://github.com/user/repo"

    def test_invalid_url_not_github(self):
        with pytest.raises(ValueError):
            sanitize_github_url("https://gitlab.com/user/repo")

    def test_invalid_url_no_repo(self):
        with pytest.raises(ValueError):
            sanitize_github_url("https://github.com/user")

    def test_invalid_url_http(self):
        with pytest.raises(ValueError):
            sanitize_github_url("http://github.com/user/repo")

    def test_invalid_url_injection(self):
        with pytest.raises(ValueError):
            sanitize_github_url("https://github.com/user/repo; rm -rf /")

    def test_url_with_hyphens_and_dots(self):
        url = sanitize_github_url("https://github.com/my-org/my-repo.js")
        assert url == "https://github.com/my-org/my-repo.js"


class TestGitHubURLPattern:
    """Test the regex pattern directly."""

    def test_pattern_matches_basic(self):
        assert GITHUB_URL_PATTERN.match("https://github.com/user/repo")

    def test_pattern_matches_git_suffix(self):
        assert GITHUB_URL_PATTERN.match("https://github.com/user/repo.git")

    def test_pattern_rejects_ssh(self):
        assert not GITHUB_URL_PATTERN.match("git@github.com:user/repo.git")

    def test_pattern_rejects_path_traversal(self):
        assert not GITHUB_URL_PATTERN.match("https://github.com/user/../etc/passwd")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
