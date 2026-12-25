import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type {
  CreatePlacementTestPayload,
  PlacementRecommendationResult,
  PlacementTestRow,
} from '../types/placementTests.types';

export async function fetchPlacementTests(
  filters: { studentId?: number; languageGroup?: string } = {},
): Promise<PlacementTestRow[]> {
  const params = new URLSearchParams();
  if (filters.studentId) params.set('studentId', String(filters.studentId));
  if (filters.languageGroup?.trim()) params.set('languageGroup', filters.languageGroup.trim());
  const q = params.toString();
  const res = await httpRequest<ApiResponse<{ items: PlacementTestRow[]; total: number }>>(
    `/placement-tests${q ? `?${q}` : ''}`,
  );
  return res.data.items;
}

export async function createPlacementTest(
  payload: CreatePlacementTestPayload,
): Promise<{ data: PlacementRecommendationResult & { id: number }; message: string }> {
  const res = await httpRequest<ApiResponse<PlacementRecommendationResult & { id: number }>>(
    '/placement-tests',
    {
      method: 'POST',
      body: payload,
    },
  );
  return {
    data: res.data,
    message: res.message || 'Đã lưu kết quả kiểm tra đầu vào.',
  };
}

export async function fetchPlacementRecommendations(
  testId: number,
): Promise<PlacementRecommendationResult> {
  const res = await httpRequest<ApiResponse<PlacementRecommendationResult>>(
    `/placement-tests/${testId}/recommendations`,
  );
  return res.data;
}
