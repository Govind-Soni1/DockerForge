"use client";

import React from "react";

interface StatusBadgeProps {
  status: string;
}

const STATUS_CONFIG: Record<
  string,
  { label: string; color: string; pulse: boolean }
> = {
  idle: { label: "Ready", color: "var(--text-muted)", pulse: false },
  queued: { label: "Queued", color: "var(--text-secondary)", pulse: true },
  cloning: { label: "Cloning", color: "var(--accent-blue)", pulse: true },
  analyzing: { label: "Analyzing", color: "var(--accent-blue)", pulse: true },
  generating: { label: "Generating", color: "var(--accent-purple)", pulse: true },
  building: { label: "Building", color: "var(--accent-yellow)", pulse: true },
  retrying: { label: "Retrying", color: "var(--accent-yellow)", pulse: true },
  running: { label: "Running", color: "var(--accent-cyan)", pulse: true },
  health_check: { label: "Health Check", color: "var(--accent-cyan)", pulse: true },
  cleanup: { label: "Cleaning Up", color: "var(--text-secondary)", pulse: true },
  success: { label: "Success", color: "var(--accent-green)", pulse: false },
  failed: { label: "Failed", color: "var(--accent-red)", pulse: false },
};

export default function StatusBadge({ status }: StatusBadgeProps) {
  const config = STATUS_CONFIG[status] || STATUS_CONFIG.idle;

  return (
    <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium border"
      style={{
        borderColor: config.color,
        color: config.color,
        backgroundColor: `color-mix(in srgb, ${config.color} 10%, transparent)`,
      }}
    >
      <span
        className={`w-2 h-2 rounded-full ${config.pulse ? "pulse-running" : ""}`}
        style={{ backgroundColor: config.color }}
      />
      {config.label}
    </span>
  );
}
