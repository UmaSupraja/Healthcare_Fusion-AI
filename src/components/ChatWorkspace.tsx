import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Mic,
  MicOff,
  Plus,
  Send,
  ShieldAlert,
  Trash2,
  Volume2,
} from 'lucide-react';
import { detectClientEmergencyFallback } from '../data/clinicalCatalog';
import {
  BackendHttpError,
  sendChatQuery,
  synthesizeVoiceSpeech,
  transcribeVoiceBlob,
} from '../services/api';
import {
  ChatMessage,
  ChatSession,
} from '../types/healthcare';

interface ChatWorkspaceProps {
  sessions: ChatSession[];
  activeSessionId: string;
  onSelectSession: (id: string) => void;
  onCreateSession: () => void;
  onDeleteSession: (id: string) => void;
  onUpdateMessages: (
    sessionId: string,
    messages: ChatMessage[],
    titleHint?: string,
    serverSessionId?: string,
    serverSessionToken?: string | null
  ) => void;
  backendOnline: boolean;
  onBackendReachable?: () => void;
  draftPrompt: string;
  onClearDraftPrompt: () => void;
  autoSendQuery?: string;
  onClearAutoSend?: () => void;
}


const STARTER_PROMPTS = [
  {
    title: 'Chest discomfort & shortness of breath',
    query: 'I have chest tightness and sweating radiating to my left arm for 20 minutes.',
  },
  {
    title: 'Multi-specialty fever & earache',
    query: 'I have a high fever for 3 days with ear pain and sore throat. Which specialist should I visit?',
  },
  {
    title: 'Telugu-English diabetes care',
    query: 'Naku fasting sugar 165 vachindi, diabetes diet and endocrinology precautions cheppandi.',
  },
  {
    title: 'Childhood vaccination schedule check',
    query: 'What is the complete childhood vaccination schedule for my 18-month-old baby?',
  },
];

function renderInlineBold(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900 dark:text-slate-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function FormattedClinicalText({ text }: { text: string }) {
  const lines = text.split('\n');
  const blocks: React.ReactNode[] = [];
  let bulletBuffer: string[] = [];

  const flushBullets = (keyPrefix: string) => {
    if (bulletBuffer.length === 0) return;
    blocks.push(
      <ul key={keyPrefix} className="list-disc pl-5 space-y-1.5 my-1.5">
        {bulletBuffer.map((item, idx) => (
          <li key={idx} className="leading-relaxed">
            {renderInlineBold(item)}
          </li>
        ))}
      </ul>
    );
    bulletBuffer = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    if (/^[-*•]\s+/.test(trimmed)) {
      bulletBuffer.push(trimmed.replace(/^[-*•]\s+/, ''));
    } else {
      flushBullets(`ul-${idx}`);
      if (trimmed) {
        const isEmergencyLine = /^(\*\*)?emergency warning/i.test(trimmed);
        blocks.push(
          <p
            key={`p-${idx}`}
            className={
              isEmergencyLine
                ? 'mt-2 rounded-lg bg-red-50/90 dark:bg-red-950/40 border border-red-200 dark:border-red-900 px-3 py-2 text-red-900 dark:text-red-200 leading-relaxed'
                : 'leading-relaxed'
            }
          >
            {renderInlineBold(trimmed)}
          </p>
        );
      }
    }
  });

  flushBullets('ul-end');
  return <div className="space-y-2">{blocks}</div>;
}

function createOfflineEmergencyReply(): string {
  return [
    'URGENT MEDICAL ALERT: Your symptoms may indicate a time-critical medical emergency.',
    'Please call Emergency Helpline 112 (or your local ambulance service) immediately or go to the nearest Emergency Room.',
    'Do not drive yourself to the hospital, and ask someone nearby to stay with you while help arrives.',
    'Recommended Immediate Care: Emergency Medicine Physician.',
  ].join('\n\n');
}

