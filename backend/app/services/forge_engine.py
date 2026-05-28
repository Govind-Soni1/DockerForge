"""
DockerForge — Forge Engine
Orchestrates the complete 10-step verification pipeline:
Clone → Analyze → Port Discover → Generate → Build → Parse Errors →
Fix → Retry → Run → Health Check → Cleanup

This is the CORE of the assignment — the agentic AI loop.
"""

import time
from datetime import datetime

from app.config import get_settings
from app.models.schemas import (
    AnalysisResult,
    RetryAttempt,
    JobStage,
    LogLevel,
)
from app.services.job_manager import job_manager
from app.services.repo_analyzer import RepoAnalyzer
from app.services.ai_generator import AIGenerator
from app.services.docker_service import DockerService
from app.services.error_parser import parse_build_error


async def _log(job_id: str, msg: str, level: str = LogLevel.INFO, stage: str = "", retry: int = 0):
    """Shortcut for structured logging."""
    await job_manager.append_log(job_id, msg, level=level, stage=stage, retry_num=retry)


async def run_forge_pipeline(job_id: str, github_url: str):
    """
    Execute the full DockerForge pipeline.
    This runs as a background task — the API returns the job_id immediately.
    """
    settings = get_settings()
    analyzer = RepoAnalyzer()
    generator = AIGenerator()
    docker = DockerService()

    analysis: AnalysisResult | None = None
    clone_path: str | None = None
    image_tag: str | None = None
    container_name: str | None = None

    try:
        # =====================================================================
        # Step 1: Clone Repository
        # =====================================================================
        await job_manager.update_stage(job_id, JobStage.CLONING)
        await _log(job_id, f"📦 Step 1: Cloning {github_url}...", LogLevel.STEP, "clone")

        analysis = analyzer.clone_and_analyze(github_url)
        clone_path = analysis.clone_path

        await _log(
            job_id,
            f"✅ Cloned '{analysis.repo_name}' — {len(analysis.structure)} files found",
            LogLevel.SUCCESS, "clone"
        )

        # =====================================================================
        # Step 2: Analyze Framework
        # =====================================================================
        await job_manager.update_stage(job_id, JobStage.ANALYZING)
        await _log(job_id, f"🔍 Step 2: Analyzing project structure...", LogLevel.STEP, "analyze")
        await _log(
            job_id,
            f"✅ Detected: {analysis.language}/{analysis.framework} "
            f"(confidence: {analysis.confidence:.0%})",
            LogLevel.SUCCESS, "analyze"
        )
        await _log(
            job_id,
            f"🔌 Port detected: {analysis.detected_port}",
            LogLevel.INFO, "analyze"
        )

        # =====================================================================
        # Step 3-7: Generate → Build → Retry Loop
        # =====================================================================
        dockerfile = None
        build_result = None
        max_retries = settings.MAX_RETRIES

        for attempt in range(1, max_retries + 1):
            # --- Step 3: Generate / Fix Dockerfile ---
            if attempt == 1:
                await job_manager.update_stage(job_id, JobStage.GENERATING)
                await _log(
                    job_id,
                    f"🤖 Step 3: Generating Dockerfile with AI (attempt {attempt}/{max_retries})...",
                    LogLevel.STEP, "generate", attempt
                )
                dockerfile = generator.generate(analysis)
            else:
                await job_manager.update_stage(job_id, JobStage.RETRYING)
                await _log(
                    job_id,
                    f"🔧 Step 6: AI is analyzing error and fixing Dockerfile "
                    f"(attempt {attempt}/{max_retries})...",
                    LogLevel.STEP, "retry", attempt
                )
                # Parse the build error structurally
                error_summary = parse_build_error(
                    build_result["stdout"], build_result["stderr"]
                )
                await _log(
                    job_id,
                    f"📋 Error classified as: {error_summary.category}",
                    LogLevel.WARNING, "retry", attempt
                )
                dockerfile = generator.fix(dockerfile, error_summary, analysis)

            await _log(job_id, "📄 Dockerfile generated.", LogLevel.SUCCESS, "generate", attempt)

            # --- Step 4/7: Docker Build ---
            await job_manager.update_stage(job_id, JobStage.BUILDING)
            await _log(
                job_id,
                f"🔨 Step 4: Running docker build (attempt {attempt}/{max_retries})...",
                LogLevel.STEP, "build", attempt
            )

            build_start = time.time()
            build_result = docker.build(dockerfile, clone_path)
            build_duration = time.time() - build_start

            if build_result["success"]:
                image_tag = build_result["image_tag"]
                await _log(
                    job_id,
                    f"✅ Docker build succeeded in {build_duration:.1f}s!",
                    LogLevel.SUCCESS, "build", attempt
                )

                # Record successful attempt
                await job_manager.add_retry(
                    job_id,
                    RetryAttempt(
                        attempt=attempt,
                        dockerfile=dockerfile,
                        error_summary="",
                        error_category="",
                        status="success",
                        duration_seconds=round(build_duration, 2),
                        timestamp=datetime.utcnow().isoformat(),
                    ),
                )
                break
            else:
                # Parse error for logging
                error_summary = parse_build_error(
                    build_result["stdout"], build_result["stderr"]
                )
                stderr_excerpt = build_result["stderr"][-500:] if build_result["stderr"] else ""
                await _log(
                    job_id,
                    f"❌ Build failed (attempt {attempt}): {error_summary.category}\n"
                    f"{stderr_excerpt}",
                    LogLevel.ERROR, "build", attempt
                )

                # Record failed attempt
                await job_manager.add_retry(
                    job_id,
                    RetryAttempt(
                        attempt=attempt,
                        dockerfile=dockerfile,
                        error_summary=error_summary.category + ": " +
                            (error_summary.relevant_lines[0] if error_summary.relevant_lines else "Unknown"),
                        error_category=error_summary.category,
                        status="failed",
                        duration_seconds=round(build_duration, 2),
                        timestamp=datetime.utcnow().isoformat(),
                    ),
                )

        # Check if all retries exhausted
        if not build_result or not build_result["success"]:
            await _log(
                job_id,
                "🚨 All retry attempts exhausted. Build could not be completed.",
                LogLevel.ERROR, "build"
            )
            await job_manager.set_result(
                job_id,
                status=JobStage.FAILED,
                dockerfile=dockerfile,
                analysis=analysis,
                build_success=False,
                error="All build attempts failed",
            )
            return

        # =====================================================================
        # Step 8: Run Container
        # =====================================================================
        await job_manager.update_stage(job_id, JobStage.RUNNING)
        await _log(
            job_id,
            "🚀 Step 8: Starting container...",
            LogLevel.STEP, "run"
        )

        run_result = docker.run(image_tag, analysis.detected_port)
        allocated_port = run_result.get("host_port", analysis.detected_port)

        if not run_result["success"]:
            await _log(
                job_id,
                f"⚠️ Container failed to start: {run_result['error']}",
                LogLevel.WARNING, "run"
            )
            await job_manager.set_result(
                job_id,
                status=JobStage.SUCCESS,  # Build succeeded even if run has issues
                dockerfile=dockerfile,
                analysis=analysis,
                build_success=True,
                run_success=False,
                error=f"Container start failed: {run_result['error']}",
            )
            return

        await _log(
            job_id,
            f"✅ Container started internally on port {analysis.detected_port} (mapped to host port {allocated_port})",
            LogLevel.SUCCESS, "run"
        )

        container_name = f"dockerforge-run-{run_result['container_id'][:8]}" if run_result['container_id'] else None

        # =====================================================================
        # Step 9: Health Check
        # =====================================================================
        await job_manager.update_stage(job_id, JobStage.HEALTH_CHECK)
        await _log(
            job_id,
            f"🏥 Step 9: Running health checks on host port {allocated_port}...",
            LogLevel.STEP, "health_check"
        )

        # Get the actual container name from tracked containers
        actual_container_name = docker._containers[-1] if docker._containers else None
        if actual_container_name:
            health = docker.health_check(actual_container_name, allocated_port)

            if health["healthy"]:
                http_info = ""
                if health["http_status"]:
                    http_info = f" (HTTP {health['http_status']}, {health['response_time']}s)"
                await _log(
                    job_id,
                    f"✅ Container is healthy{http_info}",
                    LogLevel.SUCCESS, "health_check"
                )
            else:
                await _log(
                    job_id,
                    f"⚠️ Health check: container {'running' if health['running'] else 'stopped'}",
                    LogLevel.WARNING, "health_check"
                )
                if health["logs"]:
                    await _log(
                        job_id,
                        f"📋 Container logs:\n{health['logs'][-500:]}",
                        LogLevel.INFO, "health_check"
                    )
        else:
            health = {"healthy": False, "running": False}

        # =====================================================================
        # Step 10: Done
        # =====================================================================
        await _log(
            job_id,
            "🎉 DockerForge pipeline complete! Working Dockerfile is ready.",
            LogLevel.SUCCESS, "complete"
        )

        await job_manager.set_result(
            job_id,
            status=JobStage.SUCCESS,
            dockerfile=dockerfile,
            analysis=analysis,
            build_success=True,
            run_success=run_result["success"],
            healthy=health.get("healthy", False),
        )

    except ValueError as e:
        # Validation errors (bad URL, repo too large, etc.)
        await _log(job_id, f"❌ Error: {e}", LogLevel.ERROR, "error")
        await job_manager.set_result(
            job_id,
            status=JobStage.FAILED,
            dockerfile=None,
            analysis=analysis,
            error=str(e),
        )
    except Exception as e:
        # Unexpected errors
        await _log(job_id, f"💥 Unexpected error: {e}", LogLevel.ERROR, "error")
        await job_manager.set_result(
            job_id,
            status=JobStage.FAILED,
            dockerfile=None,
            analysis=analysis,
            error=str(e),
        )
    finally:
        # =====================================================================
        # Cleanup — ALWAYS runs (success, failure, or timeout)
        # =====================================================================
        await job_manager.update_stage(job_id, JobStage.CLEANUP)
        if settings.CLEANUP_ON_COMPLETE:
            await _log(job_id, "🧹 Cleaning up resources...", LogLevel.INFO, "cleanup")
            docker.cleanup_all()
            if clone_path:
                analyzer.cleanup(clone_path)
