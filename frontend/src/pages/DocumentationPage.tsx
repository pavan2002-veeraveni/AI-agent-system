import React from 'react';
import { BookOpen } from 'lucide-react';
import { PageHeader } from '../components/common/Primitives';

const LEVELS = [
  { level: 'L0', title: 'Stateless Assistant', desc: 'Single prompt-completion request. Zero memory, zero tools, zero loops.' },
  { level: 'L1', title: 'Memory-Enabled Assistant', desc: 'Persisted conversation history and durable key-value long-term memory.' },
  { level: 'L2', title: 'Tool-Calling Assistant', desc: 'Typed JSON-schema tools executed under strict validation, timeouts, and approvals.' },
  { level: 'L3', title: 'Autonomous Agent', desc: 'Bounded Reason → Act → Observe loop with MAX_STEPS termination and structured traces.' },
  { level: 'L4', title: 'Multi-Agent System', desc: 'Planner–Executor architecture with explicit handoffs, failure detection, and replanning.' },
];

export const DocumentationPage: React.FC = () => (
  <div>
    <PageHeader
      title="Platform Documentation"
      subtitle="Overview of the L0 → L4 progression, API surface, and verification workflows."
    />

    <div className="card-surface p-5 mb-6">
      <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
        <BookOpen className="h-4 w-4 text-accent" /> Five Levels of Agentic AI
      </h2>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-5">
        {LEVELS.map((item) => (
          <div key={item.level} className="rounded-lg border border-borderline bg-panel p-4">
            <span className="font-mono text-xs font-semibold text-indigo-300">{item.level}</span>
            <h3 className="mt-1 text-sm font-medium text-white">{item.title}</h3>
            <p className="mt-1.5 text-xs text-slate-400">{item.desc}</p>
          </div>
        ))}
      </div>
    </div>

    <div className="card-surface p-5">
      <h2 className="mb-3 text-sm font-semibold text-white">REST API Endpoints (/api/v1)</h2>
      <pre className="overflow-x-auto rounded-lg bg-canvas p-4 font-mono text-xs text-slate-300">
{`POST   /api/v1/assistant/chat
GET    /api/v1/assistant/conversations
GET    /api/v1/assistant/conversations/{id}
DELETE /api/v1/assistant/conversations/{id}

POST   /api/v1/agent/run
GET    /api/v1/agent/runs
GET    /api/v1/agent/runs/{id}
GET    /api/v1/agent/runs/{id}/steps
POST   /api/v1/agent/runs/{id}/cancel

GET    /api/v1/tools
GET    /api/v1/tools/{name}
POST   /api/v1/tools/{name}/execute

GET    /api/v1/memory
POST   /api/v1/memory
GET    /api/v1/memory/{key}
DELETE /api/v1/memory/{key}

GET    /api/v1/traces
GET    /api/v1/traces/{run_id}
GET    /api/v1/traces/{run_id}/download
POST   /api/v1/traces/{run_id}/replay-plan

GET    /api/v1/scenarios/support-router/input
POST   /api/v1/scenarios/support-router/run
GET    /api/v1/scenarios/support-router/results/{run_id}
GET    /api/v1/scenarios/support-router/artifacts/{run_id}

GET    /api/v1/approvals/pending
POST   /api/v1/approvals/{id}/approve
POST   /api/v1/approvals/{id}/reject

GET    /api/v1/guardrails/events
GET    /api/v1/guardrails/summary

GET    /api/v1/dashboard/summary
GET    /api/v1/dashboard/analytics
GET    /api/v1/dashboard/system-info`}
      </pre>
    </div>
  </div>
);
