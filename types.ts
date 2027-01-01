export type SupportedLanguage = 'en' | 'kn';

export type AppRoute = 'landing' | 'overview' | 'analyze' | 'chat' | 'reports' | 'explorer' | 'settings';

export type ChatModelMode = 'general' | 'fast' | 'complex' | 'deep';

export interface MedicalTerm {
  term: string;
  explanation: string;
  contextInReport?: string;
}

export interface MeasuredValue {
  name: string;
  value: string;
  unit: string;
  referenceRange: string;
  note: string;
}

export interface LocalizedAnalysisContent {
  reportTitle: string;
  reportType: string;
  overview: string;
  medicalTerms: MedicalTerm[];
  values: MeasuredValue[];
  simpleSummary: string;
  uncertainties: string[];
  suggestedQuestions: string[];
}

export interface ReportRecord {
  id: string;
  fileName: string;
  fileSizeBytes: number;
  mimeType: string;
  uploadedAt: string;
  isDemo: boolean;
  extractionMethod: 'pdf-text' | 'multimodal-pdf' | 'multimodal-image' | 'demo';
  rawTextExcerpt: string;
  activeLanguage: SupportedLanguage;
  translations: Partial<Record<SupportedLanguage, LocalizedAnalysisContent>>;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  language: SupportedLanguage;
  createdAt: string;
  reportId?: string;
  modelMode?: ChatModelMode;
  isError?: boolean;
}

export interface AppSettings {
  defaultLanguage: SupportedLanguage;
  simplifyReadingLevel: 'everyday' | 'detailed';
  includeTermOrigin: boolean;
  autoSaveReports: boolean;
}
