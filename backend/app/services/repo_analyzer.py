"""
DockerForge — Repository Analyzer
Clones public GitHub repos, scans file structure, and detects language/framework
with a confidence score using an explicit detection matrix.
"""

import os
import re
import json
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from app.config import get_settings
from app.models.schemas import AnalysisResult, DetectionResult
from app.services.port_discovery import discover_port

# =============================================================================
# URL Validation
# =============================================================================

GITHUB_URL_PATTERN = re.compile(
    r"^https://github\.com/[\w\-\.]+/[\w\-\.]+(?:\.git)?/?$"
)


def sanitize_github_url(url: str) -> str:
    """Validate and sanitize a GitHub URL. Raises ValueError if invalid."""
    url = url.strip().rstrip("/")
    if not GITHUB_URL_PATTERN.match(url):
        raise ValueError(
            f"Invalid GitHub URL: '{url}'. "
            "Must be https://github.com/<owner>/<repo>"
        )
    # Ensure it ends without .git for consistency
    if url.endswith(".git"):
        url = url[:-4]
    return url


# =============================================================================
# Framework Detection Matrix
# =============================================================================

# Each rule: (file_pattern, language, framework, base_confidence)
DETECTION_RULES = [
    # High-confidence framework-specific configs
    ("next.config.js", "javascript", "nextjs", 0.95),
    ("next.config.mjs", "javascript", "nextjs", 0.95),
    ("next.config.ts", "typescript", "nextjs", 0.95),
    ("nuxt.config.ts", "typescript", "nuxtjs", 0.95),
    ("nuxt.config.js", "javascript", "nuxtjs", 0.95),
    ("angular.json", "typescript", "angular", 0.95),
    ("vite.config.ts", "typescript", "vite", 0.90),
    ("vite.config.js", "javascript", "vite", 0.90),
    ("svelte.config.js", "javascript", "svelte", 0.90),
    # Build systems
    ("go.mod", "go", "go", 0.90),
    ("Cargo.toml", "rust", "rust", 0.90),
    ("pom.xml", "java", "maven", 0.85),
    ("build.gradle", "java", "gradle", 0.85),
    ("build.gradle.kts", "kotlin", "gradle", 0.85),
    # Language-level markers
    ("composer.json", "php", "php", 0.85),
    ("Gemfile", "ruby", "ruby", 0.85),
    ("pyproject.toml", "python", "python", 0.80),
    ("Pipfile", "python", "python", 0.75),
    ("requirements.txt", "python", "python", 0.75),
    ("package.json", "javascript", "nodejs", 0.70),
]

# Python framework detection via imports
PYTHON_FRAMEWORK_PATTERNS = {
    "flask": ("python", "flask", 0.90),
    "fastapi": ("python", "fastapi", 0.90),
    "django": ("python", "django", 0.90),
    "streamlit": ("python", "streamlit", 0.85),
    "tornado": ("python", "tornado", 0.85),
}

# Node.js sub-framework detection via package.json dependencies
NODE_FRAMEWORK_PATTERNS = {
    "next": ("javascript", "nextjs", 0.92),
    "express": ("javascript", "express", 0.90),
    "fastify": ("javascript", "fastify", 0.90),
    "react-scripts": ("javascript", "create-react-app", 0.88),
    "react": ("javascript", "react", 0.80),
    "vue": ("javascript", "vue", 0.85),
    "@angular/core": ("typescript", "angular", 0.92),
    "svelte": ("javascript", "svelte", 0.88),
}

# Key files to read for AI context
KEY_FILE_NAMES = [
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "Pipfile",
    "go.mod",
    "go.sum",
    "Cargo.toml",
    "pom.xml",
    "build.gradle",
    "composer.json",
    "Gemfile",
    "Makefile",
    "Dockerfile",
    ".dockerignore",
    "Procfile",
    "app.py",
    "main.py",
    "server.js",
    "index.js",
    "app.js",
    "manage.py",
]


# =============================================================================
# Core Analyzer
# =============================================================================

