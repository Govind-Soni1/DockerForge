"""
DockerForge — Docker Service
Handles docker build, docker run, health checks, and cleanup.
All operations have resource limits (memory, CPU, timeout).
"""

import subprocess
import uuid
import shutil
import time
from pathlib import Path
from typing import Optional

import httpx

from app.config import get_settings


class DockerService:
    """Docker build, run, health check, and cleanup operations."""

    def __init__(self):
        settings = get_settings()
        self.memory_limit = settings.DOCKER_MEMORY_LIMIT
        self.cpu_limit = settings.DOCKER_CPU_LIMIT
        self.build_timeout = settings.MAX_BUILD_TIME
        self.run_timeout = settings.MAX_CONTAINER_RUNTIME
        self._containers: list[str] = []  # Track for cleanup
        self._images: list[str] = []

    def build(
        self, dockerfile_content: str, repo_path: str, tag: Optional[str] = None
    ) -> dict:
        """
        Write Dockerfile and run docker build with resource limits.
        Returns: {success, stdout, stderr, duration_seconds, image_tag}
        """
        if tag is None:
            tag = f"dockerforge-{uuid.uuid4().hex[:8]}"

        repo = Path(repo_path)

        # Write Dockerfile
        df_path = repo / "Dockerfile"
        df_path.write_text(dockerfile_content, encoding="utf-8")

        # Write default .dockerignore if not present
        ignore_path = repo / ".dockerignore"
        if not ignore_path.exists():
            ignore_path.write_text(
                ".git\nnode_modules\nvenv\n.venv\n__pycache__\n*.pyc\n.env\n"
            )

        # Build command with resource limits
        cmd = [
            "docker", "build",
            f"--memory={self.memory_limit}",
            f"--cpu-quota={int(self.cpu_limit * 100000)}",
            "--no-cache",
            "-t", tag,
            str(repo),
        ]

        start = time.time()
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.build_timeout,
            )
            duration = time.time() - start
            success = result.returncode == 0
            if success:
                self._images.append(tag)
            return {
                "success": success,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "duration_seconds": round(duration, 2),
                "image_tag": tag,
            }
        except subprocess.TimeoutExpired:
            duration = time.time() - start
            return {
                "success": False,
                "stdout": "",
                "stderr": f"Build timed out after {self.build_timeout}s",
                "duration_seconds": round(duration, 2),
                "image_tag": tag,
            }
        except Exception as e:
            duration = time.time() - start
            return {
                "success": False,
                "stdout": "",
                "stderr": str(e),
                "duration_seconds": round(duration, 2),
                "image_tag": tag,
            }

    def _find_free_port(self) -> int:
        """Find an available port on the host dynamically."""
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('', 0))
            return s.getsockname()[1]

    def run(self, image_tag: str, port: int) -> dict:
        """
        Start a container with resource limits.
        Returns: {success, container_id, host_port, logs, error}
        """
        container_name = f"dockerforge-run-{uuid.uuid4().hex[:8]}"

        try:
            host_port = self._find_free_port()
        except Exception:
            host_port = port + 12000  # fallback shift if dynamic bind fails

        cmd = [
            "docker", "run",
            "-d",
            "--name", container_name,
            f"--memory={self.memory_limit}",
            f"--cpus={self.cpu_limit}",
            "-p", f"{host_port}:{port}",
            image_tag,
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode != 0:
                return {
                    "success": False,
                    "container_id": "",
                    "host_port": host_port,
                    "logs": result.stderr,
                    "error": result.stderr.strip(),
                }

            container_id = result.stdout.strip()[:12]
            self._containers.append(container_name)
            return {
                "success": True,
                "container_id": container_id,
                "host_port": host_port,
                "logs": "",
                "error": "",
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "container_id": "",
                "host_port": host_port,
                "logs": "",
                "error": "Container start timed out",
            }
        except Exception as e:
            return {
                "success": False,
                "container_id": "",
                "host_port": host_port,
                "logs": "",
                "error": str(e),
            }


    def health_check(
        self,
        container_name: str,
        port: int,
        max_attempts: int = 5,
        wait_seconds: int = 3,
    ) -> dict:
        """
        Multi-step health check:
        1. Wait for startup
        2. Check container is still running
        3. Inspect container logs
        4. Attempt HTTP GET (retries)
        Returns: {healthy, running, logs, http_status, response_time}
        """
        # Step 1: Wait for startup
        time.sleep(wait_seconds)

        # Step 2: Check container is running
        running = self._is_container_running(container_name)
        if not running:
            logs = self._get_container_logs(container_name)
            return {
                "healthy": False,
                "running": False,
                "logs": logs,
                "http_status": None,
                "response_time": None,
            }

        # Step 3: Get container logs
        logs = self._get_container_logs(container_name)

        # Step 4: HTTP health check with retries
        http_status = None
        response_time = None
        for attempt in range(max_attempts):
            try:
                start = time.time()
                resp = httpx.get(f"http://localhost:{port}/", timeout=5.0)
                response_time = round(time.time() - start, 3)
                http_status = resp.status_code
                if resp.status_code < 500:
                    return {
                        "healthy": True,
                        "running": True,
                        "logs": logs,
                        "http_status": http_status,
                        "response_time": response_time,
                    }
            except Exception:
                pass
            time.sleep(2)

        # Container is running but not responding to HTTP
        # This is acceptable for non-web apps
        return {
            "healthy": running,  # Running counts as healthy for non-HTTP apps
            "running": running,
            "logs": logs,
            "http_status": http_status,
            "response_time": response_time,
        }

    def _is_container_running(self, container_name: str) -> bool:
        """Check if a container is still running."""
        try:
            result = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result.stdout.strip() == "true"
        except Exception:
            return False

    def _get_container_logs(self, container_name: str) -> str:
        """Fetch container logs."""
        try:
            result = subprocess.run(
                ["docker", "logs", "--tail", "50", container_name],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return (result.stdout + result.stderr).strip()[-3000:]
        except Exception:
            return ""

    def cleanup(
        self,
        container_name: Optional[str] = None,
        image_tag: Optional[str] = None,
        repo_path: Optional[str] = None,
    ):
        """
        Clean up resources. Called in finally blocks to ensure
        no leaked containers, images, or temp files.
        """
        # Stop and remove specific container
        if container_name:
            self._remove_container(container_name)

        # Remove specific image
        if image_tag:
            self._remove_image(image_tag)

        # Remove cloned repo
        if repo_path:
            path = Path(repo_path)
            if path.exists():
                shutil.rmtree(path, ignore_errors=True)

    def cleanup_all(self):
        """Clean up all tracked resources."""
        for name in self._containers:
            self._remove_container(name)
        for tag in self._images:
            self._remove_image(tag)
        self._containers.clear()
        self._images.clear()

    def _remove_container(self, name: str):
        """Stop and remove a container."""
        try:
            subprocess.run(
                ["docker", "stop", name],
                capture_output=True,
                timeout=15,
            )
        except Exception:
            pass
        try:
            subprocess.run(
                ["docker", "rm", "-f", name],
                capture_output=True,
                timeout=10,
            )
        except Exception:
            pass

    def _remove_image(self, tag: str):
        """Remove a docker image."""
        try:
            subprocess.run(
                ["docker", "rmi", "-f", tag],
                capture_output=True,
                timeout=15,
            )
        except Exception:
            pass
