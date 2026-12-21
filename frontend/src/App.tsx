import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppLayout } from './layouts/AppLayout';
import { DashboardPage } from './pages/DashboardPage';
import { AssistantPage } from './pages/AssistantPage';
import { AgentPlaygroundPage } from './pages/AgentPlaygroundPage';
import { ToolsRegistryPage } from './pages/ToolsRegistryPage';
import { MemoryExplorerPage } from './pages/MemoryExplorerPage';
import { ExecutionHistoryPage } from './pages/ExecutionHistoryPage';
import { TraceViewerPage } from './pages/TraceViewerPage';
import { ScenarioRunnerPage } from './pages/ScenarioRunnerPage';
import { GuardrailMonitorPage } from './pages/GuardrailMonitorPage';
import { SettingsPage } from './pages/SettingsPage';
import { DocumentationPage } from './pages/DocumentationPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="assistant" element={<AssistantPage />} />
            <Route path="playground" element={<AgentPlaygroundPage />} />
            <Route path="tools" element={<ToolsRegistryPage />} />
            <Route path="memory" element={<MemoryExplorerPage />} />
            <Route path="runs" element={<ExecutionHistoryPage />} />
            <Route path="traces" element={<TraceViewerPage />} />
            <Route path="scenarios" element={<ScenarioRunnerPage />} />
            <Route path="guardrails" element={<GuardrailMonitorPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="docs" element={<DocumentationPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
