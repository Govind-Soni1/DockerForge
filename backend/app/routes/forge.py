"""
DockerForge — API Routes
Endpoints for the forge pipeline, SSE streaming, and standalone operations.
Rate-limited with slowapi.
"""

import asyncio
import json
from typing import AsyncGenerator

from fastapi import APIRouter, BackgroundTasks, Request, HTTPException
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.models.schemas import (
    ForgeRequest, ForgeResponse,
    AnalyzeRequest, AnalyzeResponse,
    GenerateRequest, GenerateResponse,
    BuildRequest, BuildResponse,
    RunRequest, RunResponse,
    JobStage,
)
from app.services.job_manager import job_manager
from app.services.repo_analyzer import RepoAnalyzer
from app.services.ai_generator import AIGenerator
from app.services.docker_service import DockerService
from app.services.error_parser import parse_build_error
from app.services.forge_engine import run_forge_pipeline

router = APIRouter(prefix="/api", tags=["forge"])
limiter = Limiter(key_func=get_remote_address)


# =============================================================================
# Full Pipeline — Async Job
# =============================================================================

@router.post("/forge", response_model=ForgeResponse)
@limiter.limit("5/minute")
async def forge(
    request: Request,
    body: ForgeRequest,
    background_tasks: BackgroundTasks,
):
    """
    Start the full DockerForge pipeline.
    Returns a job_id immediately — subscribe to /api/stream/{job_id} for real-time logs.
    """
    job_id = await job_manager.create_job(body.github_url)
    background_tasks.add_task(run_forge_pipeline, job_id, body.github_url)
    return ForgeResponse(job_id=job_id)


# =============================================================================
# SSE Log Stream
# =============================================================================

@router.get("/stream/{job_id}")
async def stream_logs(job_id: str):
    """
    Server-Sent Events stream for real-time pipeline logs.
    Frontend subscribes to this endpoint after receiving a job_id.
    """
    job = await job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_generator() -> AsyncGenerator[str, None]:
        last_index = 0
        while True:
            job = await job_manager.get_job(job_id)
            if not job:
                yield f"event: error\ndata: {json.dumps({'error': 'Job not found'})}\n\n"
                break

            # Send new log entries
            new_logs = job.logs[last_index:]
            for log_entry in new_logs:
                data = json.dumps(log_entry.model_dump())
                yield f"event: log\ndata: {data}\n\n"
            last_index = len(job.logs)

            # Check if job is complete
            if job.status in (JobStage.SUCCESS, JobStage.FAILED):
                # Send final result
                result = {
                    "job_id": job.job_id,
                    "status": job.status,
                    "dockerfile": job.dockerfile,
                    "build_success": job.build_success,
                    "run_success": job.run_success,
                    "healthy": job.healthy,
                    "error": job.error,
                    "retries": [r.model_dump() for r in job.retries],
                }
                if job.analysis:
                    result["analysis"] = job.analysis.model_dump()
                yield f"event: complete\ndata: {json.dumps(result)}\n\n"
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# =============================================================================
# Job Status (Polling Fallback)
# =============================================================================

@router.get("/status/{job_id}")
async def get_job_status(job_id: str):
    """Get current job status — use as a polling fallback if SSE fails."""
    job = await job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.model_dump()


# =============================================================================
# Standalone Endpoints
# =============================================================================

@router.post("/analyze", response_model=AnalyzeResponse)
@limiter.limit("10/minute")
async def analyze(request: Request, body: AnalyzeRequest):
    """Clone and analyze a GitHub repository (standalone)."""
    try:
        analyzer = RepoAnalyzer()
        result = analyzer.clone_and_analyze(body.github_url)
        return AnalyzeResponse(success=True, analysis=result)
    except ValueError as e:
        return AnalyzeResponse(success=False, error=str(e))
    except Exception as e:
        return AnalyzeResponse(success=False, error=f"Analysis failed: {e}")


@router.post("/generate", response_model=GenerateResponse)
@limiter.limit("10/minute")
async def generate(request: Request, body: GenerateRequest):
    """Generate a Dockerfile from analysis result (standalone)."""
    try:
        gen = AIGenerator()
        dockerfile = gen.generate(body.analysis)
        return GenerateResponse(success=True, dockerfile=dockerfile)
    except Exception as e:
        return GenerateResponse(success=False, error=f"Generation failed: {e}")


@router.post("/build", response_model=BuildResponse)
@limiter.limit("5/minute")
async def build(request: Request, body: BuildRequest):
    """Run docker build (standalone)."""
    try:
        docker = DockerService()
        result = docker.build(body.dockerfile, body.repo_path)
        return BuildResponse(
            success=result["success"],
            stdout=result["stdout"][-5000:],
            stderr=result["stderr"][-5000:],
            duration_seconds=result["duration_seconds"],
            image_tag=result["image_tag"],
        )
    except Exception as e:
        return BuildResponse(success=False, stderr=str(e))


@router.post("/run", response_model=RunResponse)
@limiter.limit("5/minute")
async def run(request: Request, body: RunRequest):
    """Run a docker container and health check (standalone)."""
    try:
        docker = DockerService()
        result = docker.run(body.image_tag, body.port)
        if result["success"] and docker._containers:
            health = docker.health_check(docker._containers[-1], body.port)
            return RunResponse(
                success=True,
                container_id=result["container_id"],
                logs=health.get("logs", ""),
                http_status=health.get("http_status"),
                healthy=health.get("healthy", False),
            )
        return RunResponse(
            success=result["success"],
            container_id=result.get("container_id", ""),
            logs=result.get("error", ""),
        )
    except Exception as e:
        return RunResponse(success=False, logs=str(e))
