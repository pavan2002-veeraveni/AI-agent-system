import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Lock, Server, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import { LoadingState, PageHeader } from '../components/common/Primitives';

export const SettingsPage: React.FC = () => {
  const { data: info, isLoading } = useQuery({
    queryKey: ['system-info'],
    queryFn: api.getSystemInfo,
  });

  if (isLoading) return <LoadingState label="Loading runtime settings..." />;

  const rows = [
    ['Environment', info?.app_env],
    ['Effective LLM Provider', info?.llm_provider],
    ['Configured LLM Model', info?.llm_model],
    ['Live LLM Credentials Present', info?.has_live_llm_credentials ? 'Yes (hidden)' : 'No (demo-fallback active)'],
    ['Database Dialect', info?.database_dialect],
    ['MAX_STEPS', info?.max_steps],
    ['MODEL_MAX_RETRIES', info?.model_max_retries],
    ['TOOL_TIMEOUT_SECONDS', `${info?.tool_timeout_seconds}s`],
    ['MAX_REPLANS (L4)', info?.max_replans],
  ];

  return (
    <div>
      <PageHeader
        title="Settings & Runtime Config"
        subtitle="Non-secret backend configuration loaded from environment variables. API keys are never exposed to the browser."
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="card-surface p-5">
          <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
            <Server className="h-4 w-4 text-accent" /> Active Configuration
          </h2>
          <dl className="divide-y divide-borderline text-sm">
            {rows.map(([label, val]) => (
              <div key={String(label)} className="flex items-center justify-between py-2.5">
                <dt className="text-slate-400">{label}</dt>
                <dd className="font-mono text-xs text-slate-100">{String(val ?? '—')}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="card-surface p-5 space-y-4">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
            <ShieldCheck className="h-4 w-4 text-emerald-400" /> Secret Hygiene & Live Model Setup
          </h2>
          <p className="text-xs leading-relaxed text-slate-300">
            Configure OpenRouter (default) or any OpenAI-compatible provider in{' '}
            <code className="rounded bg-panel px-1.5 py-0.5 text-indigo-300">backend/.env</code> and restart the backend:
          </p>
          <pre className="overflow-x-auto rounded-lg bg-canvas p-3 font-mono text-xs text-slate-300">
{`OPENROUTER_API_KEY=<YOUR_OPENROUTER_API_KEY>
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=openai/gpt-4o-mini
LLM_DEMO_FALLBACK=true`}
          </pre>
          <div className="flex items-start gap-2 rounded-lg border border-emerald-500/25 bg-emerald-500/10 p-3 text-xs text-emerald-200">
            <Lock className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              API keys remain strictly server-side, are redacted from all logs and traces, and are excluded from version control via .gitignore.
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};
