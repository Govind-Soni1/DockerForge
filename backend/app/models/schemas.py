"""
DockerForge — Pydantic Schemas
Request/response models for all API endpoints, job tracking, and pipeline state.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum
from typing import Optional


# =============================================================================
# Enums
# =============================================================================

class JobStage(str, Enum):
    QUEUED = "queued"
    CLONING = "cloning"
    ANALYZING = "analyzing"
    GENERATING = "generating"
    BUILDING = "building"
    RETRYING = "retrying"
    RUNNING = "running"
    HEALTH_CHECK = "health_check"
    CLEANUP = "cleanup"
    SUCCESS = "success"
    FAILED = "failed"


class LogLevel(str, Enum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    STEP = "step"


# =============================================================================
# Framework Detection
# =============================================================================

class DetectionResult(BaseModel):
    """Result of repository framework detection."""
    language: str = ""
    framework: str = ""
    confidence: float = Field(0.0, ge=0.0, le=1.0)


# =============================================================================
# Retry Tracking
# =============================================================================

class RetryAttempt(BaseModel):
    """Record of a single build retry attempt."""
    attempt: int
    dockerfile: str
    error_summary: str = ""
    error_category: str = ""
    status: str = "failed"  # "success" | "failed"
    duration_seconds: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


# =============================================================================
# Log Entry
# =============================================================================

class LogEntry(BaseModel):
    """Single structured log line."""
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    stage: str = ""
    retry_num: int = 0
    level: str = "info"
    message: str = ""


# =============================================================================
# Analysis
# =============================================================================

class AnalyzeRequest(BaseModel):
    github_url: str = Field(..., description="Public GitHub repository URL")


class AnalysisResult(BaseModel):
    """Full result of repository analysis."""
    repo_name: str = ""
    clone_path: str = ""
    language: str = ""
    framework: str = ""
    confidence: float = 0.0
    detected_port: int = 3000
    structure: list[str] = Field(default_factory=list)
    key_files: dict[str, str] = Field(default_factory=dict)


class AnalyzeResponse(BaseModel):
    success: bool
    analysis: Optional[AnalysisResult] = None
    error: str = ""


# =============================================================================
# Generate
# =============================================================================

class GenerateRequest(BaseModel):
    analysis: AnalysisResult


class GenerateResponse(BaseModel):
    success: bool
    dockerfile: str = ""
    error: str = ""


# =============================================================================
# Build
# =============================================================================

class BuildRequest(BaseModel):
    dockerfile: str
    repo_path: str


class BuildResponse(BaseModel):
    success: bool
    stdout: str = ""
    stderr: str = ""
    duration_seconds: float = 0.0
    image_tag: str = ""


# =============================================================================
# Run
# =============================================================================

class RunRequest(BaseModel):
    image_tag: str
    port: int = 3000


class RunResponse(BaseModel):
    success: bool
    container_id: str = ""
    logs: str = ""
    http_status: Optional[int] = None
    healthy: bool = False


# =============================================================================
# Forge (Full Pipeline)
# =============================================================================

class ForgeRequest(BaseModel):
    github_url: str = Field(..., description="Public GitHub repository URL")


class ForgeResponse(BaseModel):
    job_id: str


# =============================================================================
# Job Status
# =============================================================================

class JobStatus(BaseModel):
    """Complete state of a forge job."""
    job_id: str
    status: str = JobStage.QUEUED
    stage: str = JobStage.QUEUED
    github_url: str = ""
    logs: list[LogEntry] = Field(default_factory=list)
    retries: list[RetryAttempt] = Field(default_factory=list)
    dockerfile: Optional[str] = None
    analysis: Optional[AnalysisResult] = None
    build_success: bool = False
    run_success: bool = False
    healthy: bool = False
    error: str = ""
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    completed_at: Optional[str] = None
