/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from 'react';
import {
  FileText,
  HeartPulse,
  History,
  Home,
  Menu,
  MessageSquare,
  Moon,
  Sun,
  X,
} from 'lucide-react';
import { ChatWorkspace } from './components/ChatWorkspace';
import { HistoryView } from './components/HistoryView';
import { HomeDashboard } from './components/HomeDashboard';
import { KnowledgeDirectory } from './components/KnowledgeDirectory';
import { ReportAnalyzer } from './components/ReportAnalyzer';
import {
  checkBackendHealth,
  clearAnonymousSession,
} from './services/api';
import { ChatMessage, ChatSession } from './types/healthcare';

type ActiveTab = 'home' | 'chat' | 'reports' | 'history' | 'specialists';

const TOP_NAV_ITEMS: {
  id: Exclude<ActiveTab, 'specialists'>;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: 'home', label: 'Home', icon: Home },
  { id: 'chat', label: 'Chat', icon: MessageSquare },
  { id: 'reports', label: 'Reports', icon: FileText },
  { id: 'history', label: 'History', icon: History },
];

function createEmptySession(): ChatSession {
  return {
    id: `session-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    sessionToken: null,
    title: 'New Consultation',
    updatedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    messages: [],
  };
}

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>('home');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(false);
  const [backendOnline, setBackendOnline] = useState(false);

  const [sessions, setSessions] = useState<ChatSession[]>(() => [createEmptySession()]);
  const [activeSessionId, setActiveSessionId] = useState<string>(() => sessions[0]?.id ?? '');
  const [draftPrompt, setDraftPrompt] = useState('');
  const [autoSendQuery, setAutoSendQuery] = useState('');
  const [pendingReportFile, setPendingReportFile] = useState<File | null>(null);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
  }, [darkMode]);

  useEffect(() => {
    let mounted = true;
    async function probeHealth() {
      const health = await checkBackendHealth();
      if (mounted) {
        setBackendOnline(Boolean(health && health.status === 'ok'));
      }
    }
    probeHealth();

    const intervalMs = backendOnline ? 30000 : 4000;
    const intervalId = window.setInterval(probeHealth, intervalMs);
    const handleFocus = () => {
      probeHealth();
    };
    window.addEventListener('focus', handleFocus);

    return () => {
      mounted = false;
      window.clearInterval(intervalId);
      window.removeEventListener('focus', handleFocus);
    };
  }, [backendOnline]);

  function handleCreateSession() {
    const fresh = createEmptySession();
    setSessions((prev) => [fresh, ...prev]);
    setActiveSessionId(fresh.id);
    setActiveTab('chat');
  }

  async function handleDeleteSession(id: string) {
    const target = sessions.find((s) => s.id === id);
    if (target?.sessionToken) {
      try {
        await clearAnonymousSession(target.id, target.sessionToken);
      } catch {
        // Continue clearing local session memory cleanly
      }
    }

    setSessions((prev) => {
      const remaining = prev.filter((s) => s.id !== id);
      if (remaining.length === 0) {
        const fresh = createEmptySession();
        setActiveSessionId(fresh.id);
        return [fresh];
      }
      if (activeSessionId === id) {
        setActiveSessionId(remaining[0].id);
      }
      return remaining;
    });
  }

  function handleUpdateMessages(
    sessionId: string,
    messages: ChatMessage[],
    titleHint?: string,
    serverSessionId?: string,
    serverSessionToken?: string | null
  ) {
    const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const nextId = serverSessionId || sessionId;
    setSessions((prev) =>
      prev.map((session) =>
        session.id === sessionId
          ? {
              ...session,
              id: nextId,
              sessionToken: serverSessionToken !== undefined ? serverSessionToken : session.sessionToken,
              messages,
              title: titleHint || session.title,
              updatedAt: timestamp,
            }
          : session
      )
    );
    if (serverSessionId && activeSessionId === sessionId) {
      setActiveSessionId(serverSessionId);
    }
  }

  function handleAskQuestionFromHome(question: string) {
    const fresh = createEmptySession();
    setSessions((prev) => [fresh, ...prev]);
    setActiveSessionId(fresh.id);
    if (question.trim()) {
      setAutoSendQuery(question.trim());
    }
    setActiveTab('chat');
  }

  function handleOpenChatSession(sessionId: string) {
    setActiveSessionId(sessionId);
    setActiveTab('chat');
  }

  function handleNavigateReports(file?: File) {
    if (file) {
      setPendingReportFile(file);
    }
    setActiveTab('reports');
  }

  function handleAskDepartment(promptText: string) {
    const fresh = createEmptySession();
    setSessions((prev) => [fresh, ...prev]);
    setActiveSessionId(fresh.id);
    setDraftPrompt(promptText);
    setActiveTab('chat');
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F3FAFA] dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-30 h-16 px-4 sm:px-6 lg:px-8 bg-white/95 dark:bg-slate-900/95 backdrop-blur border-b border-teal-100/80 dark:border-slate-800 flex items-center justify-between gap-6">
        {/* Left: Brand Logo */}
        <div className="flex items-center gap-3 min-w-0 shrink-0">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open navigation menu"
            className="md:hidden p-1.5 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-teal-50 dark:hover:bg-slate-800"
          >
            <Menu className="w-5 h-5" />
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('home')}
            className="flex items-center gap-2.5 text-left shrink-0"
          >
            <div className="w-9 h-9 rounded-full bg-teal-500 text-white flex items-center justify-center shadow-xs shrink-0">
              <HeartPulse className="w-5 h-5" />
            </div>
            <div className="leading-tight">
              <div className="text-sm sm:text-base font-bold tracking-tight text-slate-900 dark:text-slate-100 whitespace-nowrap">
                Healthcare Fusion AI
              </div>
              <div className="hidden xl:block text-[11px] text-slate-500 dark:text-slate-400 whitespace-nowrap">
                Your Intelligent Healthcare Information Assistant
              </div>
            </div>
          </button>
        </div>

        {/* Center: Navigation Links */}
        <nav className="hidden md:flex items-center gap-1.5" aria-label="Main navigation">
          {TOP_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive =
              activeTab === item.id ||
              (activeTab === 'specialists' && item.id === 'home');
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium transition-colors whitespace-nowrap shrink-0 ${
                  isActive
                    ? 'bg-teal-50 dark:bg-teal-950/60 text-teal-700 dark:text-teal-300 font-semibold'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100/80 dark:hover:bg-slate-800 hover:text-slate-900 dark:hover:text-slate-100'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Right: Theme Toggle */}
        <div className="flex items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={() => setDarkMode((prev) => !prev)}
            aria-label={darkMode ? 'Switch to light theme' : 'Switch to dark theme'}
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-teal-50 dark:hover:bg-slate-800 transition-colors shrink-0"
          >
            {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </header>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/50"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 w-64 bg-white dark:bg-slate-900 border-r border-teal-100 dark:border-slate-800 flex flex-col">
            <div className="h-16 px-4 flex items-center justify-between border-b border-slate-100 dark:border-slate-800">
              <span className="text-sm font-bold text-slate-900 dark:text-slate-100">Healthcare Fusion AI</span>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <nav className="p-3 space-y-1">
              {TOP_NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setActiveTab(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                      active
                        ? 'bg-teal-50 dark:bg-teal-950/60 text-teal-700 dark:text-teal-300 font-semibold'
                        : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 p-4 sm:p-6 lg:p-7">
        {activeTab === 'home' && (
          <HomeDashboard
            sessions={sessions}
            backendOnline={backendOnline}
            onAskQuestion={handleAskQuestionFromHome}
            onOpenChatSession={handleOpenChatSession}
            onNavigateReports={handleNavigateReports}
            onNavigateSpecialists={() => setActiveTab('specialists')}
            onNavigateHistory={() => setActiveTab('history')}
          />
        )}

        {activeTab === 'chat' && (
          <div className="max-w-[1380px] mx-auto h-[calc(100vh-128px)] min-h-[560px]">
            <ChatWorkspace
              sessions={sessions}
              activeSessionId={activeSessionId}
              onSelectSession={setActiveSessionId}
              onCreateSession={handleCreateSession}
              onDeleteSession={handleDeleteSession}
              onUpdateMessages={handleUpdateMessages}
              backendOnline={backendOnline}
              onBackendReachable={() => setBackendOnline(true)}
              draftPrompt={draftPrompt}
              onClearDraftPrompt={() => setDraftPrompt('')}
              autoSendQuery={autoSendQuery}
              onClearAutoSend={() => setAutoSendQuery('')}
            />
          </div>
        )}

        {activeTab === 'reports' && (
          <ReportAnalyzer
            backendOnline={backendOnline}
            initialFile={pendingReportFile}
            onClearInitialFile={() => setPendingReportFile(null)}
          />
        )}

        {activeTab === 'history' && (
          <HistoryView
            sessions={sessions}
            onOpenSession={handleOpenChatSession}
            onCreateSession={handleCreateSession}
            onDeleteSession={handleDeleteSession}
            onOpenDirectory={() => setActiveTab('specialists')}
          />
        )}

        {activeTab === 'specialists' && (
          <KnowledgeDirectory onAskDepartment={handleAskDepartment} />
        )}
      </main>
    </div>
  );
}
