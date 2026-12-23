import type { Campus } from './facilities';

export interface CalendarCampus extends Campus {
  studyDays: number[];
}

export interface TimeSlot {
  id: number;
  campusId: number;
  slotCode: string;
  startTime: string;
  endTime: string;
  active: boolean;
}

export interface Holiday {
  id: number;
  campusId: number | null;
  holidayDate: string;
  title: string;
  affectedSessions: {
    id: number;
    classCode: string;
    title: string;
    timeSlot: string;
    location: string;
    isLocked: boolean;
  }[];
}

export interface AcademicCalendar {
  campuses: CalendarCampus[];
  timeSlots: TimeSlot[];
  holidays: Holiday[];
}
