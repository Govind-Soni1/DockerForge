"""
DockerForge — Port Discovery
Multi-layer port detection: Dockerfile EXPOSE → package.json → framework defaults
→ source code scanning → fallback.
"""

import re
import json
from pathlib import Path
from typing import Optional


# =============================================================================
# Framework Default Ports
# =============================================================================

FRAMEWORK_PORTS = {
    "nextjs": 3000,
    "create-react-app": 3000,
    "react": 3000,
    "vue": 3000,
    "vite": 5173,
    "express": 3000,
    "fastify": 3000,
    "nodejs": 3000,
    "flask": 5000,
    "fastapi": 8000,
    "django": 8000,
    "streamlit": 8501,
    "tornado": 8888,
    "maven": 8080,
    "gradle": 8080,
    "go": 8080,
    "rust": 8080,
    "ruby": 3000,
    "php": 8080,
    "angular": 4200,
    "svelte": 5173,
    "nuxtjs": 3000,
}

FALLBACK_PORTS = [3000, 8000, 5000, 8080]

# =============================================================================
# Source Code Port Patterns
# =============================================================================

PORT_PATTERNS = [
    # Node.js
    re.compile(r"\.listen\(\s*(\d{2,5})\s*[,)]"),
    re.compile(r"port\s*[=:]\s*(\d{2,5})"),
    re.compile(r"PORT\s*[=:]\s*(\d{2,5})"),
    re.compile(r"process\.env\.PORT\s*\|\|\s*(\d{2,5})"),
    # Python
    re.compile(r"uvicorn\.run\([^)]*port\s*=\s*(\d{2,5})"),
    re.compile(r"app\.run\([^)]*port\s*=\s*(\d{2,5})"),
    re.compile(r"run_simple\([^)]*(\d{2,5})"),
    # General
    re.compile(r"EXPOSE\s+(\d{2,5})"),
]


def discover_port(
    clone_path: Path,
    framework: str,
    key_files: dict[str, str],
) -> int:
    """
    Multi-layer port discovery.
    Priority: Dockerfile EXPOSE → package.json scripts → framework default
    → source code scan → fallback.
    """
    # Layer 1: Existing Dockerfile EXPOSE
    port = _from_dockerfile(clone_path)
    if port:
        return port

    # Layer 2: package.json scripts
    port = _from_package_json(key_files)
    if port:
        return port

    # Layer 3: Framework defaults
    port = FRAMEWORK_PORTS.get(framework)
    if port:
        return port

    # Layer 4: Source code scanning
    port = _from_source_code(clone_path)
    if port:
        return port

    # Layer 5: Fallback
    return FALLBACK_PORTS[0]


def _from_dockerfile(clone_path: Path) -> Optional[int]:
    """Extract port from existing Dockerfile EXPOSE directive."""
    dockerfile = clone_path / "Dockerfile"
    if not dockerfile.exists():
        return None
    try:
        content = dockerfile.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"EXPOSE\s+(\d{2,5})", content)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    return None


def _from_package_json(key_files: dict[str, str]) -> Optional[int]:
    """Extract port from package.json start scripts."""
    pkg_content = key_files.get("package.json")
    if not pkg_content:
        return None
    try:
        pkg = json.loads(pkg_content)
        scripts = pkg.get("scripts", {})
        # Check start/dev scripts for --port or -p flags
        for script_name in ("start", "dev", "serve"):
            script = scripts.get(script_name, "")
            match = re.search(r"(?:--port|-p)\s*(\d{2,5})", script)
            if match:
                return int(match.group(1))
            # Check for PORT= in the script
            match = re.search(r"PORT=(\d{2,5})", script)
            if match:
                return int(match.group(1))
    except (json.JSONDecodeError, Exception):
        pass
    return None


def _from_source_code(clone_path: Path) -> Optional[int]:
    """Scan source files for port numbers."""
    SCAN_EXTENSIONS = {".py", ".js", ".ts", ".go", ".java", ".rb"}
    SKIP_DIRS = {".git", "node_modules", "__pycache__", "venv", ".venv", "dist"}

    for path in clone_path.rglob("*"):
        if any(skip in path.parts for skip in SKIP_DIRS):
            continue
        if not path.is_file() or path.suffix not in SCAN_EXTENSIONS:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")[:5000]
        except Exception:
            continue

        for pattern in PORT_PATTERNS:
            match = pattern.search(content)
            if match:
                port = int(match.group(1))
                if 1024 <= port <= 65535:  # Valid user port range
                    return port
    return None
