import React, { useMemo, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  Clock,
  MessageSquare,
  Plus,
  Search,
  Trash2,
} from 'lucide-react';
import { ChatSession } from '../types/healthcare';

interface HistoryViewProps {
  sessions: ChatSession[];
  onOpenSession: (id: string) => void;
  onCreateSession: () => void;
  onDeleteSession: (id: string) => void;
  onOpenDirectory: () => void;
}

export const HistoryView: React.FC<HistoryViewProps> = ({
  sessions,
  onOpenSession,
  onCreateSession,
  onDeleteSession,
  onOpenDirectory,
}) => {
  const [searchQuery, setSearchQuery] = useState('');

  const filteredSessions = useMemo(() => {
    const nonEmpty = sessions.filter((s) => s.messages.length > 0);
    const q = searchQuery.trim().toLowerCase();
    if (!q) return nonEmpty;
    return nonEmpty.filter((s) => {
      if (s.title.toLowerCase().includes(q)) return true;
      return s.messages.some((m) => m.content.toLowerCase().includes(q));
    });
  }, [sessions, searchQuery]);

  return (
    <div className="max-w-5xl mx-auto space-y-5">
      <div className="rounded-2xl border border-teal-100/90 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-[0_6px_24px_-6px_rgba(13,148,136,0.08)] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-bold text-slate-900 dark:text-slate-100">
            Session Consultations
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Review, resume, or clear temporary consultations from this browser visit. Nothing is stored permanently.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search past chats..."
              className="pl-9 pr-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs text-slate-900 dark:text-slate-100 w-52"
            />
          </div>

          <button
            type="button"
            onClick={onOpenDirectory}
            className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 dark:border-slate-700 bg-teal-50/70 dark:bg-slate-800 hover:bg-teal-100/70 px-3.5 py-2 text-xs font-semibold text-teal-800 dark:text-teal-300 transition-colors whitespace-nowrap"
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>15 Departments & 20 Modules</span>
          </button>

          <button
            type="button"
            onClick={onCreateSession}
            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white px-4 py-2 text-xs font-semibold transition-colors whitespace-nowrap"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New Chat</span>
          </button>
        </div>
      </div>

      <div className="rounded-2xl border border-teal-100/90 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-[0_6px_24px_-6px_rgba(13,148,136,0.08)] divide-y divide-slate-100 dark:divide-slate-800">
        {filteredSessions.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <Clock className="w-7 h-7 text-slate-400 mx-auto" />
            <div className="text-sm font-medium text-slate-700 dark:text-slate-300">
              No matching consultations found
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Start a new consultation or adjust your search filter.
            </p>
          </div>
        ) : (
          filteredSessions.map((session) => {
            const lastMsg = session.messages[session.messages.length - 1];
            return (
              <div
                key={session.id}
                className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-teal-50/30 dark:hover:bg-slate-800/40 transition-colors"
              >
                <div className="flex items-start gap-3.5 min-w-0">
                  <div className="w-10 h-10 rounded-full bg-teal-50 dark:bg-teal-950/60 text-teal-600 dark:text-teal-400 flex items-center justify-center shrink-0">
                    <MessageSquare className="w-4 h-4" />
                  </div>
                  <div className="min-w-0 space-y-1">
                    <div className="text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">
                      {session.title}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 tabular-nums">
                      {session.updatedAt} · {session.messages.length} messages
                    </div>
                    {lastMsg && (
                      <p className="text-xs text-slate-600 dark:text-slate-400 line-clamp-1">
                        {lastMsg.content}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => onOpenSession(session.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 dark:border-slate-700 bg-white dark:bg-slate-800 hover:border-teal-500 px-3.5 py-2 text-xs font-semibold text-teal-700 dark:text-teal-300 transition-colors whitespace-nowrap"
                  >
                    <span>Open Chat</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                  {sessions.length > 1 && (
                    <button
                      type="button"
                      onClick={() => onDeleteSession(session.id)}
                      aria-label={`Delete ${session.title}`}
                      className="p-2 rounded-xl text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
