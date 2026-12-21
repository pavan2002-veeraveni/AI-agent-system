import React from 'react';

const STYLES: Record<string, string> = {
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  success: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  approved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  running: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  info: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  awaiting_approval: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  pending: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  warning: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  step_limit_reached: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  timeout: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  error: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  rejected: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  cancelled: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  blocked: 'bg-rose-500/20 text-rose-200 border-rose-500/40',
  critical: 'bg-rose-500/20 text-rose-200 border-rose-500/40',
  L0: 'bg-slate-500/20 text-slate-300 border-slate-500/30',
  L1: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  L2: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  L3: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  L4: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
  SCENARIO_B: 'bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/30',
};

export const StatusBadge: React.FC<{ value: string; className?: string }> = ({ value, className = '' }) => {
  const style = STYLES[value] || 'bg-slate-500/15 text-slate-300 border-slate-500/30';
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${style} ${className}`}
    >
      {value.replace(/_/g, ' ')}
    </span>
  );
};
