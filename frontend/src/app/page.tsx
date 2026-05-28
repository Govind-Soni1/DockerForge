"use client";

import React, { useState, useCallback, useRef } from "react";
import Header from "./components/Header";
import UrlInput from "./components/UrlInput";
import StatusBadge from "./components/StatusBadge";
import PipelineStatus from "./components/PipelineStatus";
import LogsPanel, { LogEntry } from "./components/LogsPanel";
import RetryHistory from "./components/RetryHistory";
import DockerfileViewer from "./components/DockerfileViewer";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface RetryAttempt {
  attempt: number;
  dockerfile: string;
  error_summary: string;
  error_category: string;
  status: string;
  duration_seconds: number;
  timestamp: string;
}

interface AnalysisInfo {
  repo_name: string;
  language: string;
  framework: string;
  confidence: number;
  detected_port: number;
}

export default function Home() {
  const [status, setStatus] = useState("idle");
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [retries, setRetries] = useState<RetryAttempt[]>([]);
  const [dockerfile, setDockerfile] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisInfo | null>(null);
  const [error, setError] = useState("");
  const [buildSuccess, setBuildSuccess] = useState(false);
  const [runSuccess, setRunSuccess] = useState(false);
  const [healthy, setHealthy] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);

  const handleSubmit = useCallback(
    async (githubUrl: string) => {
      // Reset state
      setStatus("queued");
      setLogs([]);
      setRetries([]);
      setDockerfile("");
      setAnalysis(null);
      setError("");
      setBuildSuccess(false);
      setRunSuccess(false);
      setHealthy(false);

      // Close any existing SSE connection
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }

      try {
        // Submit the job
        const response = await fetch(`${API_URL}/api/forge`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ github_url: githubUrl }),
        });

        if (!response.ok) {
          const errData = await response.json().catch(() => ({}));
          throw new Error(
            errData.detail || `HTTP ${response.status}: Failed to start job`
          );
        }

        const data = await response.json();
        const jobId = data.job_id;

        // Subscribe to SSE stream
        const eventSource = new EventSource(
          `${API_URL}/api/stream/${jobId}`
        );
        eventSourceRef.current = eventSource;

        eventSource.addEventListener("log", (event) => {
          try {
            const logEntry: LogEntry = JSON.parse(event.data);
            setLogs((prev) => [...prev, logEntry]);
            if (logEntry.stage) {
              setStatus(logEntry.stage);
            }
          } catch {
            // Ignore parse errors
          }
        });

        eventSource.addEventListener("complete", (event) => {
          try {
            const result = JSON.parse(event.data);
            setStatus(result.status);
            setDockerfile(result.dockerfile || "");
            setBuildSuccess(result.build_success || false);
            setRunSuccess(result.run_success || false);
            setHealthy(result.healthy || false);
            setError(result.error || "");

            if (result.retries) {
              setRetries(result.retries);
            }
            if (result.analysis) {
              setAnalysis(result.analysis);
            }
          } catch {
            // Ignore
          }
          eventSource.close();
        });

        eventSource.addEventListener("error", (event) => {
          // SSE error — try polling fallback
          eventSource.close();
          pollJobStatus(jobId);
        });

        eventSource.onerror = () => {
          eventSource.close();
          pollJobStatus(jobId);
        };
      } catch (err) {
        setStatus("failed");
        setError(
          err instanceof Error ? err.message : "Failed to connect to API"
        );
      }
    },
    []
  );

  // Polling fallback if SSE fails
  const pollJobStatus = async (jobId: string) => {
    const maxAttempts = 120; // 2 minutes at 1s intervals
    for (let i = 0; i < maxAttempts; i++) {
      try {
        const resp = await fetch(`${API_URL}/api/status/${jobId}`);
        if (!resp.ok) break;
        const job = await resp.json();

        setStatus(job.status);
        setLogs(job.logs || []);

        if (
          job.status === "success" ||
          job.status === "failed"
        ) {
          setDockerfile(job.dockerfile || "");
          setRetries(job.retries || []);
          setBuildSuccess(job.build_success || false);
          setRunSuccess(job.run_success || false);
          setHealthy(job.healthy || false);
          setError(job.error || "");
          if (job.analysis) setAnalysis(job.analysis);
          break;
        }
      } catch {
        // Retry
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
  };

  const isProcessing = ![
    "idle",
    "success",
    "failed",
  ].includes(status);

  return (
    <div className="min-h-screen flex flex-col">
      <Header />

      <main className="flex-1 max-w-6xl mx-auto w-full px-6 py-8 space-y-6">
        {/* URL Input */}
        <UrlInput onSubmit={handleSubmit} disabled={isProcessing} />

        {/* Status + Pipeline (only show after starting) */}
        {status !== "idle" && (
          <>
            <div className="flex items-center justify-between">
              <StatusBadge status={status} />
              {analysis && (
                <div className="text-xs text-[var(--text-muted)] flex items-center gap-4">
                  <span>
                    📦 {analysis.repo_name}
                  </span>
                  <span>
                    🔍 {analysis.language}/{analysis.framework} ({Math.round(analysis.confidence * 100)}%)
                  </span>
                  <span>
                    🔌 Port {analysis.detected_port}
                  </span>
                </div>
              )}
            </div>

            <PipelineStatus currentStage={status} />
          </>
        )}

        {/* Build Logs */}
        {logs.length > 0 && <LogsPanel logs={logs} title="Build Logs" />}

        {/* Error display */}
        {error && status === "failed" && (
          <div className="card border-[var(--accent-red)]">
            <h3 className="text-sm font-semibold text-[var(--accent-red)] mb-2">
              ❌ Pipeline Failed
            </h3>
            <p className="text-sm text-[var(--text-secondary)]">{error}</p>
          </div>
        )}

        {/* Retry History */}
        {retries.length > 0 && <RetryHistory retries={retries} />}

        {/* Final Dockerfile */}
        {dockerfile && <DockerfileViewer dockerfile={dockerfile} />}

        {/* Success Summary */}
        {status === "success" && (
          <div className="card border-[var(--accent-green)]">
            <h3 className="text-sm font-semibold text-[var(--accent-green)] mb-3">
              🎉 DockerForge Complete
            </h3>
            <div className="grid grid-cols-3 gap-4 text-sm">
              <div className="flex items-center gap-2">
                <span>{buildSuccess ? "✅" : "❌"}</span>
                <span className="text-[var(--text-secondary)]">
                  Docker Build
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span>{runSuccess ? "✅" : "⚠️"}</span>
                <span className="text-[var(--text-secondary)]">
                  Container Run
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span>{healthy ? "✅" : "⚠️"}</span>
                <span className="text-[var(--text-secondary)]">
                  Health Check
                </span>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-[var(--border-subtle)] py-4">
        <p className="text-center text-xs text-[var(--text-muted)]">
          DockerForge — AI-Powered Dockerfile Generator • Built with Next.js + FastAPI + GPT-4o
        </p>
      </footer>
    </div>
  );
}
