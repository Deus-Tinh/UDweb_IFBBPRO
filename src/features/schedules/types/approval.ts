export type ReviewStatus = 'draft' | 'approved' | 'published' | 'discarded';
export type ReviewAction = 'edit' | 'approve' | 'publish' | 'discard';

export interface LessonDraft {
  title: string;
  eventDate: string;
  timeSlot: string;
}

export interface ScheduleReview {
  classId: number;
  classCode: string;
  version: number;
  status: ReviewStatus;
  createdAt: string;
}

export interface ScheduleVersion {
  version: number;
  status: ReviewStatus;
  actorName: string;
  actorId: number;
  reason: string;
  createdAt: string;
  snapshot: {
    wholeCourse: boolean;
    startDate?: string;
    teacherName: string;
    location: string;
    sessions: (LessonDraft & { scheduleCode?: string })[];
  };
}

export type ReviewRequest = { expectedVersion: number; reason: string } & (
  | ({ action: 'edit'; lessonNumber: number } & LessonDraft)
  | { action: Exclude<ReviewAction, 'edit'> }
);
