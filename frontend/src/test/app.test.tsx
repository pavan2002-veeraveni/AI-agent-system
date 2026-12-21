import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StatusBadge } from '../components/common/StatusBadge';
import { ErrorBoundary } from '../components/common/ErrorBoundary';
import { DocumentationPage } from '../pages/DocumentationPage';
import { AssistantPage } from '../pages/AssistantPage';
import { ToolsRegistryPage } from '../pages/ToolsRegistryPage';
import { MemoryExplorerPage } from '../pages/MemoryExplorerPage';
import { GuardrailMonitorPage } from '../pages/GuardrailMonitorPage';
import { ScenarioRunnerPage } from '../pages/ScenarioRunnerPage';
import { api } from '../services/api';

vi.mock('../services/api', () => ({
  api: {
    listConversations: vi.fn().mockResolvedValue([]),
    getConversation: vi.fn(),
    chatAssistant: vi.fn().mockResolvedValue({
      mode: 'L0',
      conversation_id: null,
      reply: 'I cannot read local files without tools.',
      llm_provider: 'openrouter',
      memory_used: false,
    }),
    deleteConversation: vi.fn(),
    listTools: vi.fn().mockResolvedValue([
      {
        name: 'calculator',
        description: 'AST arithmetic evaluator',
        argument_schema: { type: 'object', required: ['expression'], properties: { expression: { type: 'string' } } },
        required: ['expression'],
        requires_approval: false,
        is_enabled: true,
        timeout_seconds: 5,
        execution_count: 7,
      },
      {
        name: 'write_file',
        description: 'Write file to artifacts/',
        argument_schema: { type: 'object', required: ['path', 'content'], properties: {} },
        required: ['path', 'content'],
        requires_approval: true,
        is_enabled: true,
        timeout_seconds: 5,
        execution_count: 2,
      },
    ]),
    executeTool: vi.fn().mockResolvedValue({ status: 'success', output: '1024' }),
    listMemories: vi.fn().mockResolvedValue([
      {
        id: '1',
        memory_key: 'project_deadline',
        memory_value: '30 December 2026',
        memory_type: 'fact',
        scope: 'global',
        created_at: '2026-12-21T00:00:00Z',
        updated_at: '2026-12-21T00:00:00Z',
      },
    ]),
    saveMemory: vi.fn().mockResolvedValue({}),
    deleteMemory: vi.fn().mockResolvedValue({ deleted: true }),
    getGuardrailSummary: vi.fn().mockResolvedValue({
      total: 3,
      by_severity: { warning: 2, critical: 1 },
      by_type: { step_limit: 1 },
    }),
    listGuardrailEvents: vi.fn().mockResolvedValue([
      {
        id: 'e1',
        run_id: null,
        event_type: 'security_violation',
        description: 'Blocked AST call',
        severity: 'critical',
        created_at: '2026-12-21T00:00:00Z',
      },
    ]),
    listPendingApprovals: vi.fn().mockResolvedValue([
      {
        id: 'a1',
        run_id: 'r1',
        tool_name: 'write_file',
        requested_action: 'Write routing.csv',
        arguments: { path: 'routing.csv' },
        status: 'pending',
        requested_at: '2026-12-21T00:00:00Z',
        resolved_at: null,
      },
    ]),
    approveRequest: vi.fn().mockResolvedValue({ executed: true }),
    rejectRequest: vi.fn().mockResolvedValue({ executed: false }),
    previewTickets: vi.fn().mockResolvedValue({
      file: 'tickets.json',
      count: 1,
      tickets: [
        { ticket_id: 'T002', customer_id: 'C1', priority: 'critical', subject: 'API outage', description: 'outage' },
      ],
    }),
    runSupportRouter: vi.fn().mockResolvedValue({
      run_id: 'r1',
      status: 'awaiting_approval',
      approval_id: 'a1',
      total_tickets: 1,
      escalated_count: 1,
      by_category: { billing: 0, bug: 1, 'how-to': 0 },
      classifications: [
        { ticket_id: 'T002', category: 'bug', priority: 'critical', escalated: true, reason: 'Service outage' },
      ],
      csv_preview: 'ticket_id,category,priority,escalated,reason\nT002,bug,critical,true,Service outage\n',
      artifact_path: null,
    }),
    scenarioArtifactUrl: vi.fn().mockReturnValue('/api/v1/scenarios/support-router/artifacts/r1'),
  },
}));

