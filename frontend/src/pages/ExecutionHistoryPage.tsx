import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight } from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, LoadingState, PageHeader } from '../components/common/Primitives';
import { StatusBadge } from '../components/common/StatusBadge';

export const ExecutionHistoryPage: React.FC = () => {
  const [levelFilter, setLevelFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const { data: runs = [], isLoading } = useQuery({
    queryKey: ['runs', levelFilter, statusFilter],
    queryFn: () =>
      api.listRuns({
        agent_level: levelFilter || undefined,
        status: statusFilter || undefined,
      }),
    refetchInterval: 10000,
  });

  if (isLoading) return <LoadingState label="Loading execution history..." />;

  return (
    <div>
      <PageHeader
        title="Execution History"
        subtitle="Audit every agent and scenario run stored in the database."
        actions={
          <>
            <select
              value={levelFilter}
              onChange={(e) => setLevelFilter(e.target.value)}
              className="rounded-lg border border-borderline bg-panel px-2.5 py-1.5 text-xs text-slate-200"
            >
              <option value="">All Levels</option>
              <option value="L2">L2</option>
              <option value="L3">L3</option>
              <option value="L4">L4</option>
              <option value="SCENARIO_B">SCENARIO_B</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-borderline bg-panel px-2.5 py-1.5 text-xs text-slate-200"
            >
              <option value="">All Statuses</option>
              <option value="completed">Completed</option>
              <option value="awaiting_approval">Awaiting Approval</option>
              <option value="step_limit_reached">Step Limit Reached</option>
              <option value="failed">Failed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </>
        }
      />

      {runs.length === 0 ? (
        <EmptyState
          title="No runs match your filters"
          description="Execute a task in Agent Playground or Scenario Runner to populate execution history."
        />
      ) : (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-borderline text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Run ID</th>
                <th className="px-4 py-3">Goal</th>
                <th className="px-4 py-3">Level</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Steps</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Started</th>
                <th className="px-4 py-3 text-right">Trace</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline">
              {runs.map((r) => (
                <tr key={r.id} className="hover:bg-panel/60">
                  <td className="px-4 py-3 font-mono text-xs text-indigo-300">{r.id.slice(0, 8)}</td>
                  <td className="px-4 py-3 max-w-xs truncate text-slate-200">{r.goal}</td>
                  <td className="px-4 py-3">
                    <StatusBadge value={r.agent_level} />
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={r.status} />
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-300">{r.total_steps}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-400">
                    {r.duration_seconds.toFixed(3)}s
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-500">
                    {r.started_at ? new Date(r.started_at).toLocaleString() : '—'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/traces?run_id=${r.id}`}
                      className="inline-flex items-center gap-1 text-xs text-indigo-300 hover:text-indigo-200"
                    >
                      Inspect <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
