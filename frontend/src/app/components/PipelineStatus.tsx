"use client";

import React from "react";

interface PipelineStatusProps {
  currentStage: string;
}

const STAGES = [
  { key: "cloning", label: "Clone", icon: "📦" },
  { key: "analyzing", label: "Analyze", icon: "🔍" },
  { key: "generating", label: "Generate", icon: "🤖" },
  { key: "building", label: "Build", icon: "🔨" },
  { key: "running", label: "Run", icon: "🚀" },
  { key: "success", label: "Done", icon: "✅" },
];

const STAGE_ORDER = STAGES.map((s) => s.key);

// Map sub-stages to their parent stage
const STAGE_MAP: Record<string, string> = {
  queued: "",
  cloning: "cloning",
  analyzing: "analyzing",
  generating: "generating",
  building: "building",
  retrying: "building",
  running: "running",
  health_check: "running",
  cleanup: "running",
  success: "success",
  failed: "building",
};

export default function PipelineStatus({ currentStage }: PipelineStatusProps) {
  const mappedStage = STAGE_MAP[currentStage] || "";
  const currentIndex = STAGE_ORDER.indexOf(mappedStage);
  const isFailed = currentStage === "failed";

  return (
    <div className="card">
      <h3 className="text-sm font-semibold text-[var(--text-secondary)] mb-4">
        Pipeline Progress
      </h3>
      <div className="flex items-center justify-between gap-1">
        {STAGES.map((stage, index) => {
          const isCompleted = currentIndex > index;
          const isActive = currentIndex === index;
          const isFailedStage = isFailed && isActive;

          let dotColor = "var(--text-muted)";
          let textColor = "var(--text-muted)";
          let lineColor = "var(--border-subtle)";

          if (isCompleted) {
            dotColor = "var(--accent-green)";
            textColor = "var(--accent-green)";
            lineColor = "var(--accent-green)";
          } else if (isActive && !isFailedStage) {
            dotColor = "var(--accent-blue)";
            textColor = "var(--accent-blue)";
          } else if (isFailedStage) {
            dotColor = "var(--accent-red)";
            textColor = "var(--accent-red)";
          }

          return (
            <React.Fragment key={stage.key}>
              <div className="flex flex-col items-center gap-1.5 min-w-[50px]">
                <div
                  className={`w-3 h-3 rounded-full ${isActive && !isFailedStage ? "pulse-running" : ""}`}
                  style={{ backgroundColor: dotColor }}
                />
                <span
                  className="text-[10px] font-medium text-center"
                  style={{ color: textColor }}
                >
                  {stage.icon} {stage.label}
                </span>
              </div>
              {index < STAGES.length - 1 && (
                <div
                  className="flex-1 h-[2px] rounded-full"
                  style={{
                    backgroundColor: isCompleted ? lineColor : "var(--border-subtle)",
                  }}
                />
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
