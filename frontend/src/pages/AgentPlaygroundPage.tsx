import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, CheckCircle2, Loader2, Play, Wrench } from 'lucide-react';
import { api } from '../services/api';
import type { AgentRun } from '../types/api';
import { PageHeader } from '../components/common/Primitives';
import { StatusBadge } from '../components/common/StatusBadge';

const PRESET_GOALS = [
  {
    label: 'L3: Read & Sum notes.txt',
    level: 'L3' as const,
    goal: 'Read notes.txt, sum every number in it, and report the total.',
  },
  {
    label: 'L3: Count words in notes.txt',
    level: 'L3' as const,
    goal: 'Read notes.txt and report the word count.',
  },
  {
    label: 'L3: Remember deadline',
    level: 'L3' as const,
    goal: 'My project deadline is 30 December 2026.',
  },
  {
    label: 'L3: Recall deadline',
    level: 'L3' as const,
    goal: 'What is my project deadline?',
  },
  {
    label: 'L3: Step-limit guardrail test',
    level: 'L3' as const,
    goal: 'Impossible task: find the secret key on Mars and never terminate.',
  },
  {
    label: 'L4: Fail → Replan → Recover',
    level: 'L4' as const,
    goal: 'Handle missing draft failure and recover by analyzing notes.txt.',
  },
];

export const AgentPlaygroundPage: React.FC = () => {
  const qc = useQueryClient();
  const [goal, setGoal] = useState(PRESET_GOALS[0].goal);
  const [level, setLevel] = useState<'L2' | 'L3' | 'L4'>('L3');
  const [maxSteps, setMaxSteps] = useState<number>(8);
  const [latestRun, setLatestRun] = useState<AgentRun | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const runMutation = useMutation({
    mutationFn: () => api.runAgent({ goal, agent_level: level, max_steps: maxSteps }),
    onSuccess: (data) => {
      setErrorMsg(null);
      setLatestRun(data);
      qc.invalidateQueries({ queryKey: ['dashboard-summary'] });
      qc.invalidateQueries({ queryKey: ['dashboard-analytics'] });
      qc.invalidateQueries({ queryKey: ['runs'] });
      qc.invalidateQueries({ queryKey: ['traces'] });
      qc.invalidateQueries({ queryKey: ['guardrail-events'] });
      qc.invalidateQueries({ queryKey: ['memories'] });
      qc.invalidateQueries({ queryKey: ['pending-approvals'] });
    },
    onError: (err: any) => {
      setErrorMsg(err?.response?.data?.message || err.message || 'Agent run failed.');
    },
  });

  return (
    <div>
      <PageHeader
        title="Agent Playground"
        subtitle="Submit goal-oriented tasks across L2 (tool-calling), L3 (Reason → Act → Observe), and L4 (Planner–Executor self-correction)."
      />

      <div className="card-surface p-5">
        <div className="mb-3 flex flex-wrap gap-2">
          {PRESET_GOALS.map((p) => (
            <button
              key={p.label}
              onClick={() => {
                setGoal(p.goal);
                setLevel(p.level);
              }}
              className="rounded-lg border border-borderline bg-panel px-2.5 py-1 text-xs text-slate-300 transition hover:border-accent hover:text-white"
            >
              {p.label}
            </button>
          ))}
        </div>

        <textarea
          rows={3}
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          placeholder="Enter a goal for the autonomous agent..."
          className="input-field resize-none"
        />

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-slate-400">
              Agent Level
              <select
                value={level}
                onChange={(e) => setLevel(e.target.value as 'L2' | 'L3' | 'L4')}
                className="rounded-lg border border-borderline bg-panel px-2.5 py-1.5 text-xs text-slate-100"
              >
                <option value="L2">L2 — Tool Calling</option>
                <option value="L3">L3 — Autonomous Loop</option>
                <option value="L4">L4 — Multi-Agent (Planner–Executor)</option>
              </select>
            </label>
            <label className="flex items-center gap-2 text-xs text-slate-400">
              Max Steps
              <input
                type="number"
                min={1}
                max={25}
                value={maxSteps}
                onChange={(e) => setMaxSteps(Number(e.target.value) || 8)}
                className="w-20 rounded-lg border border-borderline bg-panel px-2.5 py-1.5 text-xs text-slate-100"
              />
            </label>
          </div>

          <button
            onClick={() => runMutation.mutate()}
            disabled={runMutation.isPending || !goal.trim()}
            className="btn-primary"
          >
            {runMutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Executing...
              </>
            ) : (
              <>
                <Play className="h-4 w-4" /> Execute Agent
              </>
            )}
          </button>
        </div>

        {errorMsg && (
          <div className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {errorMsg}
          </div>
        )}
      </div>

      {/* Execution Result & Timeline */}
      {latestRun && (
        <div className="mt-6 space-y-4">
          <div className="card-surface p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <StatusBadge value={latestRun.agent_level} />
                <StatusBadge value={latestRun.status} />
                <span className="font-mono text-xs text-slate-400">
                  {latestRun.total_steps} steps · {latestRun.duration_seconds.toFixed(3)}s ·{' '}
                  {latestRun.llm_provider}
                </span>
              </div>
              <Link
                to={`/traces?run_id=${latestRun.id}`}
                className="inline-flex items-center gap-1 text-xs font-medium text-indigo-300 hover:text-indigo-200"
              >
                Open Full Trace <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="mt-4 rounded-lg border border-borderline bg-panel p-4">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                Final Response
              </div>
              <p className="mt-2 text-sm text-slate-100 whitespace-pre-wrap">
                {latestRun.final_answer || latestRun.error_message || 'No final answer recorded.'}
              </p>
            </div>
          </div>

          <div className="card-surface p-5">
            <h2 className="mb-4 text-sm font-semibold text-slate-200">Execution Timeline</h2>
            <div className="space-y-3">
              {(latestRun.steps || []).map((step) => (
                <div key={step.id} className="rounded-lg border border-borderline bg-panel p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-accent/20 text-xs font-semibold text-indigo-300">
                        {step.step_number}
                      </span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-slate-300">
                        {step.role}
                      </span>
                      <span className="text-sm font-medium text-white">{step.action}</span>
                      {step.tool_name && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-sky-500/15 px-2 py-0.5 text-[11px] text-sky-300">
                          <Wrench className="h-3 w-3" /> {step.tool_name}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-slate-500">
                        {step.execution_duration.toFixed(3)}s
                      </span>
                      <StatusBadge value={step.status} />
                    </div>
                  </div>

                  {step.tool_arguments && Object.keys(step.tool_arguments).length > 0 && (
                    <div className="mt-2">
                      <p className="text-[11px] text-slate-400">Sanitized Arguments:</p>
                      <pre className="mt-1 overflow-x-auto rounded bg-canvas p-2 font-mono text-xs text-slate-300">
                        {JSON.stringify(step.tool_arguments, null, 2)}
                      </pre>
                    </div>
                  )}

                  {step.observation && (
                    <div className="mt-2">
                      <p className="text-[11px] text-slate-400">Observation:</p>
                      <p className="mt-1 rounded bg-canvas p-2 font-mono text-xs text-emerald-200/90 whitespace-pre-wrap">
                        {step.observation}
                      </p>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