const renderWithProviders = (ui: React.ReactElement) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  );
};

const Thrower = () => {
  throw new Error('Boom');
};

describe('Agentic AI Platform Frontend', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders StatusBadge with formatted text', () => {
    render(<StatusBadge value="awaiting_approval" />);
    expect(screen.getByText('awaiting approval')).toBeInTheDocument();
  });

  it('ErrorBoundary catches render errors cleanly', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    render(
      <ErrorBoundary>
        <Thrower />
      </ErrorBoundary>
    );
    expect(screen.getByText('Something went wrong')).toBeInTheDocument();
    expect(screen.getByText('Boom')).toBeInTheDocument();
    spy.mockRestore();
  });

  it('renders DocumentationPage covering L0 through L4', () => {
    renderWithProviders(<DocumentationPage />);
    expect(screen.getByText('Platform Documentation')).toBeInTheDocument();
    expect(screen.getByText('Stateless Assistant')).toBeInTheDocument();
    expect(screen.getByText('Multi-Agent System')).toBeInTheDocument();
  });

  it('AssistantPage sends L0 prompt and displays reply', async () => {
    renderWithProviders(<AssistantPage />);
    const input = screen.getByPlaceholderText('Ask a stateless L0 question...');
    fireEvent.change(input, { target: { value: 'How many words are in notes.txt?' } });
    fireEvent.click(screen.getByText('Send'));
    await waitFor(() => {
      expect(api.chatAssistant).toHaveBeenCalledWith({
        prompt: 'How many words are in notes.txt?',
        mode: 'L0',
        conversation_id: null,
      });
      expect(screen.getByText('I cannot read local files without tools.')).toBeInTheDocument();
    });
  });

  it('ToolsRegistryPage renders schemas and approval badge', async () => {
    renderWithProviders(<ToolsRegistryPage />);
    await waitFor(() => {
      expect(screen.getByText('Approval Required')).toBeInTheDocument();
      expect(screen.getAllByText('AST arithmetic evaluator').length).toBeGreaterThanOrEqual(1);
    });
  });

  it('MemoryExplorerPage displays persisted memories and saves new fact', async () => {
    renderWithProviders(<MemoryExplorerPage />);
    await waitFor(() => {
      expect(screen.getByText('project_deadline')).toBeInTheDocument();
      expect(screen.getByText('30 December 2026')).toBeInTheDocument();
    });
    fireEvent.change(screen.getByPlaceholderText('Key (e.g. project_deadline)'), {
      target: { value: 'owner' },
    });
    fireEvent.change(screen.getByPlaceholderText('Value (e.g. 30 December 2026)'), {
      target: { value: 'Platform Team' },
    });
    fireEvent.click(screen.getByText('Store Fact'));
    await waitFor(() => {
      expect(api.saveMemory).toHaveBeenCalled();
    });
  });

  it('GuardrailMonitorPage lists events and handles approve click', async () => {
    renderWithProviders(<GuardrailMonitorPage />);
    await waitFor(() => {
      expect(screen.getByText('Blocked AST call')).toBeInTheDocument();
      expect(screen.getByText('Pending Human Approvals')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Approve'));
    await waitFor(() => {
      expect(api.approveRequest).toHaveBeenCalled();
    });
  });

  it('ScenarioRunnerPage shows approval gate after running router', async () => {
    renderWithProviders(<ScenarioRunnerPage />);
    await waitFor(() => {
      expect(screen.getByText('API outage')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Run Ticket Router'));
    await waitFor(() => {
      expect(screen.getByText(/Explicit Approval Required/i)).toBeInTheDocument();
      expect(screen.getByText('Approve & Write CSV')).toBeInTheDocument();
    });
  });
});
