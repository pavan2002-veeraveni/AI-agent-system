import React, { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  BookOpen,
  Bot,
  Cpu,
  Database,
  GitBranch,
  History,
  LayoutDashboard,
  Menu,
  MessageSquare,
  Settings,
  ShieldAlert,
  Ticket,
  Wrench,
  X,
} from 'lucide-react';
import { api } from '../services/api';
import { ErrorBoundary } from '../components/common/ErrorBoundary';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/assistant', label: 'AI Assistant', icon: MessageSquare },
  { to: '/playground', label: 'Agent Playground', icon: Bot },
  { to: '/tools', label: 'Tools Registry', icon: Wrench },
  { to: '/memory', label: 'Memory Explorer', icon: Database },
  { to: '/runs', label: 'Execution History', icon: History },
  { to: '/traces', label: 'Trace Viewer', icon: GitBranch },
  { to: '/scenarios', label: 'Scenario Runner', icon: Ticket },
  { to: '/guardrails', label: 'Guardrail Monitor', icon: ShieldAlert },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/docs', label: 'Documentation', icon: BookOpen },
];

export const AppLayout: React.FC = () => {
  const [mobileOpen, setMobileOpen] = useState(false);

  const { data: systemInfo } = useQuery({
    queryKey: ['system-info'],
    queryFn: api.getSystemInfo,
    staleTime: 30000,
  });

  const { data: pendingApprovals = [] } = useQuery({
    queryKey: ['pending-approvals'],
    queryFn: api.listPendingApprovals,
    refetchInterval: 8000,
  });

  const SidebarContent = (
    <div className="flex h-full flex-col bg-surface border-r border-borderline">
      <div className="flex h-16 items-center gap-2.5 px-5 border-b border-borderline">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/20 text-accent">
          <Cpu className="h-4 w-4" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-white">Agentic AI</p>
          <p className="truncate text-[11px] text-slate-400">L0 → L4 Platform</p>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-0.5">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                isActive
                  ? 'bg-accent/15 text-indigo-300 border border-accent/25'
                  : 'text-slate-400 border border-transparent hover:bg-panel hover:text-slate-200'
              }`
            }
          >
            <span className="flex items-center gap-2.5">
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </span>
            {to === '/guardrails' && pendingApprovals.length > 0 && (
              <span className="rounded-full bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-amber-300">
                {pendingApprovals.length}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-borderline p-3 text-xs text-slate-400">
        <div className="rounded-lg bg-panel p-2.5">
          <div className="flex items-center gap-1.5 font-medium text-slate-200">
            <Activity className="h-3.5 w-3.5 text-emerald-400" />
            <span>{systemInfo?.llm_provider || 'connecting...'}</span>
          </div>
          <p className="mt-1 truncate text-[11px] text-slate-500">
            Model: {systemInfo?.llm_model || '—'}
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen overflow-hidden bg-canvas text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden h-full w-60 shrink-0 lg:block">{SidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 h-full w-64 max-w-[80vw]">{SidebarContent}</div>
          <button
            onClick={() => setMobileOpen(false)}
            className="absolute right-4 top-4 z-20 rounded-lg bg-panel p-2 text-slate-200"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="z-30 flex h-14 shrink-0 items-center justify-between border-b border-borderline bg-surface/90 px-4 backdrop-blur lg:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-panel hover:text-white lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-xs text-slate-400">
              DB:{' '}
              <span className="font-mono text-slate-200">
                {systemInfo?.database_dialect || '—'}
              </span>
            </span>
          </div>

          <div className="flex items-center gap-2">
            {systemInfo && !systemInfo.has_live_llm_credentials && (
              <span className="hidden rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-medium text-amber-300 sm:inline-flex">
                Demo-Fallback LLM Mode
              </span>
            )}
            {pendingApprovals.length > 0 && (
              <NavLink
                to="/guardrails"
                className="rounded-full border border-amber-500/30 bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-medium text-amber-200 hover:bg-amber-500/25"
              >
                {pendingApprovals.length} pending approval{pendingApprovals.length > 1 ? 's' : ''}
              </NavLink>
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
    </div>
  );
};
