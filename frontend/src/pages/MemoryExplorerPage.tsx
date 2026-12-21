import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Database, Plus, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, LoadingState, PageHeader } from '../components/common/Primitives';

export const MemoryExplorerPage: React.FC = () => {
  const qc = useQueryClient();
  const [keyInput, setKeyInput] = useState('');
  const [valInput, setValInput] = useState('');
  const [typeInput, setTypeInput] = useState('fact');
  const [scopeInput, setScopeInput] = useState('global');
  const [allowOverwrite, setAllowOverwrite] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: memories = [], isLoading } = useQuery({
    queryKey: ['memories'],
    queryFn: api.listMemories,
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      api.saveMemory({
        key: keyInput.trim(),
        value: valInput.trim(),
        memory_type: typeInput,
        scope: scopeInput,
        allow_overwrite: allowOverwrite,
      }),
    onSuccess: () => {
      setErrorMsg(null);
      setKeyInput('');
      setValInput('');
      qc.invalidateQueries({ queryKey: ['memories'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
    },
    onError: (err: any) => {
      setErrorMsg(err?.response?.data?.message || err.message || 'Could not save memory.');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteMemory,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['memories'] });
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!keyInput.trim() || !valInput.trim()) return;
    saveMutation.mutate();
  };

  if (isLoading) return <LoadingState label="Loading persisted long-term memories..." />;

  return (
    <div>
      <PageHeader
        title="Memory Explorer"
        subtitle="Inspect, create, and delete durable long-term facts persisted across restarts."
      />

      <form onSubmit={handleSubmit} className="card-surface p-5 mb-6">
        <h2 className="mb-3 text-sm font-semibold text-slate-200 flex items-center gap-2">
          <Plus className="h-4 w-4 text-accent" /> Save Persistent Memory
        </h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            value={keyInput}
            onChange={(e) => setKeyInput(e.target.value)}
            placeholder="Key (e.g. project_deadline)"
            className="input-field font-mono text-xs"
          />
          <input
            value={valInput}
            onChange={(e) => setValInput(e.target.value)}
            placeholder="Value (e.g. 30 December 2026)"
            className="input-field text-xs"
          />
          <input
            value={typeInput}
            onChange={(e) => setTypeInput(e.target.value)}
            placeholder="Type (fact, preference)"
            className="input-field text-xs"
          />
          <input
            value={scopeInput}
            onChange={(e) => setScopeInput(e.target.value)}
            placeholder="Scope (global)"
            className="input-field text-xs"
          />
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <label className="flex items-center gap-2 text-xs text-slate-400">
            <input
              type="checkbox"
              checked={allowOverwrite}
              onChange={(e) => setAllowOverwrite(e.target.checked)}
              className="rounded border-borderline bg-panel text-accent"
            />
            Allow overwriting existing key
          </label>
          <button type="submit" disabled={saveMutation.isPending} className="btn-primary">
            <Database className="h-4 w-4" /> Store Fact
          </button>
        </div>
        {errorMsg && (
          <div className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">
            {errorMsg}
          </div>
        )}
      </form>

      {memories.length === 0 ? (
        <EmptyState
          title="No persisted memories yet"
          description="Add a fact above or instruct the L3 agent to remember something (e.g. 'My project deadline is 30 December 2026.')."
        />
      ) : (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-borderline text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Key</th>
                <th className="px-4 py-3">Value</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Scope</th>
                <th className="px-4 py-3">Updated</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderline">
              {memories.map((m) => (
                <tr key={m.id} className="hover:bg-panel/60">
                  <td className="px-4 py-3 font-mono text-xs text-indigo-300">{m.memory_key}</td>
                  <td className="px-4 py-3 text-slate-200">{m.memory_value}</td>
                  <td className="px-4 py-3 text-xs text-slate-400">{m.memory_type}</td>
                  <td className="px-4 py-3 text-xs text-slate-400">{m.scope}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-500">
                    {m.updated_at ? new Date(m.updated_at).toLocaleString() : '—'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => deleteMutation.mutate(m.memory_key)}
                      className="text-slate-500 hover:text-rose-400"
                      aria-label={`Delete ${m.memory_key}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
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
