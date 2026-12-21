import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, Loader2, Plus, Send, Trash2, User } from 'lucide-react';
import { api } from '../services/api';
import { PageHeader } from '../components/common/Primitives';

interface LocalMessage {
  role: 'user' | 'assistant';
  content: string;
}

export const AssistantPage: React.FC = () => {
  const qc = useQueryClient();
  const [mode, setMode] = useState<'L0' | 'L1'>('L0');
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [l0Messages, setL0Messages] = useState<LocalMessage[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: conversations = [] } = useQuery({
    queryKey: ['conversations'],
    queryFn: api.listConversations,
  });

  const { data: convDetail } = useQuery({
    queryKey: ['conversation', selectedConvId],
    queryFn: () => api.getConversation(selectedConvId!),
    enabled: mode === 'L1' && !!selectedConvId,
  });

  const sendMutation = useMutation({
    mutationFn: (prompt: string) =>
      api.chatAssistant({
        prompt,
        mode,
        conversation_id: mode === 'L1' ? selectedConvId : null,
      }),
    onSuccess: (res, prompt) => {
      setErrorMsg(null);
      if (mode === 'L0') {
        setL0Messages((prev) => [
          ...prev,
          { role: 'user', content: prompt },
          { role: 'assistant', content: res.reply },
        ]);
      } else if (res.conversation_id) {
        setSelectedConvId(res.conversation_id);
        qc.invalidateQueries({ queryKey: ['conversations'] });
        qc.invalidateQueries({ queryKey: ['conversation', res.conversation_id] });
      }
      setInput('');
    },
    onError: (err: any) => {
      setErrorMsg(err?.response?.data?.message || err.message || 'Failed to send message.');
    },
  });

  const deleteConvMutation = useMutation({
    mutationFn: api.deleteConversation,
    onSuccess: (_, id) => {
      if (selectedConvId === id) setSelectedConvId(null);
      qc.invalidateQueries({ queryKey: ['conversations'] });
    },
  });

  const displayedMessages: LocalMessage[] =
    mode === 'L0'
      ? l0Messages
      : (convDetail?.messages || []).map((m) => ({
          role: m.role === 'user' ? 'user' : 'assistant',
          content: m.content,
        }));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sendMutation.isPending) return;
    sendMutation.mutate(trimmed);
  };

  return (
    <div>
      <PageHeader
        title="AI Assistant"
        subtitle="Compare L0 Stateless single-turn completion vs L1 Memory-Enabled persistent conversations."
        actions={
          <div className="flex rounded-lg border border-borderline bg-panel p-1">
            {(['L0', 'L1'] as const).map((lvl) => (
              <button
                key={lvl}
                onClick={() => {
                  setMode(lvl);
                  setErrorMsg(null);
                }}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                  mode === lvl
                    ? 'bg-accent text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {lvl === 'L0' ? 'L0 Stateless' : 'L1 Memory'}
              </button>
            ))}
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        {/* Conversations sidebar (L1) */}
        <div className="card-surface p-4 lg:col-span-1">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              {mode === 'L1' ? 'Saved Conversations' : 'L0 Notice'}
            </h2>
            {mode === 'L1' && (
              <button
                onClick={() => setSelectedConvId(null)}
                className="inline-flex items-center gap-1 rounded-md bg-panel px-2 py-1 text-xs text-slate-300 hover:bg-slate-800"
              >
                <Plus className="h-3.5 w-3.5" /> New
              </button>
            )}
          </div>

          {mode === 'L0' ? (
            <p className="text-xs leading-relaxed text-slate-400">
              L0 mode sends each prompt independently with zero memory and zero tool access. Try asking:{' '}
              <button
                onClick={() => setInput('How many words are in the file notes.txt?')}
                className="mt-2 block text-left text-indigo-300 underline hover:text-indigo-200"
              >
                "How many words are in the file notes.txt?"
              </button>
            </p>
          ) : (
            <div className="space-y-1.5 max-h-[420px] overflow-y-auto">
              {conversations.length === 0 ? (
                <p className="text-xs text-slate-500">No saved conversations yet.</p>
              ) : (
                conversations.map((c) => (
                  <div
                    key={c.id}
                    className={`flex items-center justify-between rounded-lg px-2.5 py-2 text-xs transition cursor-pointer ${
                      selectedConvId === c.id
                        ? 'bg-accent/15 text-indigo-200 border border-accent/25'
                        : 'bg-panel text-slate-300 border border-transparent hover:border-borderline'
                    }`}
                    onClick={() => setSelectedConvId(c.id)}
                  >
                    <div className="min-w-0 flex-1 pr-2">
                      <p className="truncate font-medium">{c.title}</p>
                      <p className="text-[10px] text-slate-500">{c.message_count} messages</p>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        deleteConvMutation.mutate(c.id);
                      }}
                      className="text-slate-500 hover:text-rose-400"
                      aria-label="Delete conversation"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))
              )}
              <button
                onClick={() => setInput('What is my project deadline?')}
                className="mt-2 block text-left text-[11px] text-cyan-300 underline hover:text-cyan-200"
              >
                Try: "What is my project deadline?"
              </button>
            </div>
          )}
        </div>

        {/* Chat Window */}
        <div className="card-surface flex h-[540px] flex-col lg:col-span-3">
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {displayedMessages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center text-slate-500">
                <Bot className="mb-2 h-8 w-8 text-accent/60" />
                <p className="text-sm text-slate-300">
                  {mode === 'L0'
                    ? 'Stateless L0 Assistant ready'
                    : 'Memory-enabled L1 Assistant ready'}
                </p>
                <p className="mt-1 text-xs">
                  {mode === 'L0'
                    ? 'Single prompt-completion without tools or memory.'
                    : 'History and long-term facts are persisted in the database.'}
                </p>
              </div>
            ) : (
              displayedMessages.map((m, idx) => (
                <div
                  key={idx}
                  className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {m.role === 'assistant' && (
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent/20 text-accent">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}
                  <div
                    className={`max-w-[80%] rounded-xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                      m.role === 'user'
                        ? 'bg-accent text-white'
                        : 'bg-panel border border-borderline text-slate-200'
                    }`}
                  >
                    {m.content}
                  </div>
                  {m.role === 'user' && (
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-700 text-slate-200">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))
            )}
            {sendMutation.isPending && (
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Loader2 className="h-4 w-4 animate-spin text-accent" />
                <span>Waiting for response...</span>
              </div>
            )}
          </div>

          {errorMsg && (
            <div className="mx-4 mb-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="border-t border-borderline p-3 flex gap-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                mode === 'L0'
                  ? 'Ask a stateless L0 question...'
                  : 'Chat with L1 memory-enabled assistant...'
              }
              className="input-field"
            />
            <button type="submit" disabled={sendMutation.isPending} className="btn-primary shrink-0">
              <Send className="h-4 w-4" /> Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
