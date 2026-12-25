export type ClassLifecycleStatus = 'open' | 'ongoing' | 'completed' | 'cancelled';

export interface ClassCatalogRow {
  id: number;
  courseId: number;
  courseCode: string;
  courseTitle: string;
  languageGroup: string;
  teacherId: number | null;
  teacherCode: string | null;
  teacherName: string | null;
  classCode: string;
  campus: string;
  room: string;
  roomId: number | null;
  roomCapacity: number | null;
  startDate: string;
  endDate: string | null;
  maxStudents: number;
  tuitionFee: number;
  status: ClassLifecycleStatus;
  enrolledCount: number;
  confirmedCount: number;
}
