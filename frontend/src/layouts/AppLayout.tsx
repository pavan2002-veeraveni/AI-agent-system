import React from 'react';
import { Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Activity, Cpu } from 'lucide-react';
import { api } from '../services/api';
import { ErrorBoundary } from '../components/common/ErrorBoundary';

export const AppLayout: React.FC = () => {
  const { data: systemInfo } = useQuery({
    queryKey: ['system-info'],
    queryFn: api.getSystemInfo,
    staleTime: 30000,
  });

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-canvas text-slate-100">
      <header className="z-30 flex h-14 shrink-0 items-center justify-between border-b border-borderline bg-surface/90 px-4 backdrop-blur lg:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/20 text-accent">
            <Cpu className="h-4 w-4" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-sm font-semibold text-white">AI Assistant</span>
            <span className="hidden text-[11px] text-slate-400 sm:inline">L0 / L1 Interface</span>
          </div>
        </div>

        <div className="flex items-center gap-3 text-xs">
          <span className="hidden items-center gap-1.5 rounded-full border border-borderline bg-panel px-2.5 py-0.5 text-[11px] text-slate-200 sm:inline-flex">
            <Activity className="h-3 w-3 text-emerald-400" />
            {systemInfo?.llm_provider || 'connecting...'}
            {systemInfo?.llm_model && (
              <span className="text-slate-500">· {systemInfo.llm_model}</span>
            )}
          </span>
          <span className="text-slate-400">
            DB:{' '}
            <span className="font-mono text-slate-200">
              {systemInfo?.database_dialect || '—'}
            </span>
          </span>
          {systemInfo && !systemInfo.has_live_llm_credentials && (
            <span className="hidden rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-medium text-amber-300 sm:inline-flex">
              Demo-Fallback LLM Mode
            </span>
          )}
        </div>
      </header>

      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-[1440px] p-4 sm:p-6 lg:p-8">
          <ErrorBoundary>
            <Outlet />
          </ErrorBoundary>
        </div>
      </main>
    </div>
  );
};