class RepoAnalyzer:
    """Clones and analyzes public GitHub repositories."""

    def __init__(self):
        settings = get_settings()
        self.clone_base = Path(settings.CLONE_BASE_DIR)
        self.clone_base.mkdir(parents=True, exist_ok=True)
        self.max_repo_size_mb = settings.MAX_REPO_SIZE_MB
        self.max_file_count = settings.MAX_FILE_COUNT
        self.clone_timeout = settings.CLONE_TIMEOUT

    def clone_and_analyze(self, github_url: str) -> AnalysisResult:
        """
        Full analysis pipeline:
        1. Validate URL
        2. Clone (shallow, with timeout + size limits)
        3. Scan file structure
        4. Detect framework
        5. Discover port
        """
        # Validate
        url = sanitize_github_url(github_url)
        repo_name = url.rstrip("/").split("/")[-1]
        clone_path = self.clone_base / repo_name

        # Clean previous clone
        if clone_path.exists():
            shutil.rmtree(clone_path, ignore_errors=True)

        # Clone (shallow for speed + size control)
        self._clone_repo(url, clone_path)

        # Check size limits
        self._check_limits(clone_path)

        # Scan structure
        structure = self._scan_structure(clone_path)

        # Read key files
        key_files = self._read_key_files(clone_path)

        # Detect framework
        detection = self._detect_framework(clone_path, key_files)

        # Discover port
        port = discover_port(clone_path, detection.framework, key_files)

        return AnalysisResult(
            repo_name=repo_name,
            clone_path=str(clone_path),
            language=detection.language,
            framework=detection.framework,
            confidence=detection.confidence,
            detected_port=port,
            structure=structure[:200],  # Cap for API response size
            key_files=key_files,
        )

    def _clone_repo(self, url: str, clone_path: Path):
        """Shallow clone with timeout."""
        git_url = url + ".git" if not url.endswith(".git") else url
        try:
            subprocess.run(
                ["git", "clone", "--depth", "1", git_url, str(clone_path)],
                timeout=self.clone_timeout,
                capture_output=True,
                text=True,
                check=True,
            )
        except subprocess.TimeoutExpired:
            shutil.rmtree(clone_path, ignore_errors=True)
            raise ValueError(
                f"Clone timed out after {self.clone_timeout}s. "
                "Repository may be too large."
            )
        except subprocess.CalledProcessError as e:
            shutil.rmtree(clone_path, ignore_errors=True)
            raise ValueError(f"Failed to clone repository: {e.stderr.strip()}")

    def _check_limits(self, clone_path: Path):
        """Check repo size and file count limits."""
        # File count
        file_count = sum(1 for _ in clone_path.rglob("*") if _.is_file())
        if file_count > self.max_file_count:
            shutil.rmtree(clone_path, ignore_errors=True)
            raise ValueError(
                f"Repository has {file_count} files "
                f"(limit: {self.max_file_count}). Too large to process."
            )

        # Size (approximate, skip .git)
        total_size = 0
        for f in clone_path.rglob("*"):
            if ".git" in f.parts:
                continue
            if f.is_file():
                total_size += f.stat().st_size
        size_mb = total_size / (1024 * 1024)
        if size_mb > self.max_repo_size_mb:
            shutil.rmtree(clone_path, ignore_errors=True)
            raise ValueError(
                f"Repository is {size_mb:.0f}MB "
                f"(limit: {self.max_repo_size_mb}MB). Too large."
            )

    def _scan_structure(self, clone_path: Path) -> list[str]:
        """Scan directory structure, excluding .git and common noise."""
        SKIP_DIRS = {".git", "node_modules", "__pycache__", ".next", "venv", ".venv", "dist", "build"}
        SKIP_EXTS = {".pyc", ".pyo", ".class", ".o", ".so", ".dll", ".exe"}
        files = []
        for path in sorted(clone_path.rglob("*")):
            # Skip ignored directories
            if any(skip in path.parts for skip in SKIP_DIRS):
                continue
            if path.is_file() and path.suffix not in SKIP_EXTS:
                rel = str(path.relative_to(clone_path)).replace("\\", "/")
                files.append(rel)
        return files

    def _read_key_files(self, clone_path: Path) -> dict[str, str]:
        """Read important configuration files for AI context."""
        key_files = {}
        for fname in KEY_FILE_NAMES:
            fpath = clone_path / fname
            if fpath.exists() and fpath.is_file():
                try:
                    content = fpath.read_text(encoding="utf-8", errors="replace")
                    # Truncate very large files
                    key_files[fname] = content[:5000]
                except Exception:
                    continue
        # Also look for *.csproj files
        for csproj in clone_path.glob("*.csproj"):
            try:
                key_files[csproj.name] = csproj.read_text(
                    encoding="utf-8", errors="replace"
                )[:5000]
            except Exception:
                continue
        return key_files

    def _detect_framework(
        self, clone_path: Path, key_files: dict[str, str]
    ) -> DetectionResult:
        """
        Detect language and framework using the detection matrix.
        Returns the highest-confidence match.
        """
        best = DetectionResult(language="unknown", framework="unknown", confidence=0.0)

        # Step 1: Check file-based detection rules
        existing_files = {f.name for f in clone_path.iterdir() if f.is_file()}
        for file_pattern, lang, framework, conf in DETECTION_RULES:
            if file_pattern in existing_files:
                if conf > best.confidence:
                    best = DetectionResult(
                        language=lang, framework=framework, confidence=conf
                    )

        # Step 2: Sub-detect Python frameworks via imports
        if best.language == "python" or "requirements.txt" in key_files or "pyproject.toml" in key_files:
            py_detection = self._detect_python_framework(clone_path, key_files)
            if py_detection and py_detection.confidence > best.confidence:
                best = py_detection

        # Step 3: Sub-detect Node.js frameworks via package.json
        if "package.json" in key_files:
            node_detection = self._detect_node_framework(key_files["package.json"])
            if node_detection and node_detection.confidence > best.confidence:
                best = node_detection

        return best

    def _detect_python_framework(
        self, clone_path: Path, key_files: dict[str, str]
    ) -> Optional[DetectionResult]:
        """Detect Python framework by scanning imports in .py files."""
        best = None
        # Check key files and a few .py files in root
        py_files = list(clone_path.glob("*.py"))[:10]
        py_files += list(clone_path.glob("**/*.py"))[:20]
        seen = set()
        for pyf in py_files:
            if pyf in seen or ".git" in pyf.parts:
                continue
            seen.add(pyf)
            try:
                content = pyf.read_text(encoding="utf-8", errors="replace")[:3000]
            except Exception:
                continue
            for pattern, (lang, fw, conf) in PYTHON_FRAMEWORK_PATTERNS.items():
                if re.search(rf"(?:from|import)\s+{pattern}", content):
                    if best is None or conf > best.confidence:
                        best = DetectionResult(
                            language=lang, framework=fw, confidence=conf
                        )
        # Also check requirements.txt
        for key in ("requirements.txt", "pyproject.toml", "Pipfile"):
            if key in key_files:
                content = key_files[key].lower()
                for pattern, (lang, fw, conf) in PYTHON_FRAMEWORK_PATTERNS.items():
                    if pattern in content:
                        if best is None or conf > best.confidence:
                            best = DetectionResult(
                                language=lang, framework=fw, confidence=conf
                            )
        return best

    def _detect_node_framework(
        self, package_json_content: str
    ) -> Optional[DetectionResult]:
        """Detect Node.js sub-framework from package.json dependencies."""
        try:
            pkg = json.loads(package_json_content)
        except json.JSONDecodeError:
            return None

        all_deps = {}
        for dep_key in ("dependencies", "devDependencies"):
            all_deps.update(pkg.get(dep_key, {}))

        best = None
        for pattern, (lang, fw, conf) in NODE_FRAMEWORK_PATTERNS.items():
            if pattern in all_deps:
                if best is None or conf > best.confidence:
                    best = DetectionResult(
                        language=lang, framework=fw, confidence=conf
                    )
        return best

    def cleanup(self, clone_path: str):
        """Remove cloned repository directory."""
        path = Path(clone_path)
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
