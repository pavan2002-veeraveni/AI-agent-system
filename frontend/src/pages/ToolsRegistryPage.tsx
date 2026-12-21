import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Lock, Play, Wrench } from 'lucide-react';
import { api } from '../services/api';
import type { ToolInfo } from '../types/api';
import { LoadingState, PageHeader } from '../components/common/Primitives';
import { StatusBadge } from '../components/common/StatusBadge';

export const ToolsRegistryPage: React.FC = () => {
  const qc = useQueryClient();
  const { data: tools = [], isLoading } = useQuery({
    queryKey: ['tools'],
    queryFn: api.listTools,
  });

  const [selected, setSelected] = useState<ToolInfo | null>(null);
  const [argsJson, setArgsJson] = useState('{}');
  const [execResult, setExecResult] = useState<string | null>(null);
  const [execError, setExecError] = useState<string | null>(null);

  const activeTool = selected || tools[0] || null;

  const execMutation = useMutation({
    mutationFn: async () => {
      if (!activeTool) throw new Error('No tool selected');
      const parsed = JSON.parse(argsJson);
      return api.executeTool(activeTool.name, parsed);
    },
    onSuccess: (res) => {
      setExecError(null);
      setExecResult(JSON.stringify(res, null, 2));
      qc.invalidateQueries({ queryKey: ['tools'] });
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
    },
    onError: (err: any) => {
      setExecResult(null);
      setExecError(err?.response?.data?.message || err.message || 'Execution failed');
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
    },
  });

  const selectTool = (tool: ToolInfo) => {
    setSelected(tool);
    setExecResult(null);
    setExecError(null);
    if (tool.name === 'calculator') setArgsJson('{"expression": "2**10"}');
    else if (tool.name === 'read_file') setArgsJson('{"path": "notes.txt"}');
    else if (tool.name === 'word_count') setArgsJson('{"text": "Hello agentic world"}');
    else if (tool.name === 'remember') setArgsJson('{"key": "demo_key", "value": "demo_value"}');
    else if (tool.name === 'recall') setArgsJson('{"key": "project_deadline"}');
    else if (tool.name === 'write_file') setArgsJson('{"path": "test.txt", "content": "Needs approval"}');
    else setArgsJson('{}');
  };

  if (isLoading) return <LoadingState label="Loading registered tools..." />;

  return (
    <div>
      <PageHeader
        title="Tools Registry"
        subtitle="Inspect typed JSON schemas, approval requirements, execution counts, and invoke tools through the same validation guardrails."
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="space-y-2.5 lg:col-span-1">
          {tools.map((t) => {
            const isActive = activeTool?.name === t.name;
            return (
              <button
                key={t.name}
                onClick={() => selectTool(t)}
                className={`w-full rounded-xl border p-4 text-left transition ${
                  isActive
                    ? 'border-accent bg-accent/10'
                    : 'border-borderline bg-surface hover:border-slate-600'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-2 font-mono text-sm font-semibold text-white">
                    <Wrench className="h-3.5 w-3.5 text-accent" />
                    {t.name}
                  </span>
                  <span className="text-[11px] text-slate-400">{t.execution_count} runs</span>
                </div>
                <p className="mt-1.5 text-xs text-slate-400 line-clamp-2">{t.description}</p>
                <div className="mt-2.5 flex items-center gap-2">
                  <StatusBadge value={t.is_enabled ? 'completed' : 'cancelled'} />
                  {t.requires_approval && (
                    <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/15 px-2 py-0.5 text-[10px] font-medium text-amber-300">
                      <Lock className="h-3 w-3" /> Approval Required
                    </span>
                  )}
                </div>
              </button>
            );
          })}
        </div>

        <div className="card-surface p-5 lg:col-span-2">
          {activeTool ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-mono text-lg font-semibold text-white">{activeTool.name}</h2>
                <span className="text-xs text-slate-400">
                  Required: {activeTool.required.join(', ') || 'none'}
                </span>
              </div>
              <p className="text-sm text-slate-300">{activeTool.description}</p>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  JSON Argument Schema
                </h3>
                <pre className="mt-2 overflow-x-auto rounded-lg border border-borderline bg-canvas p-3 font-mono text-xs text-slate-300">
                  {JSON.stringify(activeTool.argument_schema, null, 2)}
                </pre>
              </div>

              <div className="border-t border-borderline pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Direct Guarded Invocation
                </h3>
                <textarea
                  rows={4}
                  value={argsJson}
                  onChange={(e) => setArgsJson(e.target.value)}
                  className="input-field mt-2 font-mono text-xs"
                />
                <button
                  onClick={() => execMutation.mutate()}
                  disabled={execMutation.isPending}
                  className="btn-primary mt-3"
                >
                  <Play className="h-4 w-4" /> Execute {activeTool.name}
                </button>

                {execError && (
                  <div className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
                    {execError}
                  </div>
                )}
                {execResult && (
                  <pre className="mt-3 overflow-x-auto rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 font-mono text-xs text-emerald-200">
                    {execResult}
                  </pre>
                )}
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
