import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Download, Loader2, Play, ShieldAlert, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { ScenarioResult } from '../types/api';
import { LoadingState, PageHeader } from '../components/common/Primitives';
import { StatusBadge } from '../components/common/StatusBadge';

export const ScenarioRunnerPage: React.FC = () => {
  const qc = useQueryClient();
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: inputPreview, isLoading } = useQuery({
    queryKey: ['tickets-preview'],
    queryFn: api.previewTickets,
  });

  const runMutation = useMutation({
    mutationFn: () => api.runSupportRouter({}),
    onSuccess: (data) => {
      setErrorMsg(null);
      setResult(data);
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
      qc.invalidateQueries({ queryKey: ['runs'] });
      qc.invalidateQueries({ queryKey: ['traces'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
    },
    onError: (err: any) => {
      setErrorMsg(err?.response?.data?.message || err.message || 'Scenario run failed.');
    },
  });

  const approveMutation = useMutation({
    mutationFn: (approvalId: string) => api.approveRequest(approvalId),
    onSuccess: (resp: any) => {
      if (resp?.result) setResult(resp.result);
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
      qc.invalidateQueries({ queryKey: ['runs'] });
      qc.invalidateQueries({ queryKey: ['traces'] });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: (approvalId: string) => api.rejectRequest(approvalId),
    onSuccess: () => {
      setResult((prev) => (prev ? { ...prev, status: 'cancelled', approval_id: null } : prev));
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
    },
  });

  if (isLoading) return <LoadingState label="Loading Scenario B tickets.json..." />;

  return (
    <div>
      <PageHeader
        title="Scenario B — AI Support Ticket Router"
        subtitle="Reads tickets.json, classifies billing / bug / how-to, escalates outage tickets, verifies counts via calculator, and gates routing.csv behind explicit approval."
        actions={
          <button
            onClick={() => runMutation.mutate()}
            disabled={runMutation.isPending}
            className="btn-primary"
          >
            {runMutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Running...
              </>
            ) : (
              <>
                <Play className="h-4 w-4" /> Run Ticket Router
              </>
            )}
          </button>
        }
      />

      {errorMsg && (
        <div className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
          {errorMsg}
        </div>
      )}

      {/* Pending approval banner */}
      {result?.status === 'awaiting_approval' && result.approval_id && (
        <div className="mb-6 rounded-xl border border-amber-500/40 bg-amber-500/10 p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="flex items-center gap-2 text-sm font-semibold text-amber-200">
                <ShieldAlert className="h-4 w-4" /> Explicit Approval Required to Write artifacts/routing.csv
              </h3>
              <p className="mt-1 text-xs text-amber-100/80">
                {result.total_tickets} tickets classified ({result.escalated_count} outage escalations).
                Nothing has been written to disk yet.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => rejectMutation.mutate(result.approval_id!)}
                disabled={rejectMutation.isPending}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-2 text-xs font-medium text-rose-200 hover:bg-rose-500/25"
              >
                <XCircle className="h-4 w-4" /> Reject
              </button>
              <button
                onClick={() => approveMutation.mutate(result.approval_id!)}
                disabled={approveMutation.isPending}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-medium text-white hover:bg-emerald-500"
              >
                <CheckCircle2 className="h-4 w-4" /> Approve & Write CSV
              </button>
            </div>
          </div>
        </div>
      )}

      {result && (
        <div className="mb-6 space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div className="card-surface p-4">
              <p className="text-xs text-slate-400">Total Tickets</p>
              <p className="mt-1 text-xl font-semibold text-white">{result.total_tickets}</p>
            </div>
            <div className="card-surface p-4">
              <p className="text-xs text-slate-400">Billing</p>
              <p className="mt-1 text-xl font-semibold text-sky-300">{result.by_category?.billing ?? 0}</p>
            </div>
            <div className="card-surface p-4">
              <p className="text-xs text-slate-400">Bug</p>
              <p className="mt-1 text-xl font-semibold text-indigo-300">{result.by_category?.bug ?? 0}</p>
            </div>
            <div className="card-surface p-4">
              <p className="text-xs text-slate-400">How-To</p>
              <p className="mt-1 text-xl font-semibold text-emerald-300">{result.by_category?.['how-to'] ?? 0}</p>
            </div>
            <div className="card-surface p-4">
              <p className="text-xs text-slate-400 flex items-center gap-1">
                <AlertTriangle className="h-3.5 w-3.5 text-rose-400" /> Escalated
              </p>
              <p className="mt-1 text-xl font-semibold text-rose-300">{result.escalated_count}</p>
            </div>
          </div>

          <div className="card-surface overflow-x-auto">
            <div className="flex items-center justify-between border-b border-borderline px-4 py-3">
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-semibold text-white">Classification Results</h2>
                <StatusBadge value={result.status} />
              </div>
              {result.status === 'completed' && (
                <a
                  href={api.scenarioArtifactUrl(result.run_id)}
                  className="btn-primary text-xs"
                  download="routing.csv"
                >
                  <Download className="h-3.5 w-3.5" /> Download routing.csv
                </a>
              )}
            </div>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-borderline uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Ticket</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5">Priority</th>
                  <th className="px-4 py-2.5">Escalated</th>
                  <th className="px-4 py-2.5">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderline">
                {result.classifications.map((c) => (
                  <tr key={c.ticket_id} className={c.escalated ? 'bg-rose-500/5' : ''}>
                    <td className="px-4 py-2.5 font-mono text-indigo-300">{c.ticket_id}</td>
                    <td className="px-4 py-2.5 capitalize text-slate-200">{c.category}</td>
                    <td className="px-4 py-2.5 capitalize text-slate-300">{c.priority}</td>
                    <td className="px-4 py-2.5">
                      {c.escalated ? (
                        <StatusBadge value="critical" />
                      ) : (
                        <span className="text-slate-500">false</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-slate-300">{c.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card-surface p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Generated CSV Preview
            </h3>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-canvas p-3 font-mono text-xs text-emerald-200">
              {result.csv_preview}
            </pre>
          </div>
        </div>
      )}

      {/* Input tickets preview */}
      <div className="card-surface overflow-x-auto">
        <div className="border-b border-borderline px-4 py-3">
          <h2 className="text-sm font-semibold text-white">
            Input Preview — workspace/tickets.json ({inputPreview?.count ?? 0} synthetic tickets)
          </h2>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-borderline uppercase text-slate-400">
            <tr>
              <th className="px-4 py-2.5">ID</th>
              <th className="px-4 py-2.5">Customer</th>
              <th className="px-4 py-2.5">Priority</th>
              <th className="px-4 py-2.5">Subject</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-borderline">
            {(inputPreview?.tickets || []).map((t) => (
              <tr key={t.ticket_id} className="hover:bg-panel/50">
                <td className="px-4 py-2.5 font-mono text-indigo-300">{t.ticket_id}</td>
                <td className="px-4 py-2.5 font-mono text-slate-400">{t.customer_id}</td>
                <td className="px-4 py-2.5 capitalize text-slate-300">{t.priority}</td>
                <td className="px-4 py-2.5 text-slate-200">{t.subject}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
