import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StatusBadge } from '../components/common/StatusBadge';
import { ErrorBoundary } from '../components/common/ErrorBoundary';
import { AppLayout } from '../layouts/AppLayout';
import { AssistantPage } from '../pages/AssistantPage';
import { api } from '../services/api';

vi.mock('../services/api', () => ({
  api: {
    getSystemInfo: vi.fn().mockResolvedValue({
      app_env: 'development',
      llm_provider: 'openrouter',
      llm_model: 'openai/gpt-4o-mini',
      has_live_llm_credentials: true,
      database_dialect: 'sqlite',
      max_steps: 8,
      model_max_retries: 3,
      tool_timeout_seconds: 5,
      max_replans: 3,
    }),
    listConversations: vi.fn().mockResolvedValue([
      {
        id: 'conv-1',
        title: 'Deadline Check',
        status: 'active',
        created_at: '2026-12-21T00:00:00Z',
        updated_at: '2026-12-21T00:00:00Z',
        message_count: 2,
      },
    ]),
    getConversation: vi.fn().mockResolvedValue({
      id: 'conv-1',
      title: 'Deadline Check',
      status: 'active',
      created_at: '2026-12-21T00:00:00Z',
      updated_at: '2026-12-21T00:00:00Z',
      messages: [
        { id: 'm1', role: 'user', content: 'What is my project deadline?', created_at: '2026-12-21T00:00:00Z' },
        { id: 'm2', role: 'assistant', content: '30 December 2026', created_at: '2026-12-21T00:00:01Z' },
      ],
    }),
    chatAssistant: vi.fn().mockResolvedValue({
      mode: 'L0',
      conversation_id: null,
      reply: 'I cannot read local files without tools.',
      llm_provider: 'openrouter',
      memory_used: false,
    }),
    deleteConversation: vi.fn().mockResolvedValue({ deleted: true }),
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

describe('AI Assistant Frontend', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders StatusBadge with formatted text', () => {
    render(<StatusBadge value="awaiting_approval" />);
    expect(screen.getByText('awaiting approval')).toBeInTheDocument();
  });

  it('ErrorBoundary catches render errors cleanly', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => { });
    render(
      <ErrorBoundary>
        <Thrower />
      </ErrorBoundary>
    );
    expect(screen.getByText('Something went wrong')).toBeInTheDocument();
    expect(screen.getByText('Boom')).toBeInTheDocument();
    spy.mockRestore();
  });

  it('AppLayout renders clean header with no left sidebar', async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/']}>
          <Routes>
            <Route path="/" element={<AppLayout />}>
              <Route index element={<AssistantPage />} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    );
    await waitFor(() => {
      expect(screen.getByText('openrouter')).toBeInTheDocument();
    });
    expect(container.querySelector('aside')).toBeNull();
    expect(container.querySelector('nav')).toBeNull();
    expect(screen.queryByText('Agent Playground')).not.toBeInTheDocument();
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

  it('AssistantPage switches to L1 memory mode and loads saved conversation', async () => {
    renderWithProviders(<AssistantPage />);
    fireEvent.click(screen.getByText('L1 Memory'));
    await waitFor(() => {
      expect(screen.getByText('Deadline Check')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Deadline Check'));
    await waitFor(() => {
      expect(screen.getByText('30 December 2026')).toBeInTheDocument();
    });
  });
});
