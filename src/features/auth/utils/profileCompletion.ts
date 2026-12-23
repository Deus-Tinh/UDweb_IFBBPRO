import type { UserProfileData, UserRole } from '@/features/auth/types/auth.types';

export const PROFILE_FIELD_LABELS: Record<string, string> = {
  fullName: 'Họ và tên',
  phone: 'Số điện thoại',
  dateOfBirth: 'Ngày sinh',
  address: 'Địa chỉ liên hệ',
  specialization: 'Chuyên môn giảng dạy',
  qualification: 'Học vị / chứng chỉ',
  bio: 'Giới thiệu / ghi chú',
  department: 'Bộ phận / chức danh',
  idCardNumber: 'Số CCCD / CMND',
};

function hasText(value: string | null | undefined): boolean {
  return typeof value === 'string' && value.trim() !== '';
}

/**
 * Compute required profile completion matching backend rules.
 * Optional idCardNumber (CCCD/CMND) is intentionally excluded from denominator.
 */
export function computeLocalProfileCompletion(
  role: UserRole,
  profile: Pick<
    UserProfileData,
    'fullName' | 'phone' | 'department' | 'address' | 'bio' | 'studentProfile' | 'teacherProfile'
  >,
): { completionPercent: number; missingFields: string[] } {
  let checks: Array<[string, boolean]>;

  if (role === 'student') {
    checks = [
      ['fullName', hasText(profile.fullName)],
      ['phone', hasText(profile.phone)],
      ['dateOfBirth', hasText(profile.studentProfile?.dateOfBirth)],
      ['address', hasText(profile.address)],
    ];
  } else if (role === 'teacher') {
    checks = [
      ['fullName', hasText(profile.fullName)],
      ['phone', hasText(profile.phone)],
      ['specialization', hasText(profile.teacherProfile?.specialization)],
      ['qualification', hasText(profile.teacherProfile?.qualification)],
      ['bio', hasText(profile.bio)],
    ];
  } else if (role === 'staff') {
    checks = [
      ['fullName', hasText(profile.fullName)],
      ['phone', hasText(profile.phone)],
      ['department', hasText(profile.department)],
      ['address', hasText(profile.address)],
    ];
  } else {
    checks = [
      ['fullName', hasText(profile.fullName)],
      ['phone', hasText(profile.phone)],
      ['department', hasText(profile.department)],
    ];
  }

  const missingFields = checks.filter(([, ok]) => !ok).map(([key]) => key);
  const completedCount = checks.length - missingFields.length;
  const completionPercent =
    checks.length > 0 ? Math.round((completedCount / checks.length) * 100) : 100;

  return { completionPercent, missingFields };
}

export function formatMissingFieldLabels(fields: string[]): string[] {
  return fields.map((key) => PROFILE_FIELD_LABELS[key] ?? key);
}
