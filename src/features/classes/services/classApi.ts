import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { ClassCatalogRow, ClassLifecycleStatus } from '../types/class.types';

export async function fetchClassesCatalog(
  filters: { status?: ClassLifecycleStatus | ''; q?: string } = {},
): Promise<ClassCatalogRow[]> {
  const params = new URLSearchParams();
  if (filters.status) params.set('status', filters.status);
  if (filters.q?.trim()) params.set('q', filters.q.trim());
  const query = params.toString();
  const res = await httpRequest<ApiResponse<{ items: ClassCatalogRow[]; total: number }>>(
    `/classes${query ? `?${query}` : ''}`,
  );
  return res.data.items;
}

export async function updateClassLifecycleStatus(
  classId: number,
  status: ClassLifecycleStatus,
  reason = '',
): Promise<{ id: number; classCode: string; status: ClassLifecycleStatus }> {
  const res = await httpRequest<
    ApiResponse<{ id: number; classCode: string; status: ClassLifecycleStatus }>
  >(`/classes/${classId}/status`, {
    method: 'PATCH',
    body: { status, reason },
  });
  return res.data;
}
