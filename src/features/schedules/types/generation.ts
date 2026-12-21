export interface GenerationRequest {
  classId: number;
  startDate: string;
  sessionCount: number;
  durationMinutes: number;
  weekdays: number[];
  timeSlotId: number;
}

export interface ClassSchedulePlan {
  classId: number;
  startDate: string;
  endDate: string;
  timeSlot: string;
  location: string;
  sessions: { eventDate: string; title: string }[];
  skipped: { eventDate: string; reason: string }[];
}
