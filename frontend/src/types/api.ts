export interface SystemInfo {
  app_env: string;
  llm_provider: string;
  llm_model: string;
  has_live_llm_credentials: boolean;
  database_dialect: string;
  max_steps: number;
  model_max_retries: number;
  tool_timeout_seconds: number;
  max_replans: number;
}

export interface DashboardSummary {
  total_runs: number;
  successful_runs: number;
  failed_runs: number;
  active_runs: number;
  total_tool_executions: number;
  avg_execution_time_seconds: number;
  memory_records: number;
  guardrail_events: number;
}

export interface DashboardAnalytics {
  execution_trends: { date: string; total: number; completed: number; failed: number }[];
  status_distribution: { name: string; value: number }[];
  tool_usage: { name: string; count: number }[];
  level_distribution: { level: string; count: number }[];
  duration_series: { run_id: string; level: string; duration_seconds: number; steps: number }[];
}

export interface ConversationSummary {
  id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatMessage {
  id: string;
  role: string;
  content: string;
  created_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface ChatResponse {
  mode: 'L0' | 'L1';
  conversation_id: string | null;
  reply: string;
  llm_provider: string;
  memory_used: boolean;
  message_count?: number;
}

export interface AgentStep {
  id: string;
  step_number: number;
  role: string;
  action: string;
  tool_name: string | null;
  tool_arguments: Record<string, unknown> | null;
  observation: string | null;
  status: string;
  execution_duration: number;
  created_at: string | null;
}

export interface AgentRun {
  id: string;
  conversation_id: string | null;
  goal: string;
  agent_level: string;
  status: string;
  total_steps: number;
  final_answer: string | null;
  llm_provider: string;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number;
  error_message: string | null;
  steps?: AgentStep[];
  trace_id?: string | null;
  trace_data?: TraceData | null;
}

export interface ToolInfo {
  name: string;
  description: string;
  argument_schema: Record<string, unknown>;
  required: string[];
  requires_approval: boolean;
  is_enabled: boolean;
  timeout_seconds: number | null;
  execution_count: number;
}

export interface MemoryItem {
  id: string;
  memory_key: string;
  memory_value: string;
  memory_type: string;
  scope: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface TraceSummary {
  id: string;
  run_id: string;
  goal: string;
  agent_level: string;
  status: string;
  total_steps: number;
  trace_file_path: string | null;
  created_at: string | null;
}

export interface TraceData {
  run_id: string;
  goal: string;
  agent_level: string;
  status: string;
  llm_provider: string;
  total_steps: number;
  final_answer: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  replans_used?: number;
  steps: {
    step: number;
    role: string;
    action: string;
    tool_name: string | null;
    arguments: Record<string, unknown>;
    observation: string | null;
    status: string;
    duration_seconds: number;
    timestamp: string | null;
  }[];
  [key: string]: unknown;
}

export interface TraceDetail {
  id: string;
  run_id: string;
  trace_file_path: string | null;
  created_at: string | null;
  trace_data: TraceData;
}

export interface ReplayPlan {
  source_run_id: string;
  goal: string;
  skipped_write_operations: number;
  steps: {
    step: number;
    action: string;
    tool_name?: string;
    replay_mode: string;
    reason: string;
  }[];
}

export interface TicketInput {
  ticket_id: string;
  subject: string;
  description: string;
  priority: string;
  customer_id: string;
}

export interface TicketClassification {
  ticket_id: string;
  category: 'billing' | 'bug' | 'how-to';
  priority: string;
  escalated: boolean;
  reason: string;
}

export interface ScenarioResult {
  run_id: string;
  status: string;
  approval_id: string | null;
  total_tickets: number;
  escalated_count: number;
  by_category: Record<string, number>;
  classifications: TicketClassification[];
  csv_preview: string;
  artifact_path: string | null;
  final_answer?: string;
}

export interface GuardrailEvent {
  id: string;
  run_id: string | null;
  event_type: string;
  description: string;
  severity: string;
  created_at: string | null;
}

export interface GuardrailSummary {
  total: number;
  by_type: Record<string, number>;
  by_severity: Record<string, number>;
}

export interface ApprovalRequest {
  id: string;
  run_id: string | null;
  tool_name: string;
  requested_action: string;
  arguments: Record<string, unknown>;
  status: string;
  requested_at: string | null;
  resolved_at: string | null;
}
