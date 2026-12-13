import React, { useRef, useState } from 'react';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Clock,
  FileText,
  FolderOpen,
  HeartPulse,
  ImagePlus,
  Info,
  MessageSquare,
  Mic,
  Pill,
  Send,
  Siren,
  Stethoscope,
  UploadCloud,
  UserRoundCheck,
} from 'lucide-react';
import { ChatSession } from '../types/healthcare';

interface HomeDashboardProps {
  sessions: ChatSession[];
  backendOnline: boolean;
  onAskQuestion: (question: string) => void;
  onOpenChatSession: (sessionId: string) => void;
  onNavigateReports: (file?: File) => void;
  onNavigateSpecialists: () => void;
  onNavigateHistory: () => void;
}

const SAMPLE_QUESTIONS = [
  'What is diabetes?',
  'I have a cold and cough',
  'What is nasal congestion?',
  'I have a headache',
];

export const HomeDashboard: React.FC<HomeDashboardProps> = ({
  sessions,
  backendOnline,
  onAskQuestion,
  onOpenChatSession,
  onNavigateReports,
  onNavigateSpecialists,
  onNavigateHistory,
}) => {
  const [quickQuestion, setQuickQuestion] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  function handleQuickSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = quickQuestion.trim();
    if (!cleaned) return;
    onAskQuestion(cleaned);
    setQuickQuestion('');
  }

  function handleDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(false);
    const droppedFile = e.dataTransfer.files?.[0];
    if (droppedFile) {
      onNavigateReports(droppedFile);
    }
  }

  const featureCards = [
    {
      id: 'symptom',
      label: 'Symptom Assistance',
      icon: Stethoscope,
      isEmergency: false,
      onClick: () => onAskQuestion('I want to describe my symptoms and check which medical department I need.'),
    },
    {
      id: 'specialist',
      label: 'Find the Right Specialist',
      icon: UserRoundCheck,
      isEmergency: false,
      onClick: onNavigateSpecialists,
    },
    {
      id: 'medication',
      label: 'Medication Information',
      icon: Pill,
      isEmergency: false,
      onClick: () => onAskQuestion('Explain common medication class precautions and side effects safely.'),
    },
    {
      id: 'reports',
      label: 'Understand Medical Reports',
      icon: FileText,
      isEmergency: false,
      onClick: () => onNavigateReports(),
    },
    {
      id: 'wellness',
      label: 'Health & Wellness',
      icon: HeartPulse,
      isEmergency: false,
      onClick: () => onAskQuestion('What preventive health screenings, diet, and lifestyle guidelines should I follow?'),
    },
    {
      id: 'emergency',
      label: 'Emergency Guidance',
      icon: Siren,
      isEmergency: true,
      onClick: () => onAskQuestion('What are the emergency red-flag warning signs that require calling 112 immediately?'),
    },
  ];

  const recentChats = sessions.filter((s) => s.messages.length > 0).slice(0, 3);

  return (
    <div className="max-w-[1380px] mx-auto space-y-5">
      {!backendOnline && (
        <div className="rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50/90 dark:bg-amber-950/40 px-4 py-2.5 text-xs text-amber-900 dark:text-amber-200 flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 shrink-0 text-amber-600 dark:text-amber-400" />
          <span>
            Preview mode: Start the local FastAPI backend (<span className="font-mono">uvicorn backend.main:app --reload --port 8000</span>) for full 15-department AI retrieval and OCR report analysis. Urgent <span className="font-mono font-semibold">112 / 108</span> emergency detection stays active offline.
          </span>
        </div>
      )}

      {/* Main 2-Column Asymmetric Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        {/* Left Column (8 cols) */}
        <div className="lg:col-span-8 flex flex-col gap-5">
          {/* Hero Banner + 6 Feature Tiles */}
          <section className="relative overflow-hidden rounded-2xl border border-teal-100/90 dark:border-slate-800 bg-gradient-to-br from-white via-[#F4FCFB] to-[#D9F3F0] dark:from-slate-900 dark:via-slate-900 dark:to-teal-950/40 p-6 sm:p-7 shadow-[0_6px_24px_-6px_rgba(13,148,136,0.10)]">
            {/* Flowing Background Mint Curves + Heart Pulse Emblem */}
            <div className="pointer-events-none absolute right-0 top-0 bottom-0 w-1/2 overflow-hidden opacity-90 dark:opacity-40 hidden sm:block">
              <svg
                viewBox="0 0 420 260"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
                className="h-full w-full object-cover"
                aria-hidden="true"
              >
                <path
                  d="M70 260C140 185 215 170 300 105C360 58 405 20 420 0V260H70Z"
                  fill="url(#mintWave1)"
                  fillOpacity="0.45"
                />
                <path
                  d="M150 260C220 205 290 195 365 135C395 110 410 85 420 68V260H150Z"
                  fill="url(#mintWave2)"
                  fillOpacity="0.4"
                />
                <defs>
                  <linearGradient id="mintWave1" x1="120" y1="60" x2="420" y2="260" gradientUnits="userSpaceOnUse">
                    <stop stopColor="#5EEAD4" />
                    <stop offset="1" stopColor="#2DD4BF" />
                  </linearGradient>
                  <linearGradient id="mintWave2" x1="180" y1="100" x2="420" y2="260" gradientUnits="userSpaceOnUse">
                    <stop stopColor="#99F6E4" />
                    <stop offset="1" stopColor="#14B8A6" />
                  </linearGradient>
                </defs>
              </svg>
              <div className="absolute right-12 top-7 w-28 h-28 flex items-center justify-center">
                <div className="relative flex items-center justify-center">
                  <HeartPulse className="w-24 h-24 text-teal-400/90 stroke-[1.75]" />
                </div>
              </div>
            </div>

            <div className="relative z-10 max-w-xl space-y-2.5">
              <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-slate-900 dark:text-slate-100 leading-tight text-balance">
                Welcome to{' '}
                <span className="block text-teal-600 dark:text-teal-400">
                  Healthcare Fusion AI
                </span>
              </h1>
              <p className="text-sm sm:text-base text-slate-600 dark:text-slate-300 leading-relaxed max-w-lg">
                Get reliable, easy-to-understand healthcare information, symptom guidance and department recommendations.
              </p>
            </div>

            {/* 6 Interactive Quick Feature Cards */}
            <div className="relative z-10 mt-7 grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3">
              {featureCards.map((card) => {
                const Icon = card.icon;
                return (
                  <button
                    key={card.id}
                    type="button"
                    onClick={card.onClick}
                    className="group rounded-2xl bg-white/95 dark:bg-slate-900/95 border border-teal-100/90 dark:border-slate-800 hover:border-teal-400 dark:hover:border-teal-500 p-3.5 shadow-sm hover:shadow-md transition-all flex flex-col items-center justify-center text-center gap-2.5 min-h-[104px]"
                  >
                    <Icon
                      className={`w-7 h-7 transition-transform group-hover:scale-105 ${
                        card.isEmergency
                          ? 'text-red-500 dark:text-red-400'
                          : 'text-teal-600 dark:text-teal-400'
                      }`}
                    />
                    <span className="text-xs font-semibold text-slate-800 dark:text-slate-100 leading-snug">
                      {card.label}
                    </span>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Ask Your Health Question Card */}
          <section className="rounded-2xl border border-teal-100/90 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-[0_6px_24px_-6px_rgba(13,148,136,0.08)] flex-1 flex flex-col justify-between gap-5">
            <div className="space-y-4">
              <div className="flex items-start gap-3.5">
                <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-teal-500 to-emerald-500 text-white flex items-center justify-center shrink-0 shadow-sm">
                  <MessageSquare className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-slate-100">
                    Ask Your Health Question
                  </h2>
                  <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400 mt-0.5">
                    Type your question or use voice to get evidence-based healthcare information.
                  </p>
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Try asking:
                </div>
                <div className="flex flex-wrap gap-2">
                  {SAMPLE_QUESTIONS.map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      onClick={() => onAskQuestion(sample)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-teal-100 dark:border-slate-700 bg-teal-50/70 dark:bg-slate-800 hover:bg-teal-100/80 dark:hover:bg-slate-700 px-3.5 py-1.5 text-xs font-medium text-slate-700 dark:text-slate-200 transition-colors"
                    >
                      <MessageSquare className="w-3.5 h-3.5 text-teal-600 dark:text-teal-400 shrink-0" />
                      <span>{sample}</span>
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <form onSubmit={handleQuickSubmit} className="flex items-center gap-2.5">
              <div className="flex-1 flex items-center gap-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/70 dark:bg-slate-800/70 px-3 py-2 focus-within:ring-2 focus-within:ring-teal-500 focus-within:border-teal-500">
                <button
                  type="button"
                  onClick={() => onNavigateReports()}
                  title="Attach printed lab report"
                  aria-label="Attach printed lab report"
                  className="p-1.5 rounded-lg bg-white dark:bg-slate-700 text-slate-500 dark:text-slate-300 hover:text-teal-600 border border-slate-200/80 dark:border-slate-600 transition-colors shrink-0"
                >
                  <ImagePlus className="w-4 h-4" />
                </button>
                <input
                  type="text"
                  value={quickQuestion}
                  onChange={(e) => setQuickQuestion(e.target.value)}
                  placeholder="Ask a healthcare question..."
                  className="flex-1 min-w-0 bg-transparent text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => onAskQuestion('')}
                  title="Open voice and multilingual chat"
                  aria-label="Open voice and multilingual chat"
                  className="p-1.5 rounded-full text-slate-500 dark:text-slate-300 hover:bg-slate-200/60 dark:hover:bg-slate-700 transition-colors shrink-0"
                >
                  <Mic className="w-4 h-4" />
                </button>
              </div>

              <button
                type="submit"
                aria-label="Send question"
                className="h-11 w-11 rounded-xl bg-teal-600 hover:bg-teal-700 text-white flex items-center justify-center shadow-sm transition-colors shrink-0"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
          </section>
        </div>

        {/* Right Column (4 cols) */}
        <div className="lg:col-span-4 flex flex-col gap-5">
          {/* Medical Report Assistant Upload Card */}
          <section className="rounded-2xl border border-teal-100/90 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-[0_6px_24px_-6px_rgba(13,148,136,0.08)] space-y-4">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-emerald-500 text-white flex items-center justify-center shrink-0">
                <UploadCloud className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-900 dark:text-slate-100">
                  Medical Report Assistant
                </h2>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5 leading-relaxed">
                  Upload your medical report to understand its contents in simple language.
                </p>
              </div>
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`rounded-2xl border-2 border-dashed p-6 text-center cursor-pointer transition-colors space-y-3 ${
                isDragging
                  ? 'border-teal-600 bg-teal-50 dark:bg-teal-950/40'
                  : 'border-teal-300/90 dark:border-teal-800 bg-[#F3FBFB] dark:bg-slate-800/40 hover:border-teal-500'
              }`}
            >
              <UploadCloud className="w-8 h-8 text-teal-600 dark:text-teal-400 mx-auto" />
              <div>
                <div className="text-sm font-bold text-slate-900 dark:text-slate-100">
                  Upload Medical Report
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Drag and drop your file here or click to browse
                </p>
              </div>

              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  fileInputRef.current?.click();
                }}
                className="inline-flex items-center gap-2 rounded-full border border-teal-300 dark:border-teal-700 bg-white dark:bg-slate-900 hover:bg-teal-50 dark:hover:bg-slate-800 px-4 py-1.5 text-xs font-semibold text-teal-700 dark:text-teal-300 shadow-xs transition-colors"
              >
                <FolderOpen className="w-3.5 h-3.5" />
                <span>Browse Files</span>
              </button>

              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.png,.jpg,.jpeg"
                className="sr-only"
                onChange={(e) => {
                  const chosen = e.target.files?.[0];
                  if (chosen) {
                    onNavigateReports(chosen);
                  }
                }}
              />
            </div>

            <div className="text-center text-xs text-slate-500 dark:text-slate-400">
              Supported formats: PDF (readable) & clear printed PNG/JPG
            </div>
          </section>

          {/* Recent Chats Card */}
          <section className="rounded-2xl border border-teal-100/90 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-[0_6px_24px_-6px_rgba(13,148,136,0.08)] flex-1 flex flex-col">
            <div className="flex items-center justify-between gap-2 pb-3 border-b border-slate-100 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-slate-700 dark:text-slate-300" />
                <h2 className="text-base font-bold text-slate-900 dark:text-slate-100">Recent Chats</h2>
              </div>
              <button
                type="button"
                onClick={onNavigateHistory}
                className="inline-flex items-center gap-1 text-xs font-semibold text-teal-600 dark:text-teal-400 hover:underline whitespace-nowrap"
              >
                <span>View All</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="mt-3 space-y-2.5 flex-1">
              {recentChats.length === 0 ? (
                <div className="h-full flex flex-col items-center justify-center text-center py-6 px-3 space-y-1.5">
                  <MessageSquare className="w-6 h-6 text-teal-500/70" />
                  <div className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                    No recent chats yet
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Ask a question to start a consultation. Conversations stay temporary for this session only.
                  </p>
                </div>
              ) : (
                recentChats.map((chat) => (
                  <button
                    key={chat.id}
                    type="button"
                    onClick={() => onOpenChatSession(chat.id)}
                    className="w-full flex items-center gap-3 rounded-xl px-2.5 py-2 text-left hover:bg-teal-50/70 dark:hover:bg-slate-800/70 transition-colors"
                  >
                    <div className="w-9 h-9 rounded-full bg-teal-50 dark:bg-teal-950/60 text-teal-600 dark:text-teal-400 flex items-center justify-center shrink-0">
                      <MessageSquare className="w-4 h-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">
                        {chat.title}
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400 tabular-nums mt-0.5">
                        {chat.updatedAt} · {chat.messages.length} messages
                      </div>
                    </div>
                  </button>
                ))
              )}
            </div>
          </section>
        </div>
      </div>

      {/* Bottom Emergency & Disclaimer Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 rounded-2xl border border-red-200 dark:border-red-900 bg-red-50/85 dark:bg-red-950/35 px-5 py-4 flex items-start gap-3.5">
          <Siren className="w-5 h-5 text-red-600 dark:text-red-400 shrink-0 mt-0.5" />
          <p className="text-xs sm:text-sm text-slate-800 dark:text-slate-200 leading-relaxed">
            <span className="font-bold text-red-600 dark:text-red-400">In a medical emergency?</span>{' '}
            If you are experiencing severe chest pain, difficulty breathing, heavy bleeding, or any life-threatening condition, seek immediate medical attention or{' '}
            <span className="font-bold text-red-600 dark:text-red-400">call your local emergency number (e.g., 112 / 108).</span>
          </p>
        </div>

        <div className="lg:col-span-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-5 py-4 flex items-start gap-3">
          <Info className="w-5 h-5 text-slate-700 dark:text-slate-300 shrink-0 mt-0.5" />
          <div className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
            <span className="font-bold text-slate-900 dark:text-slate-100 block mb-0.5">
              Important Disclaimer
            </span>
            This application provides general healthcare information and guidance only. It is not a substitute for professional medical advice, diagnosis or treatment.
          </div>
        </div>
      </div>

      {/* Subtle Bottom Quick Scope Link */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-1 text-xs text-slate-500 dark:text-slate-400">
        <div className="flex items-center gap-2">
          <Activity className="w-3.5 h-3.5 text-teal-600 dark:text-teal-400" />
          <span>15 Finalized Medical Departments · 20 Clinical Healthcare Modules · Multilingual English, Telugu & Hindi Support</span>
        </div>
        <button
          type="button"
          onClick={onNavigateSpecialists}
          className="font-semibold text-teal-600 dark:text-teal-400 hover:underline whitespace-nowrap"
        >
          Browse All 15 Departments & 20 Modules
        </button>
      </div>
    </div>
  );
};
