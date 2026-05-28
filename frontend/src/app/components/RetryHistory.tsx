"use client";

import React, { useState } from "react";

interface RetryAttempt {
  attempt: number;
  dockerfile: string;
  error_summary: string;
  error_category: string;
  status: string;
  duration_seconds: number;
  timestamp: string;
}

interface RetryHistoryProps {
  retries: RetryAttempt[];
}

export default function RetryHistory({ retries }: RetryHistoryProps) {
  const [expanded, setExpanded] = useState<number | null>(null);

  if (retries.length === 0) return null;

  return (
    <div className="card">
      <h3 className="text-sm font-semibold text-[var(--text-secondary)] mb-3">
        🔄 Retry History ({retries.length} attempt{retries.length > 1 ? "s" : ""})
      </h3>
      <div className="space-y-2">
        {retries.map((retry) => (
          <div
            key={retry.attempt}
            className="border rounded-lg overflow-hidden"
            style={{
              borderColor:
                retry.status === "success"
                  ? "var(--accent-green)"
                  : "var(--border-subtle)",
            }}
          >
            {/* Header */}
            <button
              className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-[var(--bg-card-hover)] transition-colors"
              onClick={() =>
                setExpanded(expanded === retry.attempt ? null : retry.attempt)
              }
            >
              <div className="flex items-center gap-3">
                <span className="text-sm font-medium text-[var(--text-primary)]">
                  Attempt {retry.attempt}
                </span>
                <span
                  className="text-xs px-2 py-0.5 rounded-full font-medium"
                  style={{
                    backgroundColor:
                      retry.status === "success"
                        ? "rgba(34,197,94,0.15)"
                        : "rgba(239,68,68,0.15)",
                    color:
                      retry.status === "success"
                        ? "var(--accent-green)"
                        : "var(--accent-red)",
                  }}
                >
                  {retry.status === "success" ? "✅ Success" : "❌ Failed"}
                </span>
                {retry.error_category && (
                  <span className="text-xs text-[var(--text-muted)]">
                    {retry.error_category}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                <span>{retry.duration_seconds.toFixed(1)}s</span>
                <svg
                  className={`w-4 h-4 transition-transform ${expanded === retry.attempt ? "rotate-180" : ""}`}
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M19 9l-7 7-7-7"
                  />
                </svg>
              </div>
            </button>

            {/* Expanded content */}
            {expanded === retry.attempt && (
              <div className="px-4 pb-4 border-t border-[var(--border-subtle)]">
                {retry.error_summary && (
                  <div className="mt-3">
                    <p className="text-xs font-medium text-[var(--text-secondary)] mb-1">
                      Error Summary:
                    </p>
                    <p className="text-xs text-[var(--accent-red)] bg-[var(--bg-terminal)] p-2 rounded">
                      {retry.error_summary}
                    </p>
                  </div>
                )}
                <div className="mt-3">
                  <p className="text-xs font-medium text-[var(--text-secondary)] mb-1">
                    Generated Dockerfile:
                  </p>
                  <pre className="text-xs text-[var(--text-primary)] bg-[var(--bg-terminal)] p-3 rounded overflow-x-auto whitespace-pre font-[var(--font-mono)]">
                    {retry.dockerfile}
                  </pre>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
