import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  ApplyOptimizationJobResult,
  CreateOptimizationJobPayload,
  OptimizationJobSummary,
} from '../types/optimizer.types';

export async function fetchOptimizationJobs(): Promise<OptimizationJobSummary[]> {
  const res = await httpRequest<ApiResponse<{ items: OptimizationJobSummary[] }>>(
    '/schedule-optimizer/jobs',
  );
  return res.data.items;
}

export async function fetchOptimizationJobDetail(jobId: number): Promise<OptimizationJobSummary> {
  const res = await httpRequest<ApiResponse<OptimizationJobSummary>>(
    `/schedule-optimizer/jobs/${jobId}`,
  );
  return res.data;
}

export async function runTermOptimizationJob(
  payload: CreateOptimizationJobPayload,
): Promise<ApiResponse<OptimizationJobSummary>> {
  return httpRequest<ApiResponse<OptimizationJobSummary>>('/schedule-optimizer/jobs', {
    method: 'POST',
    body: payload,
  });
}

export async function applyOptimizationJobAsDrafts(
  jobId: number,
): Promise<ApiResponse<ApplyOptimizationJobResult>> {
  return httpRequest<ApiResponse<ApplyOptimizationJobResult>>(
    `/schedule-optimizer/jobs/${jobId}/apply`,
    { method: 'POST' },
  );
}
