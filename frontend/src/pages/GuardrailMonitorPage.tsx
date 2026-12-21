import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, ShieldAlert, XCircle } from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, LoadingState, PageHeader } from '../components/common/Primitives';
import { StatusBadge } from '../components/common/StatusBadge';

export const GuardrailMonitorPage: React.FC = () => {
  const qc = useQueryClient();
  const [typeFilter, setTypeFilter] = useState('');

  const { data: summary } = useQuery({
    queryKey: ['guardrail-summary'],
    queryFn: api.getGuardrailSummary,
    refetchInterval: 8000,
  });

  const { data: events = [], isLoading } = useQuery({
    queryKey: ['guardrail-events', typeFilter],
    queryFn: () => api.listGuardrailEvents({ event_type: typeFilter || undefined }),
    refetchInterval: 8000,
  });

  const { data: pending = [] } = useQuery({
    queryKey: ['pending-approvals'],
    queryFn: api.listPendingApprovals,
    refetchInterval: 6000,
  });

  const approveMutation = useMutation({
    mutationFn: api.approveRequest,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
      qc.invalidateQueries({ queryKey: ['guardrail-summary'] });
      qc.invalidateQueries({ queryKey: ['runs'] });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: api.rejectRequest,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
      qc.invalidateQueries({ queryKey: ['guardrail-summary'] });
      qc.invalidateQueries({ queryKey: ['runs'] });
    },
  });

  if (isLoading) return <LoadingState label="Loading guardrail audit trail..." />;

  return (
    <div>
      <PageHeader
        title="Guardrail Monitor"
        subtitle="Audit step limits, timeouts, retries, schema rejections, security blocks, and human-in-the-loop approvals."
        actions={
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-borderline bg-panel px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="">All Event Types</option>
            <option value="step_limit">Step Limit</option>
            <option value="tool_timeout">Tool Timeout</option>
            <option value="model_retry">Model Retry</option>
            <option value="schema_validation">Schema Validation</option>
            <option value="approval_required">Approval Required</option>
            <option value="approval_approved">Approval Approved</option>
            <option value="approval_rejected">Approval Rejected</option>
            <option value="security_violation">Security Violation</option>
          </select>
        }
      />

      {/* Summary KPIs */}
      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="card-surface p-4">
          <p className="text-xs text-slate-400">Total Events</p>
          <p className="mt-1 text-2xl font-semibold text-white">{summary?.total ?? 0}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs text-slate-400">Critical</p>
          <p className="mt-1 text-2xl font-semibold text-rose-300">
            {summary?.by_severity?.critical ?? 0}
          </p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs text-slate-400">Warnings</p>
          <p className="mt-1 text-2xl font-semibold text-amber-300">
            {summary?.by_severity?.warning ?? 0}
          </p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs text-slate-400">Pending Approvals</p>
          <p className="mt-1 text-2xl font-semibold text-indigo-300">{pending.length}</p>
        </div>
      </div>

      {/* Pending Approval Queue */}
      {pending.length > 0 && (
        <div className="mb-6 card-surface border-amber-500/30 p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-amber-200">
            <ShieldAlert className="h-4 w-4" /> Pending Human Approvals
          </h2>
          <div className="space-y-3">
            {pending.map((req) => (
              <div
                key={req.id}
                className="flex flex-col gap-3 rounded-lg border border-borderline bg-panel p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium text-white">
                    <span className="font-mono text-amber-300">{req.tool_name}</span> —{' '}
                    {req.requested_action}
                  </p>
                  <pre className="mt-1.5 max-w-2xl overflow-x-auto rounded bg-canvas p-2 font-mono text-[11px] text-slate-300">
                    {JSON.stringify(req.arguments, null, 2)}
                  </pre>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <button
                    onClick={() => rejectMutation.mutate(req.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/25"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </button>
                  <button
                    onClick={() => approveMutation.mutate(req.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Event Table */}
      {events.length === 0 ? (
        <EmptyState
          title="No guardrail events recorded"
          description="Trigger a step-limit test, invalid tool argument, calculator injection attempt, or approval-gated write to see live events."
        />
      ) : (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-borderline uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline">
              {events.map((e) => (
                <tr key={e.id} className="hover:bg-panel/60">
                  <td className="px-4 py-3 whitespace-nowrap font-mono text-[11px] text-slate-500">
                    {e.created_at ? new Date(e.created_at).toLocaleString() : '—'}
                  </td>
                  <td className="px-4 py-3 font-mono text-indigo-300">{e.event_type}</td>
                  <td className="px-4 py-3">
                    <StatusBadge value={e.severity} />
                  </td>
                  <td className="px-4 py-3 text-slate-200">{e.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
