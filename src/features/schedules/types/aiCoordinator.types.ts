export type AiIntentType =
  'term_reschedule' | 'substitute_or_makeup' | 'conflict_analysis' | 'leave_impact';

export type AiProposalStatus = 'proposed' | 'confirmed' | 'rejected' | 'conflict_blocked';

export type AiActionType =
  'apply_term_drafts' | 'assign_substitute' | 'reschedule_session' | 'cancel_and_makeup';

export interface AiProposalOption {
  optionId: string;
  actionType: AiActionType;
  title: string;
  recommended: boolean;
  impactSummary: string;
  pros: string[];
  cons: string[];
  payload: Record<string, unknown>;
}

export interface AiProposalSummary {
  id: number;
  proposalCode: string;
  intentType: AiIntentType;
  promptText: string;
  analysisSummary: string;
  optionsCount: number;
  policyWarnings: string[];
  selectedOptionId: string | null;
  status: AiProposalStatus;
  decisionNote: string | null;
  executionSummary?: Record<string, unknown> | null;
  createdByName: string;
  decidedByName: string | null;
  decidedAt: string | null;
  createdAt: string;
}

export interface AiProposalDetail {
  id: number;
  proposalCode: string;
  intentType: AiIntentType;
  promptText: string;
  analysisSummary: string;
  context: Record<string, unknown>;
  options: AiProposalOption[];
  policyWarnings: string[];
  selectedOptionId: string | null;
  status: AiProposalStatus;
  decisionNote: string | null;
  executionResult: Record<string, unknown> | null;
  createdByName: string;
  decidedByName: string | null;
  decidedAt: string | null;
  createdAt?: string;
}

export interface AiProposalsListResponse {
  items: AiProposalSummary[];
  summary: {
    total: number;
    proposed: number;
    confirmed: number;
    rejected: number;
    conflictBlocked: number;
  };
}

export interface CreateAiProposalPayload {
  prompt: string;
  intentType?: AiIntentType;
  classId?: number | null;
  scheduleId?: number | null;
  teacherId?: number | null;
  campusId?: number | null;
  classIds?: number[];
  startDate?: string;
  durationMinutes?: number;
}

export interface ConfirmAiProposalResult {
  proposalId: number;
  proposalCode: string;
  status: 'confirmed';
  selectedOptionId: string;
  executionResult: Record<string, unknown>;
}

export interface RejectAiProposalResult {
  proposalId: number;
  proposalCode: string;
  status: 'rejected';
  decisionNote: string;
}
