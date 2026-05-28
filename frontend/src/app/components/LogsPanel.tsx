"use client";

import React, { useEffect, useRef } from "react";

export interface LogEntry {
  timestamp: string;
  stage: string;
  retry_num: number;
  level: string;
  message: string;
}

interface LogsPanelProps {
  logs: LogEntry[];
  title?: string;
}

const LEVEL_CLASS: Record<string, string> = {
  success: "log-success",
  error: "log-error",
  warning: "log-warning",
  info: "log-info",
  step: "log-step",
};

export default function LogsPanel({
  logs,
  title = "Build Logs",
}: LogsPanelProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on new logs
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  const formatTime = (ts: string): string => {
    try {
      const d = new Date(ts);
      return d.toLocaleTimeString("en-US", { hour12: false });
    } catch {
      return "";
    }
  };

  return (
    <div className="card">
      <h3 className="text-sm font-semibold text-[var(--text-secondary)] mb-3">
        📋 {title}
      </h3>
      <div className="terminal" ref={scrollRef} id="logs-panel">
        {logs.length === 0 ? (
          <div className="text-[var(--text-muted)] text-center py-8">
            Waiting for pipeline to start...
          </div>
        ) : (
          logs.map((log, i) => (
            <div key={i} className="flex">
              <span className="log-timestamp">{formatTime(log.timestamp)}</span>
              <span className={LEVEL_CLASS[log.level] || "log-info"}>
                {log.message}
              </span>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
