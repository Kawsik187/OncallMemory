import React from 'react';
import { ShieldCheck } from 'lucide-react';
import type { HealthStatus, SourceMode } from '../types';

interface HeaderProps {
  health: HealthStatus | null;
  level: 1 | 2;
  onLevelChange: (lvl: 1 | 2) => void;
  sourceMode: SourceMode;
  onSourceModeChange: (mode: SourceMode) => void;
}

export const Header: React.FC<HeaderProps> = ({
  health,
  level,
  onLevelChange,
  sourceMode,
  onSourceModeChange,
}) => {
  const modelLabel = health
    ? health.model_mode === 'groq'
      ? `Groq (${health.llm_model})`
      : 'Deterministic'
    : 'Offline';

  return (
    <header className="sticky top-0 z-30 border-b border-[rgba(237,237,237,0.08)] bg-[#0f0f10]">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-2.5">
          <img
            src="/favicon.svg"
            alt=""
            width={24}
            height={24}
            className="h-6 w-6 shrink-0"
          />
          <div className="flex flex-col leading-tight">
            <span className="text-[15px] font-semibold text-[#ededed]">
              OnCall Memory
            </span>
            <span className="text-[12px] text-[#a1a1a6]">
              Adaptive incident investigation
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Investigation level"
            className="inline-flex rounded-md border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-0.5"
          >
            <button
              type="button"
              onClick={() => onLevelChange(1)}
              aria-pressed={level === 1}
              className={`rounded px-2.5 py-1 text-[12px] font-medium transition-colors ${
                level === 1
                  ? 'bg-[#232325] text-[#ededed]'
                  : 'text-[#a1a1a6] hover:text-[#ededed]'
              }`}
            >
              Level 1
            </button>
            <button
              type="button"
              onClick={() => onLevelChange(2)}
              aria-pressed={level === 2}
              className={`rounded px-2.5 py-1 text-[12px] font-medium transition-colors ${
                level === 2
                  ? 'bg-[#232325] text-[#ededed]'
                  : 'text-[#a1a1a6] hover:text-[#ededed]'
              }`}
            >
              Level 2
            </button>
          </div>

          <label className="sr-only" htmlFor="header-source-mode">
            Source mode
          </label>
          <select
            id="header-source-mode"
            value={sourceMode}
            onChange={(e) => onSourceModeChange(e.target.value as SourceMode)}
            className="rounded-md border border-[rgba(237,237,237,0.08)] bg-[#19191b] px-2.5 py-1.5 text-[12px] font-medium text-[#ededed]"
          >
            <option value="replay">Replay (keyless)</option>
            <option value="live_demo">Live demo (synthetic)</option>
            <option value="connected">Connected (GCP Logging)</option>
          </select>

          <span
            className="hidden items-center gap-1.5 rounded-md border border-[rgba(237,237,237,0.08)] bg-[#19191b] px-2.5 py-1.5 text-[12px] text-[#a1a1a6] sm:inline-flex"
            title="Active reasoning engine"
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                health?.status === 'online' ? 'bg-[#4cc38a]' : 'bg-[#e5484d]'
              }`}
            />
            {modelLabel}
          </span>

          <span className="inline-flex items-center gap-1.5 rounded-md border border-[rgba(76,195,138,0.28)] bg-[rgba(76,195,138,0.08)] px-2.5 py-1.5 text-[12px] font-medium text-[#4cc38a]">
            <ShieldCheck size={14} strokeWidth={1.5} aria-hidden="true" />
            Read-only
          </span>
        </div>
      </div>
    </header>
  );
};
