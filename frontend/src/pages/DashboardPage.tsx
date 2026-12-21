import React from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  CheckCircle2,
  Clock,
  Database,
  ShieldAlert,
  Wrench,
  XCircle,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { LoadingState, PageHeader } from '../components/common/Primitives';

const PIE_COLORS = ['#10B981', '#F43F5E', '#F59E0B', '#6366F1', '#38BDF8', '#94A3B8'];

export const DashboardPage: React.FC = () => {
  const { data: summary, isLoading: loadingSummary } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: api.getDashboardSummary,
    refetchInterval: 10000,
  });

  const { data: analytics, isLoading: loadingAnalytics } = useQuery({
    queryKey: ['dashboard-analytics'],
    queryFn: api.getDashboardAnalytics,
    refetchInterval: 10000,
  });

  if (loadingSummary || loadingAnalytics) {
    return <LoadingState label="Loading live dashboard metrics..." />;
  }

  const kpis = [
    { label: 'Total Agent Runs', value: summary?.total_runs ?? 0, icon: Activity, color: 'text-indigo-400' },
    { label: 'Successful Runs', value: summary?.successful_runs ?? 0, icon: CheckCircle2, color: 'text-emerald-400' },
    { label: 'Failed / Limited', value: summary?.failed_runs ?? 0, icon: XCircle, color: 'text-rose-400' },
    { label: 'Active / Waiting', value: summary?.active_runs ?? 0, icon: Zap, color: 'text-amber-400' },
    { label: 'Tool Executions', value: summary?.total_tool_executions ?? 0, icon: Wrench, color: 'text-sky-400' },
    {
      label: 'Avg Duration',
      value: `${(summary?.avg_execution_time_seconds ?? 0).toFixed(2)}s`,
      icon: Clock,
      color: 'text-cyan-400',
    },
    { label: 'Memory Records', value: summary?.memory_records ?? 0, icon: Database, color: 'text-purple-400' },
    { label: 'Guardrail Events', value: summary?.guardrail_events ?? 0, icon: ShieldAlert, color: 'text-orange-400' },
  ];

  return (
    <div>
      <PageHeader
        title="Platform Dashboard"
        subtitle="Live telemetry derived directly from persisted agent runs, tool steps, memory, and guardrail events."
      />

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:gap-4">
        {kpis.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="card-surface p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-400">{label}</span>
              <Icon className={`h-4 w-4 ${color}`} />
            </div>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-white">{value}</p>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="card-surface p-5">
          <h2 className="text-sm font-semibold text-slate-200">Execution Trends</h2>
          <p className="mb-4 text-xs text-slate-400">Daily total, completed, and failed/limited runs</p>
          <div className="h-64">
            {analytics?.execution_trends.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={analytics.execution_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#232A3B" />
                  <XAxis dataKey="date" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#11141C', borderColor: '#232A3B', fontSize: 12 }}
                  />
                  <Area type="monotone" dataKey="total" stroke="#6366F1" fill="#6366F1" fillOpacity={0.2} />
                  <Area type="monotone" dataKey="completed" stroke="#10B981" fill="#10B981" fillOpacity={0.18} />
                  <Area type="monotone" dataKey="failed" stroke="#F43F5E" fill="#F43F5E" fillOpacity={0.15} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No agent runs recorded yet. Launch a run in Agent Playground or Scenario Runner.
              </div>
            )}
          </div>
        </div>

        <div className="card-surface p-5">
          <h2 className="text-sm font-semibold text-slate-200">Tool Usage Distribution</h2>
          <p className="mb-4 text-xs text-slate-400">Number of invocations per registered tool</p>
          <div className="h-64">
            {analytics?.tool_usage.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.tool_usage}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#232A3B" />
                  <XAxis dataKey="name" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#11141C', borderColor: '#232A3B', fontSize: 12 }}
                  />
                  <Bar dataKey="count" fill="#6366F1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No tool executions recorded yet.
              </div>
            )}
          </div>
        </div>

        <div className="card-surface p-5">
          <h2 className="text-sm font-semibold text-slate-200">Status Distribution</h2>
          <p className="mb-4 text-xs text-slate-400">Outcome breakdown across all runs</p>
          <div className="h-64">
            {analytics?.status_distribution.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={analytics.status_distribution}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={85}
                    paddingAngle={3}
                  >
                    {analytics.status_distribution.map((entry, idx) => (
                      <Cell key={entry.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: '#11141C', borderColor: '#232A3B', fontSize: 12 }}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No run statuses yet.
              </div>
            )}
          </div>
        </div>

        <div className="card-surface p-5">
          <h2 className="text-sm font-semibold text-slate-200">Agent Level Distribution</h2>
          <p className="mb-4 text-xs text-slate-400">Runs executed across L2, L3, L4, and Scenario B</p>
          <div className="h-64">
            {analytics?.level_distribution.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.level_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#232A3B" />
                  <XAxis dataKey="level" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#11141C', borderColor: '#232A3B', fontSize: 12 }}
                  />
                  <Bar dataKey="count" fill="#10B981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No agent runs recorded yet.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Duration series */}
      <div className="mt-4 card-surface p-5">
        <h2 className="text-sm font-semibold text-slate-200">Recent Run Execution Duration (seconds)</h2>
        <div className="mt-3 h-56">
          {analytics?.duration_series.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.duration_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#232A3B" />
                <XAxis dataKey="run_id" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#11141C', borderColor: '#232A3B', fontSize: 12 }}
                />
                <Bar dataKey="duration_seconds" fill="#38BDF8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-slate-500">
              Completed run durations will appear here.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
