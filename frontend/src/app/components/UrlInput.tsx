"use client";

import React, { useState } from "react";

interface UrlInputProps {
  onSubmit: (url: string) => void;
  disabled: boolean;
}

const GITHUB_URL_REGEX =
  /^https:\/\/github\.com\/[\w\-\.]+\/[\w\-\.]+(?:\.git)?$/;

export default function UrlInput({ onSubmit, disabled }: UrlInputProps) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");

  const validate = (value: string): boolean => {
    if (!value.trim()) {
      setError("");
      return false;
    }
    if (!GITHUB_URL_REGEX.test(value.trim())) {
      setError("Enter a valid GitHub URL: https://github.com/owner/repo");
      return false;
    }
    setError("");
    return true;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (validate(url) && !disabled) {
      onSubmit(url.trim());
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") {
      handleSubmit(e);
    }
  };

  const isValid = GITHUB_URL_REGEX.test(url.trim());

  return (
    <div className="card">
      <h2 className="text-base font-semibold mb-3 text-[var(--text-primary)]">
        🔗 Enter a Public GitHub Repository URL
      </h2>
      <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
        <div className="flex-1">
          <input
            type="text"
            className="input-dark"
            placeholder="https://github.com/username/repository"
            value={url}
            onChange={(e) => {
              setUrl(e.target.value);
              if (error) validate(e.target.value);
            }}
            onKeyDown={handleKeyDown}
            disabled={disabled}
            id="github-url-input"
            aria-label="GitHub repository URL"
          />
          {error && (
            <p className="text-xs text-[var(--accent-red)] mt-1.5">{error}</p>
          )}
        </div>
        <button
          type="submit"
          className="btn-primary flex items-center justify-center gap-2 whitespace-nowrap min-w-[160px]"
          disabled={disabled || !isValid}
          id="generate-button"
        >
          {disabled ? (
            <>
              <svg
                className="w-4 h-4 animate-spin"
                viewBox="0 0 24 24"
                fill="none"
                aria-hidden="true"
              >
                <circle
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeDasharray="31 31"
                />
              </svg>
              Processing...
            </>
          ) : (
            <>🚀 Generate Dockerfile</>
          )}
        </button>
      </form>
    </div>
  );
}
