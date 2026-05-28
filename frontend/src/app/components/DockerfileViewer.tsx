"use client";

import React, { useState } from "react";

interface DockerfileViewerProps {
  dockerfile: string;
}

const DOCKER_INSTRUCTIONS = new Set([
  "FROM",
  "RUN",
  "CMD",
  "LABEL",
  "MAINTAINER",
  "EXPOSE",
  "ENV",
  "ADD",
  "COPY",
  "ENTRYPOINT",
  "VOLUME",
  "USER",
  "WORKDIR",
  "ARG",
  "ONBUILD",
  "STOPSIGNAL",
  "HEALTHCHECK",
  "SHELL",
]);

export default function DockerfileViewer({ dockerfile }: DockerfileViewerProps) {
  const [copied, setCopied] = useState(false);

  if (!dockerfile) return null;

  const lines = dockerfile.split("\n");

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(dockerfile);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback
      const ta = document.createElement("textarea");
      ta.value = dockerfile;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleDownload = () => {
    const blob = new Blob([dockerfile], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "Dockerfile";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="card">
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-[var(--text-secondary)]">
          📄 Generated Dockerfile
        </h3>
        <div className="flex gap-2">
          <button
            onClick={handleCopy}
            className="text-xs px-3 py-1.5 rounded-md bg-[var(--bg-terminal)] border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[var(--accent-blue)] transition-colors"
            id="copy-dockerfile-btn"
          >
            {copied ? "✅ Copied!" : "📋 Copy"}
          </button>
          <button
            onClick={handleDownload}
            className="text-xs px-3 py-1.5 rounded-md bg-[var(--bg-terminal)] border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[var(--accent-blue)] transition-colors"
            id="download-dockerfile-btn"
          >
            ⬇️ Download
          </button>
        </div>
      </div>

      {/* Dockerfile Content */}
      <div className="dockerfile-viewer" id="dockerfile-viewer">
        {lines.map((line, i) => {
          const trimmed = line.trim();
          const firstWord = trimmed.split(/\s+/)[0]?.toUpperCase();
          const isComment = trimmed.startsWith("#");
          const isInstruction =
            !isComment && DOCKER_INSTRUCTIONS.has(firstWord || "");

          return (
            <div key={i} className="flex">
              <span className="line-number">{i + 1}</span>
              <span
                className={
                  isComment
                    ? "comment"
                    : isInstruction
                      ? "instruction"
                      : ""
                }
              >
                {line || " "}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
