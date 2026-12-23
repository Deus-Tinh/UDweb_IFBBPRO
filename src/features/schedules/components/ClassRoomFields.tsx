import { useState } from 'react';
import { useCatalog } from '../hooks/useCatalog';
import { fetchFacilities } from '../services/facilities';
import { selectableRooms } from '../utils/rooms';

export function ClassRoomFields() {
  const { data, error, reload } = useCatalog(fetchFacilities);
  const [roomId, setRoomId] = useState('');
  const rooms = data ? selectableRooms(data) : [];
  const selected = rooms.find((room) => room.id === Number(roomId));

  return (
    <>
      <div className="rp-field">
        <label htmlFor="cls-room">Phòng học</label>
        {data?.rooms.length === 0 ? (
          <>
            <input id="cls-room" name="room" required maxLength={64} placeholder="P.205" />
            <small>
              Chưa có danh mục phòng. Phòng nhập tay chưa được kiểm tra sức chứa và lịch ngừng sử
              dụng.
            </small>
          </>
        ) : (
          <>
            <select
              id="cls-room"
              name="roomId"
              required
              value={roomId}
              onChange={(event) => setRoomId(event.target.value)}
            >
              <option value="">{data ? 'Chọn phòng và cơ sở' : 'Đang tải phòng…'}</option>
              {rooms.map(({ id, roomCode, campus, capacity }) => (
                <option key={id} value={id}>
                  {roomCode} · {campus.campusCode} · {capacity} chỗ
                </option>
              ))}
            </select>
            {selected && (
              <small>
                {selected.campus.name}
                {selected.equipment && ` · ${selected.equipment}`}
              </small>
            )}
            {data && !rooms.length && (
              <small>Không có phòng đang hoạt động. Liên hệ quản trị viên để mở phòng.</small>
            )}
          </>
        )}
        {error && (
          <div role="alert">
            {error}{' '}
            <button className="rp-btn" type="button" onClick={reload}>
              Thử lại
            </button>
          </div>
        )}
      </div>
      <div className="rp-field">
        <label htmlFor="cls-max">Sĩ số tối đa</label>
        <input
          id="cls-max"
          name="maxStudents"
          type="number"
          required
          min={1}
          max={selected?.capacity ?? 65535}
          defaultValue={18}
        />
      </div>
    </>
  );
}
