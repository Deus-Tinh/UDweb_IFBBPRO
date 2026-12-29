import { httpRequest } from '@/shared/services';
import type { ApiResponse } from '@/shared/types';
import type { StudentProfile360Data } from '../types/studentProfile360.types';

export async function fetchStudentProfile360(studentId: number): Promise<StudentProfile360Data> {
  const res = await httpRequest<ApiResponse<StudentProfile360Data>>(
    `/students/${encodeURIComponent(String(studentId))}/profile-360`,
  );
  return res.data;
}
