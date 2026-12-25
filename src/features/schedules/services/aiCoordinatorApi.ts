import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  AiProposalDetail,
  AiProposalsListResponse,
  ConfirmAiProposalResult,
  CreateAiProposalPayload,
  RejectAiProposalResult,
} from '../types/aiCoordinator.types';

export async function fetchAiProposals(): Promise<AiProposalsListResponse> {
  const res = await httpRequest<ApiResponse<AiProposalsListResponse>>('/ai-coordinator/proposals', {
    method: 'GET',
  });
  return res.data;
}

export async function fetchAiProposalDetail(proposalId: number): Promise<AiProposalDetail> {
  const res = await httpRequest<ApiResponse<AiProposalDetail>>(
    `/ai-coordinator/proposals/${proposalId}`,
    {
      method: 'GET',
    },
  );
  return res.data;
}

export async function createAiProposalRequest(
  payload: CreateAiProposalPayload,
): Promise<{ data: AiProposalDetail; message: string }> {
  const res = await httpRequest<ApiResponse<AiProposalDetail>>('/ai-coordinator/proposals', {
    method: 'POST',
    body: payload,
  });
  return {
    data: res.data,
    message: res.message ?? 'Đã tạo đề xuất điều phối từ AI Agent.',
  };
}

export async function confirmAiProposalRequest(
  proposalId: number,
  optionId: string,
  note?: string,
): Promise<{ data: ConfirmAiProposalResult; message: string }> {
  const res = await httpRequest<ApiResponse<ConfirmAiProposalResult>>(
    `/ai-coordinator/proposals/${proposalId}/confirm`,
    {
      method: 'POST',
      body: { optionId, note },
    },
  );
  return {
    data: res.data,
    message: res.message ?? 'Đã kiểm tra trùng lịch và xác nhận phương án.',
  };
}

export async function rejectAiProposalRequest(
  proposalId: number,
  note: string,
): Promise<{ data: RejectAiProposalResult; message: string }> {
  const res = await httpRequest<ApiResponse<RejectAiProposalResult>>(
    `/ai-coordinator/proposals/${proposalId}/reject`,
    {
      method: 'POST',
      body: { note },
    },
  );
  return {
    data: res.data,
    message: res.message ?? 'Đã từ chối đề xuất AI.',
  };
}
