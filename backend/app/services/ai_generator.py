"""
DockerForge — AI Dockerfile Generator
Uses OpenAI GPT-4o to generate and fix Dockerfiles.
Sends structured error summaries (not raw logs) for retry fixes.
"""

import re

from openai import OpenAI

from app.config import get_settings
from app.models.schemas import AnalysisResult
from app.services.error_parser import ErrorSummary, format_error_for_llm


SYSTEM_PROMPT = """You are an expert DevOps engineer specializing in Docker containerization.
You generate production-quality, optimized Dockerfiles.

Rules:
1. Always use official base images (prefer slim/alpine variants).
2. Use multi-stage builds when appropriate (e.g., for compiled languages, frontend builds).
3. Follow Docker best practices: layer caching, minimal layers, non-root user when possible.
4. Always set a correct WORKDIR.
5. COPY dependency files first, then install, then copy the rest (for cache efficiency).
6. Set proper CMD or ENTRYPOINT in exec form: CMD ["executable", "arg1"].
7. Include EXPOSE for the application port.
8. Add HEALTHCHECK when appropriate.
9. Output ONLY the raw Dockerfile content — no markdown fences, no explanation, no comments outside the Dockerfile.

Framework-specific guidelines:
- Node.js/Express: Use node:20-alpine, npm ci --omit=dev for production.
- Next.js: Multi-stage build. Build stage: npm run build. Production: copy .next/standalone.
- React/Vite: Multi-stage. Build stage: npm run build. Serve with nginx:alpine.
- Python/Flask: Use python:3.11-slim, pip install --no-cache-dir.
- Python/FastAPI: Use python:3.11-slim, run with uvicorn.
- Python/Django: Use python:3.11-slim, collectstatic, run with gunicorn.
- Go: Multi-stage. Build with golang:1.22-alpine, run with scratch or alpine.
- Java/Spring: Multi-stage. Build with maven/gradle, run with eclipse-temurin JRE.
- Rust: Multi-stage. Build with rust:1.77, run with debian:bookworm-slim.
"""


class AIGenerator:
    """OpenAI-powered Dockerfile generation and repair."""

    def __init__(self):
        settings = get_settings()
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL

    def generate(self, analysis: AnalysisResult) -> str:
        """Generate a Dockerfile based on repository analysis."""
        # Build file structure (cap at 100 lines)
        structure_str = "\n".join(analysis.structure[:100])

        # Build key files context
        key_files_str = "\n\n".join(
            f"--- {fname} ---\n{content[:3000]}"
            for fname, content in analysis.key_files.items()
        )

        prompt = f"""Generate a production-quality Dockerfile for this repository.

Repository: {analysis.repo_name}
Detected language: {analysis.language}
Detected framework: {analysis.framework}
Detection confidence: {analysis.confidence:.0%}
Expected port: {analysis.detected_port}

File structure:
{structure_str}

Key configuration files:
{key_files_str}

Generate a complete, working Dockerfile. Output ONLY the Dockerfile content."""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=2000,
        )

        dockerfile = response.choices[0].message.content.strip()
        return self._clean_dockerfile(dockerfile)

    def fix(
        self,
        original_dockerfile: str,
        error: ErrorSummary,
        analysis: AnalysisResult,
    ) -> str:
        """
        Fix a broken Dockerfile using structured error summary.
        Does NOT send raw massive logs — sends classified error + relevant lines.
        """
        error_context = format_error_for_llm(error)

        prompt = f"""The following Dockerfile failed to build. Fix it.

Repository: {analysis.repo_name}
Language: {analysis.language}
Framework: {analysis.framework}
Expected port: {analysis.detected_port}

--- Original Dockerfile ---
{original_dockerfile}

--- Error Analysis ---
{error_context}

Generate the CORRECTED Dockerfile. Fix the identified error.
Output ONLY the raw Dockerfile content — no markdown, no explanation."""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=2000,
        )

        dockerfile = response.choices[0].message.content.strip()
        return self._clean_dockerfile(dockerfile)

    def _clean_dockerfile(self, content: str) -> str:
        """Strip markdown code fences if the LLM wraps the output."""
        # Remove ```dockerfile ... ``` or ``` ... ```
        content = re.sub(r"^```(?:dockerfile|docker|Dockerfile)?\s*\n", "", content)
        content = re.sub(r"\n```\s*$", "", content)
        content = content.strip()
        return content
