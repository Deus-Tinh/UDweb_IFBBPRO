export interface TeacherQualificationItem {
  courseId: number;
  courseCode: string;
  title: string;
}

export interface TeacherAvailabilityItem {
  id: number;
  dayOfWeek: number;
  startTime: string;
  endTime: string;
  availabilityType: 'available' | 'unavailable';
}

export interface TeacherDirectoryRow {
  id: number;
  userId: number | null;
  teacherCode: string;
  fullName: string;
  phone: string;
  email: string;
  specialization: string;
  qualification: string | null;
  address: string | null;
  bio: string | null;
  isActive: boolean;
  maxDailyMinutes: number | null;
  maxWeeklyMinutes: number | null;
  activeClassCount: number;
  qualifications: TeacherQualificationItem[];
  availability: TeacherAvailabilityItem[];
}

export interface CreateTeacherPayload {
  fullName: string;
  phone: string;
  email: string;
  specialization: string;
  qualification?: string;
  maxDailyMinutes?: number;
  maxWeeklyMinutes?: number;
  teacherCode?: string;
}

export interface UpdateTeacherPayload {
  fullName?: string;
  phone?: string;
  specialization?: string;
  qualification?: string;
  isActive?: boolean;
}
