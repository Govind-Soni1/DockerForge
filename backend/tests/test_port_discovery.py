"""
DockerForge — Unit Tests: Port Discovery
Tests multi-layer port detection logic.
"""

import pytest
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.port_discovery import (
    discover_port,
    _from_package_json,
    FRAMEWORK_PORTS,
)


class TestFrameworkDefaults:
    """Test framework default port lookup."""

    def test_flask_default(self):
        assert FRAMEWORK_PORTS["flask"] == 5000

    def test_fastapi_default(self):
        assert FRAMEWORK_PORTS["fastapi"] == 8000

    def test_express_default(self):
        assert FRAMEWORK_PORTS["express"] == 3000

    def test_nextjs_default(self):
        assert FRAMEWORK_PORTS["nextjs"] == 3000

    def test_django_default(self):
        assert FRAMEWORK_PORTS["django"] == 8000

    def test_vite_default(self):
        assert FRAMEWORK_PORTS["vite"] == 5173

    def test_springboot_default(self):
        assert FRAMEWORK_PORTS["maven"] == 8080


class TestPackageJsonPortDetection:
    """Test port extraction from package.json."""

    def test_port_flag_in_start_script(self):
        pkg = json.dumps({
            "scripts": {"start": "next start --port 4000"}
        })
        assert _from_package_json({"package.json": pkg}) == 4000

    def test_port_env_in_script(self):
        pkg = json.dumps({
            "scripts": {"start": "PORT=8080 node server.js"}
        })
        assert _from_package_json({"package.json": pkg}) == 8080

    def test_no_port_in_scripts(self):
        pkg = json.dumps({
            "scripts": {"start": "node index.js"}
        })
        assert _from_package_json({"package.json": pkg}) is None

    def test_invalid_json(self):
        assert _from_package_json({"package.json": "not json"}) is None

    def test_no_package_json(self):
        assert _from_package_json({}) is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