export const ChatWorkspace: React.FC<ChatWorkspaceProps> = ({
  sessions,
  activeSessionId,
  onSelectSession,
  onCreateSession,
  onDeleteSession,
  onUpdateMessages,
  backendOnline,
  onBackendReachable,
  draftPrompt,
  onClearDraftPrompt,
  autoSendQuery,
  onClearAutoSend,
}) => {
  const [input, setInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [speakingMessageId, setSpeakingMessageId] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const recordingTimerRef = useRef<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);

  const activeSession = sessions.find((s) => s.id === activeSessionId) ?? sessions[0];
  const messages = activeSession?.messages ?? [];

  useEffect(() => {
    if (draftPrompt) {
      setInput(draftPrompt);
      onClearDraftPrompt();
    }
  }, [draftPrompt, onClearDraftPrompt]);

  useEffect(() => {
    if (autoSendQuery && autoSendQuery.trim()) {
      const q = autoSendQuery.trim();
      onClearAutoSend?.();
      handleSend(q);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoSendQuery]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isSending]);

  useEffect(() => {
    return () => {
      if (recordingTimerRef.current !== null) {
        window.clearInterval(recordingTimerRef.current);
      }
    };
  }, []);

  async function handleSend(overrideQuery?: string) {
    const queryText = (overrideQuery ?? input).trim();
    if (!queryText || isSending || !activeSession) {
      return;
    }

    setVoiceError(null);
    const nowTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: queryText,
      timestamp: nowTime,
    };

    const nextMessages = [...messages, userMessage];
    const titleHint = messages.length === 0 ? queryText.slice(0, 44) : undefined;
    onUpdateMessages(activeSession.id, nextMessages, titleHint);
    if (!overrideQuery) {
      setInput('');
    }
    setIsSending(true);

    try {
      const response = await sendChatQuery({
        query: queryText,
        preferredLanguage: 'auto',
        history: nextMessages,
        sessionId: activeSession.id,
        sessionToken: activeSession.sessionToken ?? null,
      });

      onBackendReachable?.();
      const assistantMessage: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: response.reply,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        isEmergency: response.is_emergency,
        suggestedDoctor: response.suggested_doctor,
        citations: response.citations,
        knowledgeGapNotes: response.knowledge_gap_notes,
      };
      onUpdateMessages(
        activeSession.id,
        [...nextMessages, assistantMessage],
        titleHint,
        response.session_id,
        response.session_token ?? undefined
      );
    } catch (err) {
      const reachedFastApi = err instanceof BackendHttpError && err.hasFastApiDetail;
      if (reachedFastApi) {
        onBackendReachable?.();
      }
      const isEmergencyFallback = detectClientEmergencyFallback(queryText);
      const fallbackMessage: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: isEmergencyFallback
          ? createOfflineEmergencyReply()
          : reachedFastApi
          ? `The healthcare backend returned an error: ${err.message}`
          : 'The FastAPI clinical RAG service is currently unreachable. Start the Python backend (`uvicorn backend.main:app --reload --port 8000`) to run full 15-department Pinecone + LangGraph reasoning.',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        isEmergency: isEmergencyFallback,
        suggestedDoctor: isEmergencyFallback ? 'Emergency Medicine Physician' : undefined,
        errorNote: isEmergencyFallback ? undefined : err instanceof Error ? err.message : 'Backend connection failed',
      };
      onUpdateMessages(activeSession.id, [...nextMessages, fallbackMessage], titleHint);
    } finally {
      setIsSending(false);
    }
  }

  function pickPreferredAudioMime(): string {
    if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') {
      return '';
    }
    const candidates = [
      'audio/webm;codecs=opus',
      'audio/webm',
      'audio/ogg;codecs=opus',
      'audio/mp4',
    ];
    return candidates.find((type) => MediaRecorder.isTypeSupported(type)) ?? '';
  }

  async function toggleRecording() {
    setVoiceError(null);
    if (isRecording && mediaRecorderRef.current) {
      if (recordingTimerRef.current !== null) {
        window.clearInterval(recordingTimerRef.current);
        recordingTimerRef.current = null;
      }
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      return;
    }

    if (isTranscribing) {
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setVoiceError('Microphone recording is not supported in this browser.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      const preferredMime = pickPreferredAudioMime();
      const recorder = preferredMime
        ? new MediaRecorder(stream, { mimeType: preferredMime })
        : new MediaRecorder(stream);
      audioChunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        const blobMime = recorder.mimeType || preferredMime || 'audio/webm';
        const audioBlob = new Blob(audioChunksRef.current, { type: blobMime });
        if (audioBlob.size < 400) {
          setVoiceError('Recording was too short. Click the mic, speak clearly, and then stop.');
          return;
        }
        setIsTranscribing(true);
        try {
          const sttResult = await transcribeVoiceBlob(audioBlob, 'auto');
          if (sttResult.error) {
            setVoiceError(sttResult.error);
          } else if (sttResult.transcript) {
            setInput((prev) => (prev ? `${prev} ${sttResult.transcript}` : sttResult.transcript));
            if (sttResult.uncertain) {
              setVoiceError('Audio transcription had an unclear word. Please review the text before sending.');
            }
          }
        } catch (err) {
          setVoiceError(err instanceof Error ? err.message : 'Voice transcription requires the FastAPI backend.');
        } finally {
          setIsTranscribing(false);
        }
      };

      mediaRecorderRef.current = recorder;
      setRecordingSeconds(0);
      if (recordingTimerRef.current !== null) {
        window.clearInterval(recordingTimerRef.current);
      }
      recordingTimerRef.current = window.setInterval(() => {
        setRecordingSeconds((prev) => prev + 1);
      }, 1000);
      recorder.start(250);
      setIsRecording(true);
    } catch {
      setVoiceError('Microphone permission was denied or unavailable.');
    }
  }

  async function handlePlayTTS(message: ChatMessage) {
    setVoiceError(null);
    if (speakingMessageId === message.id && audioPlayerRef.current) {
      audioPlayerRef.current.pause();
      setSpeakingMessageId(null);
      return;
    }

    try {
      const tts = await synthesizeVoiceSpeech(message.content, 'auto');
      if (tts.error || !tts.audio_base64) {
        setVoiceError(tts.error || 'Voice playback unavailable.');
        return;
      }
      const audio = new Audio(`data:${tts.mime_type};base64,${tts.audio_base64}`);
      audioPlayerRef.current = audio;
      setSpeakingMessageId(message.id);
      audio.onended = () => setSpeakingMessageId(null);
      audio.onerror = () => {
        setSpeakingMessageId(null);
        setVoiceError('Could not play synthesized audio.');
      };
      await audio.play();
    } catch (err) {
      setVoiceError(err instanceof Error ? err.message : 'Speech synthesis requires the FastAPI backend.');
    }
  }

  return (
    <div className="flex h-full flex-col lg:flex-row gap-6">
      {/* Consultation Sessions List */}
      <aside className="w-full lg:w-64 shrink-0 flex flex-col border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 rounded-xl p-4">
        <div className="flex items-center justify-between gap-2 pb-3 border-b border-slate-200 dark:border-slate-800">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Consultations</h2>
          <button
            type="button"
            onClick={onCreateSession}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 hover:bg-teal-800 text-white px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0"
          >
            <Plus className="w-3.5 h-3.5" />
            New Chat
          </button>
        </div>

        <div className="mt-3 space-y-1 overflow-y-auto max-h-44 lg:max-h-[calc(100vh-290px)]">
          {sessions.map((session) => {
            const isActive = session.id === activeSession?.id;
            return (
              <div
                key={session.id}
                className={`group flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs transition-colors ${
                  isActive
                    ? 'bg-teal-50 dark:bg-teal-950/50 text-teal-900 dark:text-teal-200 font-medium'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/70'
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelectSession(session.id)}
                  className="flex-1 text-left truncate"
                  title={session.title}
                >
                  <div className="truncate">{session.title}</div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 font-normal mt-0.5 tabular-nums">
                    {session.messages.length} messages · {session.updatedAt}
                  </div>
                </button>
                {sessions.length > 1 && (
                  <button
                    type="button"
                    onClick={() => onDeleteSession(session.id)}
                    aria-label="Delete consultation"
                    className="p-1 text-slate-400 hover:text-red-600 dark:hover:text-red-400 opacity-70 group-hover:opacity-100 transition-opacity"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            );
          })}
        </div>

        <div className="mt-auto pt-4 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400 space-y-1.5">
          <div className="font-medium text-slate-700 dark:text-slate-300">Safety Boundary</div>
          <p className="leading-relaxed">
            Educational medical triage only. Never diagnoses images or prescribes doses. Emergency helpline: <span className="font-mono font-semibold text-red-700 dark:text-red-400">112</span>.
          </p>
        </div>
      </aside>

      {/* Main Clinical Chat Surface */}
      <section className="flex-1 flex flex-col min-w-0 border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 rounded-xl overflow-hidden">

        {/* Backend Offline Notice */}
        {!backendOnline && (
          <div className="px-5 py-2.5 bg-amber-50 dark:bg-amber-950/40 border-b border-amber-200 dark:border-amber-900 text-xs text-amber-900 dark:text-amber-200 flex items-center justify-between gap-4">
            <span>
              Notice: FastAPI backend (<span className="font-mono">127.0.0.1:8000</span>) is offline in preview mode. Urgent <span className="font-mono font-semibold">112</span> symptom screening remains active; full 15-department RAG answers run once started locally.
            </span>
          </div>
        )}

        {/* Messages Feed */}
        <div className="flex-1 overflow-y-auto px-5 py-6 space-y-6">
          {messages.length === 0 ? (
            <div className="max-w-2xl mx-auto py-8 space-y-6">
              <div className="space-y-2">
                <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100 text-balance">
                  Hello! How can I help with your health today?
                </h1>
                <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">
                  Ask about your symptoms, precautions, or lab reports in simple everyday language, with immediate red-flag safety checks.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {STARTER_PROMPTS.map((item) => (
                  <button
                    key={item.title}
                    type="button"
                    onClick={() => handleSend(item.query)}
                    className="text-left rounded-lg border border-slate-200 dark:border-slate-800 hover:border-teal-600 dark:hover:border-teal-500 bg-slate-50/50 dark:bg-slate-800/40 p-3.5 transition-colors"
                  >
                    <div className="text-xs font-semibold text-slate-900 dark:text-slate-100">{item.title}</div>
                    <div className="text-xs text-slate-600 dark:text-slate-400 mt-1 line-clamp-2">{item.query}</div>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === 'user';
              return (
                <div
                  key={msg.id}
                  className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
                >
                  <div
                    className={`max-w-3xl rounded-xl px-4 py-3.5 text-sm leading-relaxed ${
                      isUser
                        ? 'bg-teal-700 text-white'
                        : msg.isEmergency
                        ? 'bg-red-50 dark:bg-red-950/40 border border-red-300 dark:border-red-900 text-slate-900 dark:text-slate-100'
                        : 'bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100'
                    }`}
                  >
                    {msg.isEmergency && !isUser && (
                      <div className="flex items-center gap-2 pb-2.5 mb-2.5 border-b border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 font-semibold text-xs">
                        <ShieldAlert className="w-4 h-4 shrink-0" />
                        <span>Emergency Escalation · Call 112 Immediately · Do Not Drive</span>
                      </div>
                    )}

                    {isUser ? (
                      <div className="whitespace-pre-wrap">{msg.content}</div>
                    ) : (
                      <FormattedClinicalText text={msg.content} />
                    )}

                    {!isUser && (msg.suggestedDoctor || (msg.citations && msg.citations.length > 0)) && (
                      <div className="mt-3.5 pt-3 border-t border-slate-200/80 dark:border-slate-700/80 space-y-1.5 text-xs text-slate-600 dark:text-slate-400">
                        {msg.suggestedDoctor && (
                          <div>
                            <span className="font-medium text-slate-800 dark:text-slate-200">Recommended Specialist:</span>{' '}
                            <span>{msg.suggestedDoctor}</span>
                          </div>
                        )}
                        {msg.citations && msg.citations.length > 0 && (
                          <div className="space-y-1">
                            <div className="font-medium text-slate-700 dark:text-slate-300">Referenced Clinical Guidelines:</div>
                            {msg.citations.map((cit, idx) => (
                              <div key={`${cit.source}-${idx}`} className="text-slate-500 dark:text-slate-400">
                                {cit.department} · {cit.source} · {cit.page_range} · {cit.subsection}
                              </div>
                            ))}
                          </div>
                        )}
                        {msg.knowledgeGapNotes && msg.knowledgeGapNotes.length > 0 && (
                          <div className="text-amber-800 dark:text-amber-300 pt-1">
                            {msg.knowledgeGapNotes.join(' ')}
                          </div>
                        )}
                      </div>
                    )}

                    {!isUser && (
                      <div className="mt-2.5 flex items-center justify-between gap-4 text-[11px] text-slate-500 dark:text-slate-400">
                        <span className="tabular-nums">{msg.timestamp}</span>
                        <button
                          type="button"
                          onClick={() => handlePlayTTS(msg)}
                          className="inline-flex items-center gap-1 text-slate-600 dark:text-slate-300 hover:text-teal-700 dark:hover:text-teal-400 transition-colors"
                        >
                          <Volume2 className="w-3.5 h-3.5" />
                          <span>{speakingMessageId === msg.id ? 'Stop Audio' : 'Listen'}</span>
                        </button>
                      </div>
                    )}
                  </div>
                  {isUser && (
                    <span className="mt-1 text-[11px] text-slate-400 tabular-nums">{msg.timestamp}</span>
                  )}
                </div>
              );
            })
          )}

          {isSending && (
            <div className="max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 px-4 py-3 text-xs text-slate-600 dark:text-slate-400">
              Screening safety rules and retrieving department guidance...
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Voice / Form Status & Errors */}
        {(isRecording || isTranscribing) && (
          <div className="mx-5 mb-2 rounded-lg border border-teal-200 dark:border-teal-800 bg-teal-50/90 dark:bg-teal-950/40 px-3.5 py-2 text-xs text-teal-900 dark:text-teal-200 flex items-center justify-between gap-2">
            <span>
              {isRecording
                ? `Listening (${recordingSeconds}s)... Speak clearly, then click the microphone icon again to stop.`
                : 'Transcribing your voice recording...'}
            </span>
          </div>
        )}

        {voiceError && (
          <div className="mx-5 mb-2 rounded-lg border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/30 px-3.5 py-2 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
            <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
            <span>{voiceError}</span>
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="p-4 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
        >
          <div className="flex items-end gap-2.5">
            <button
              type="button"
              onClick={toggleRecording}
              disabled={isTranscribing}
              aria-label={isRecording ? 'Stop voice recording' : 'Start voice recording'}
              className={`h-10 w-10 shrink-0 rounded-lg border flex items-center justify-center transition-colors disabled:opacity-50 ${
                isRecording
                  ? 'border-red-600 bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300 animate-pulse'
                  : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
              title={isRecording ? 'Stop recording' : isTranscribing ? 'Transcribing...' : 'Record voice query'}
            >
              {isRecording ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>

            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder="Describe symptoms, duration, age context, or ask a healthcare question..."
              className="flex-1 resize-none rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3.5 py-2.5 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-600"
            />

            <button
              type="submit"
              disabled={!input.trim() || isSending}
              className="h-10 px-4 shrink-0 rounded-lg bg-teal-700 hover:bg-teal-800 disabled:opacity-40 text-white text-sm font-medium inline-flex items-center gap-2 transition-colors whitespace-nowrap"
            >
              <Send className="w-4 h-4" />
              <span>Send</span>
            </button>
          </div>
        </form>
      </section>
    </div>
  );
};
