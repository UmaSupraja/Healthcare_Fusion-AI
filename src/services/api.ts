import {
  ChatApiResponse,
  ChatMessage,
  HealthStatus,
  ReportAnalysisResponse,
} from '../types/healthcare';

const API_BASE = `${(import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')}/api`;
const MAX_REPORT_BYTES = 10 * 1024 * 1024;
const MAX_AUDIO_BYTES = 5 * 1024 * 1024;

export class BackendHttpError extends Error {
  status: number;
  hasFastApiDetail: boolean;

  constructor(message: string, status: number, hasFastApiDetail: boolean) {
    super(message);
    this.name = 'BackendHttpError';
    this.status = status;
    this.hasFastApiDetail = hasFastApiDetail;
  }
}

async function parseErrorMessage(response: Response): Promise<BackendHttpError> {
  try {
    const data = await response.json();
    if (typeof data?.detail === 'string') {
      return new BackendHttpError(data.detail, response.status, true);
    }
    if (typeof data?.error === 'string') {
      return new BackendHttpError(data.error, response.status, true);
    }
  } catch {
    // Ignore JSON parse error (e.g. Vite proxy ECONNREFUSED 500)
  }
  return new BackendHttpError(`Request failed (${response.status})`, response.status, false);
}

export async function checkBackendHealth(): Promise<HealthStatus | null> {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) return null;
    return (await res.json()) as HealthStatus;
  } catch {
    return null;
  }
}

export async function sendChatQuery(params: {
  query: string;
  preferredLanguage: string;
  history: ChatMessage[];
  sessionId?: string | null;
  sessionToken?: string | null;
}): Promise<ChatApiResponse> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (params.sessionId && params.sessionToken) {
    headers['X-Session-ID'] = params.sessionId;
    headers['X-Session-Token'] = params.sessionToken;
  }

  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      query: params.query,
      preferred_language: params.preferredLanguage,
      history: params.history.slice(-8).map((m) => ({ role: m.role, content: m.content })),
      session_id: params.sessionToken ? params.sessionId ?? null : null,
    }),
  });

  if (!res.ok) {
    throw await parseErrorMessage(res);
  }
  return (await res.json()) as ChatApiResponse;
}

export async function clearAnonymousSession(sessionId: string, sessionToken: string): Promise<void> {
  if (!sessionId || !sessionToken) {
    return;
  }
  const res = await fetch(`${API_BASE}/session`, {
    method: 'DELETE',
    headers: {
      'X-Session-ID': sessionId,
      'X-Session-Token': sessionToken,
    },
  });
  if (!res.ok && res.status !== 404) {
    throw await parseErrorMessage(res);
  }
}

export async function analyzeUploadedReport(file: File): Promise<ReportAnalysisResponse> {
  if (file.size > MAX_REPORT_BYTES) {
    throw new BackendHttpError(
      'Uploaded report exceeds the 10 MB size limit. Please upload a smaller file.',
      413,
      true
    );
  }

  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/reports/analyze`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    throw await parseErrorMessage(res);
  }
  return (await res.json()) as ReportAnalysisResponse;
}

export async function transcribeVoiceBlob(
  blob: Blob,
  language: string
): Promise<{ transcript: string; uncertain: boolean; error: string }> {
  if (blob.size > MAX_AUDIO_BYTES) {
    throw new BackendHttpError('Recorded audio exceeds the 5 MB upload limit.', 413, true);
  }

  const ext = blob.type.includes('mp4')
    ? 'mp4'
    : blob.type.includes('ogg')
    ? 'ogg'
    : 'webm';
  const formData = new FormData();
  formData.append('audio', blob, `recording.${ext}`);

  const res = await fetch(`${API_BASE}/voice/stt?language=${encodeURIComponent(language)}`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    throw await parseErrorMessage(res);
  }
  return await res.json();
}

export async function synthesizeVoiceSpeech(
  text: string,
  language: string
): Promise<{ audio_base64: string; mime_type: string; error: string }> {
  const res = await fetch(`${API_BASE}/voice/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, language }),
  });

  if (!res.ok) {
    throw await parseErrorMessage(res);
  }
  return await res.json();
}
