export interface TeachingPeriod {
  id: number;
  weekday: number;
  startTime: string;
  endTime: string;
  kind: 'available' | 'unavailable';
}

export interface TeacherLimits {
  maxDailyMinutes: number | null;
  maxWeeklyMinutes: number | null;
  courseIds: number[];
}

export interface TeacherRule extends TeacherLimits {
  id: number;
  teacherCode: string;
  fullName: string;
  specialization: string;
  availability: TeachingPeriod[];
}

export interface CourseRule {
  id: number;
  courseCode: string;
  title: string;
  requiredEquipment: string;
}

export interface CampusRule {
  id: number;
  campusCode: string;
  name: string;
  travelMinutes: number;
}

export interface ScheduleRules {
  teachers: TeacherRule[];
  courses: CourseRule[];
  campuses: CampusRule[];
}
