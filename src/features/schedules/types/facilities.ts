export interface Campus {
  id: number;
  campusCode: string;
  name: string;
  active: boolean;
}

export interface Room {
  id: number;
  campusId: number;
  roomCode: string;
  capacity: number;
  equipment: string;
  active: boolean;
}

export interface RoomClosure {
  id: number;
  roomId: number;
  startAt: string;
  endAt: string;
  reason: string;
}

export interface Facilities {
  campuses: Campus[];
  rooms: Room[];
  closures: RoomClosure[];
}
