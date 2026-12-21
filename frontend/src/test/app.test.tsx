import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StatusBadge } from '../components/common/StatusBadge';
import { DocumentationPage } from '../pages/DocumentationPage';

describe('UI Components', () => {
  it('renders StatusBadge with formatted text', () => {
    render(<StatusBadge value="awaiting_approval" />);
    expect(screen.getByText('awaiting approval')).toBeInTheDocument();
  });

  it('renders DocumentationPage covering L0 through L4', () => {
    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <DocumentationPage />
        </MemoryRouter>
      </QueryClientProvider>
    );
    expect(screen.getByText('Platform Documentation')).toBeInTheDocument();
    expect(screen.getByText('Stateless Assistant')).toBeInTheDocument();
    expect(screen.getByText('Multi-Agent System')).toBeInTheDocument();
  });
});
