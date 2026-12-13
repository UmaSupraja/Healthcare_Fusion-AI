export type LanguageCode = 'auto' | 'en' | 'te' | 'hi' | 'en-te' | 'en-hi';

export interface ClinicalCitation {
  department: string;
  source: string;
  page_range: string;
  subsection: string;
  review_status: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  isEmergency?: boolean;
  suggestedDoctor?: string;
  citations?: ClinicalCitation[];
  knowledgeGapNotes?: string[];
  errorNote?: string;
}

export interface ChatSession {
  id: string;
  sessionToken?: string | null;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
}

export interface ChatApiResponse {
  reply: string;
  is_emergency: boolean;
  language: string;
  suggested_doctor: string;
  citations: ClinicalCitation[];
  active_modules: string[];
  knowledge_gap_notes: string[];
  session_id: string;
  session_token?: string | null;
}

export interface LabValueItem {
  test_name: string;
  value: number;
  unit: string;
  reference_low: number | null;
  reference_high: number | null;
  reference_range: string;
  range_source: string;
  status: 'low' | 'normal' | 'high' | 'uncertain';
  needs_user_confirmation: boolean;
}

export interface ReportAnalysisResponse {
  status: string;
  filename: string;
  extraction_method: string;
  patient_name?: string;
  report_scope?: 'package' | 'single';
  detected_panels?: string[];
  report_type: string;
  extracted_values: LabValueItem[];
  uncertain_count: number;
  explanation: string;
  suggested_doctor: string;
  citations: ClinicalCitation[];
  raw_excerpt: string;
}

export interface HealthStatus {
  status: string;
  gemini_configured: boolean;
  pinecone_configured: boolean;
}
