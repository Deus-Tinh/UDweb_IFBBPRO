import { formatLocalMinute, selectableRooms } from '../utils/rooms';

export function verifyRooms() {
  const room = { roomCode: 'P.101', active: true, capacity: 16, equipment: 'Loa' };
  const available = selectableRooms({
    campuses: [
      { id: 1, campusCode: 'CS1', name: 'Cơ sở 1', active: true },
      { id: 2, campusCode: 'CS2', name: 'Cơ sở 2', active: false },
    ],
    rooms: [
      { ...room, id: 1, campusId: 2 },
      { ...room, id: 2, campusId: 1 },
      { ...room, id: 3, campusId: 1, roomCode: 'P.102', active: false },
    ],
    closures: [],
  });
  if (available.length !== 1 || available[0].id !== 2 || available[0].campus.campusCode !== 'CS1') {
    throw new Error('Chỉ chọn được phòng và cơ sở đang hoạt động.');
  }
  if (formatLocalMinute('2027-01-04T00:15') !== '04/01/2027 00:15') {
    throw new Error('Phải giữ nguyên giờ địa phương khi hiển thị lịch ngừng sử dụng.');
  }
}
