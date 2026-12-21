import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Download, RotateCcw, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { ReplayPlan } from '../types/api';
import { EmptyState, LoadingState, PageHeader } from '../components/common/Primitives';
import { StatusBadge } from '../components/common/StatusBadge';

export const TraceViewerPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialRunId = searchParams.get('run_id');
  const [selectedRunId, setSelectedRunId] = useState<string | null>(initialRunId);
  const [replayPlan, setReplayPlan] = useState<ReplayPlan | null>(null);
  const [showJson, setShowJson] = useState(false);

  const { data: traces = [], isLoading } = useQuery({
    queryKey: ['traces'],
    queryFn: api.listTraces,
  });

  useEffect(() => {
    if (!selectedRunId && traces.length > 0) {
      setSelectedRunId(traces[0].run_id);
    }
  }, [selectedRunId, traces]);

  const { data: detail } = useQuery({
    queryKey: ['trace-detail', selectedRunId],
    queryFn: () => api.getTrace(selectedRunId!),
    enabled: !!selectedRunId,
  });

  const replayMutation = useMutation({
    mutationFn: () => api.getReplayPlan(selectedRunId!),
    onSuccess: (plan) => setReplayPlan(plan),
  });

  if (isLoading) return <LoadingState label="Loading structured traces..." />;

  if (traces.length === 0) {
    return (
      <div>
        <PageHeader title="Trace Viewer" subtitle="Structured step-by-step execution traces and safe replay." />
        <EmptyState
          title="No execution traces yet"
          description="Run an agent or scenario to inspect structured JSON traces and download evidence."
        />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Trace Viewer"
        subtitle="Inspect concise action explanations, tool calls, observations, durations, and safe replay plans."
        actions={
          selectedRunId && (
            <>
              <button
                onClick={() => setShowJson((v) => !v)}
                className="btn-secondary text-xs"
              >
                {showJson ? 'Timeline View' : 'JSON View'}
              </button>
              <button
                onClick={() => replayMutation.mutate()}
                className="btn-secondary text-xs"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Safe Replay Plan
              </button>
              <a
                href={api.traceDownloadUrl(selectedRunId)}
                className="btn-primary text-xs"
                download
              >
                <Download className="h-3.5 w-3.5" /> Export JSON
              </a>
            </>
          )
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <div className="card-surface p-3 space-y-1.5 max-h-[600px] overflow-y-auto lg:col-span-1">
          {traces.map((t) => (
            <button
              key={t.id}
              onClick={() => {
                setSelectedRunId(t.run_id);
                setReplayPlan(null);
              }}
              className={`w-full rounded-lg border p-3 text-left text-xs transition ${
                selectedRunId === t.run_id
                  ? 'border-accent bg-accent/15 text-white'
                  : 'border-transparent bg-panel text-slate-300 hover:border-borderline'
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="font-mono text-[11px] text-indigo-300">{t.run_id.slice(0, 8)}</span>
                <StatusBadge value={t.status || 'unknown'} />
              </div>
              <p className="mt-1 line-clamp-2 text-[11px] text-slate-300">{t.goal}</p>
              <p className="mt-1 text-[10px] text-slate-500">
                {t.agent_level} · {t.total_steps} steps
              </p>
            </button>
          ))}
        </div>

        <div className="space-y-4 lg:col-span-3">
          {replayPlan && (
            <div className="card-surface border-amber-500/30 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-amber-300">
                <ShieldCheck className="h-4 w-4" />
                Safe Replay Plan — {replayPlan.skipped_write_operations} mutating step(s) require fresh approval
              </div>
              <div className="mt-3 space-y-1.5">
                {replayPlan.steps.map((s) => (
                  <div
                    key={s.step}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-panel px-3 py-2 text-xs"
                  >
                    <span className="text-slate-200">
                      Step {s.step}: {s.tool_name || s.action}
                    </span>
                    <StatusBadge value={s.replay_mode === 'requires_fresh_approval' ? 'awaiting_approval' : 'info'} />
                  </div>
                ))}
              </div>
            </div>
          )}

          {detail && showJson ? (
            <div className="card-surface p-4">
              <pre className="max-h-[560px] overflow-auto font-mono text-xs text-slate-200">
                {JSON.stringify(detail.trace_data, null, 2)}
              </pre>
            </div>
          ) : detail ? (
            <div className="card-surface p-5 space-y-3">
              <div className="flex flex-wrap items-center gap-2 border-b border-borderline pb-3">
                <StatusBadge value={detail.trace_data.agent_level} />
                <StatusBadge value={detail.trace_data.status} />
                <span className="text-xs text-slate-400">
                  Provider: {detail.trace_data.llm_provider}
                </span>
                {detail.trace_data.replans_used ? (
                  <span className="rounded-full bg-purple-500/20 px-2 py-0.5 text-[11px] text-purple-300">
                    {detail.trace_data.replans_used} replan(s)
                  </span>
                ) : null}
              </div>

              <p className="text-sm font-medium text-white">{detail.trace_data.goal}</p>

              <div className="space-y-2.5 pt-2">
                {(detail.trace_data.steps || []).map((s) => (
                  <div key={s.step} className="rounded-lg border border-borderline bg-panel p-3.5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-indigo-300">#{s.step}</span>
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-slate-300">
                          {s.role}
                        </span>
                        <span className="font-medium text-white">{s.action}</span>
                        {s.tool_name && (
                          <span className="font-mono text-sky-300">[{s.tool_name}]</span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-slate-500">{s.duration_seconds}s</span>
                        <StatusBadge value={s.status} />
                      </div>
                    </div>
                    {s.arguments && Object.keys(s.arguments).length > 0 && (
                      <pre className="mt-2 overflow-x-auto rounded bg-canvas p-2 font-mono text-[11px] text-slate-300">
                        {JSON.stringify(s.arguments, null, 2)}
                      </pre>
                    )}
                    {s.observation && (
                      <p className="mt-2 rounded bg-canvas p-2 font-mono text-[11px] text-emerald-200/90 whitespace-pre-wrap">
                        {s.observation}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
