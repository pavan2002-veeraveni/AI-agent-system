import axios from 'axios';
import type {
  AgentRun,
  AgentStep,
  ApprovalRequest,
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  DashboardAnalytics,
  DashboardSummary,
  GuardrailEvent,
  GuardrailSummary,
  MemoryItem,
  ReplayPlan,
  ScenarioResult,
  SystemInfo,
  TicketInput,
  ToolInfo,
  TraceDetail,
  TraceSummary,
} from '../types/api';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export const http = axios.create({
  baseURL: BASE_URL,
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
});

export const api = {
  // Dashboard
  getDashboardSummary: () => http.get<DashboardSummary>('/dashboard/summary').then((r) => r.data),
  getDashboardAnalytics: () => http.get<DashboardAnalytics>('/dashboard/analytics').then((r) => r.data),
  getSystemInfo: () => http.get<SystemInfo>('/dashboard/system-info').then((r) => r.data),

  // Assistant (L0/L1)
  chatAssistant: (payload: { prompt: string; mode: 'L0' | 'L1'; conversation_id?: string | null }) =>
    http.post<ChatResponse>('/assistant/chat', payload).then((r) => r.data),
  listConversations: () => http.get<ConversationSummary[]>('/assistant/conversations').then((r) => r.data),
  getConversation: (id: string) => http.get<ConversationDetail>(`/assistant/conversations/${id}`).then((r) => r.data),
  deleteConversation: (id: string) => http.delete(`/assistant/conversations/${id}`).then((r) => r.data),

  // Agents (L2/L3/L4)
  runAgent: (payload: { goal: string; agent_level: 'L2' | 'L3' | 'L4'; max_steps?: number }) =>
    http.post<AgentRun>('/agent/run', payload).then((r) => r.data),
  listRuns: (params?: { agent_level?: string; status?: string }) =>
    http.get<AgentRun[]>('/agent/runs', { params }).then((r) => r.data),
  getRun: (id: string) => http.get<AgentRun>(`/agent/runs/${id}`).then((r) => r.data),
  getRunSteps: (id: string) => http.get<AgentStep[]>(`/agent/runs/${id}/steps`).then((r) => r.data),
  cancelRun: (id: string) => http.post<AgentRun>(`/agent/runs/${id}/cancel`).then((r) => r.data),

  // Tools
  listTools: () => http.get<ToolInfo[]>('/tools').then((r) => r.data),
  executeTool: (name: string, argumentsPayload: Record<string, unknown>, approvalId?: string) =>
    http
      .post(`/tools/${name}/execute`, { arguments: argumentsPayload, approval_id: approvalId })
      .then((r) => r.data),

  // Memory
  listMemories: () => http.get<MemoryItem[]>('/memory').then((r) => r.data),
  saveMemory: (payload: {
    key: string;
    value: string;
    memory_type?: string;
    scope?: string;
    allow_overwrite?: boolean;
  }) => http.post<MemoryItem>('/memory', payload).then((r) => r.data),
  deleteMemory: (key: string) => http.delete(`/memory/${encodeURIComponent(key)}`).then((r) => r.data),

  // Traces
  listTraces: () => http.get<TraceSummary[]>('/traces').then((r) => r.data),
  getTrace: (runId: string) => http.get<TraceDetail>(`/traces/${runId}`).then((r) => r.data),
  getReplayPlan: (runId: string) => http.post<ReplayPlan>(`/traces/${runId}/replay-plan`).then((r) => r.data),
  traceDownloadUrl: (runId: string) => `${BASE_URL}/traces/${runId}/download`,

  // Scenarios
  previewTickets: () =>
    http
      .get<{ file: string; count: number; tickets: TicketInput[] }>('/scenarios/support-router/input')
      .then((r) => r.data),
  runSupportRouter: (payload?: { input_file?: string; output_file?: string; approval_id?: string }) =>
    http.post<ScenarioResult>('/scenarios/support-router/run', payload || {}).then((r) => r.data),
  getScenarioResults: (runId: string) =>
    http.get<ScenarioResult>(`/scenarios/support-router/results/${runId}`).then((r) => r.data),
  scenarioArtifactUrl: (runId: string) => `${BASE_URL}/scenarios/support-router/artifacts/${runId}`,

  // Approvals
  listPendingApprovals: () => http.get<ApprovalRequest[]>('/approvals/pending').then((r) => r.data),
  listApprovals: () => http.get<ApprovalRequest[]>('/approvals').then((r) => r.data),
  approveRequest: (id: string) => http.post(`/approvals/${id}/approve`).then((r) => r.data),
  rejectRequest: (id: string) => http.post(`/approvals/${id}/reject`).then((r) => r.data),

  // Guardrails
  listGuardrailEvents: (params?: { event_type?: string; severity?: string }) =>
    http.get<GuardrailEvent[]>('/guardrails/events', { params }).then((r) => r.data),
  getGuardrailSummary: () => http.get<GuardrailSummary>('/guardrails/summary').then((r) => r.data),
};
