import { deleteRoomClosure, saveFacility } from '../services/facilities';
import type { Campus, Room, RoomClosure } from '../types/facilities';
import { formatLocalMinute } from '../utils/rooms';
import { CatalogDialog } from './CatalogDialog';

export type FacilityEdit =
  | { kind: 'campus'; campus?: Campus }
  | { kind: 'room'; campus: Campus; room?: Room }
  | { kind: 'closure'; room: Room; closure?: RoomClosure }
  | { kind: 'delete'; room: Room; closure: RoomClosure };

interface Props {
  edit: FacilityEdit;
  onCancel: () => void;
  onSaved: (message: string, campusId?: number) => void;
}

function CodeField({ label, code }: { label: string; code?: string }) {
  return (
    <div className="rbac-field">
      <label htmlFor="facility-code">{label}</label>
      <input
        id="facility-code"
        name="code"
        required
        readOnly={!!code}
        defaultValue={code}
        maxLength={32}
        pattern="[A-Za-z0-9][A-Za-z0-9._\-]*"
        title="Bắt đầu bằng chữ hoặc số. Chỉ dùng chữ không dấu, số, dấu chấm, gạch dưới và gạch ngang."
      />
    </div>
  );
}

export function FacilityEditor({ edit, onCancel, onSaved }: Props) {
  if (edit.kind === 'delete') {
    const { closure, room } = edit;
    return (
      <CatalogDialog
        title={`Xóa lịch ngừng sử dụng phòng ${room.roomCode}?`}
        confirmLabel="Xóa lịch"
        onCancel={onCancel}
        onSave={async () => {
          await deleteRoomClosure(closure.id);
          onSaved('Đã xóa lịch ngừng sử dụng.');
        }}
      >
        <p className="rbac-muted">
          {formatLocalMinute(closure.startAt)} – {formatLocalMinute(closure.endAt)} ·{' '}
          {closure.reason}
        </p>
      </CatalogDialog>
    );
  }

  if (edit.kind === 'closure') {
    const { room, closure } = edit;
    return (
      <CatalogDialog
        title={`${closure ? 'Sửa' : 'Thêm'} lịch ngừng sử dụng · ${room.roomCode}`}
        onCancel={onCancel}
        onSave={async (form) => {
          const startAt = String(form.get('startAt'));
          const endAt = String(form.get('endAt'));
          if (endAt <= startAt) throw new Error('Thời điểm kết thúc phải sau thời điểm bắt đầu.');
          await saveFacility(
            {
              resource: 'room-closures',
              body: {
                roomId: room.id,
                startAt,
                endAt,
                reason: String(form.get('reason')).trim(),
              },
            },
            closure?.id,
          );
          onSaved(`Đã lưu lịch ngừng sử dụng phòng ${room.roomCode}.`);
        }}
      >
        <p className="rbac-muted">Theo giờ Việt Nam. Phòng sẽ bị chặn xếp lịch trong khoảng này.</p>
        <div className="rbac-field">
          <label htmlFor="closure-start">Bắt đầu</label>
          <input
            id="closure-start"
            name="startAt"
            type="datetime-local"
            required
            defaultValue={closure?.startAt.slice(0, 16)}
          />
        </div>
        <div className="rbac-field">
          <label htmlFor="closure-end">Kết thúc</label>
          <input
            id="closure-end"
            name="endAt"
            type="datetime-local"
            required
            defaultValue={closure?.endAt.slice(0, 16)}
          />
        </div>
        <div className="rbac-field">
          <label htmlFor="closure-reason">Lý do</label>
          <input
            id="closure-reason"
            name="reason"
            required
            maxLength={255}
            defaultValue={closure?.reason}
            placeholder="Bảo trì máy chiếu"
          />
        </div>
      </CatalogDialog>
    );
  }

  const item = edit.kind === 'campus' ? edit.campus : edit.room;
  const subject = edit.kind === 'campus' ? 'cơ sở' : 'phòng học';
  return (
    <CatalogDialog
      title={`${item ? 'Sửa' : 'Thêm'} ${subject}`}
      onCancel={onCancel}
      onSave={async (form) => {
        const code = String(form.get('code')).trim().toUpperCase();
        const active = form.has('active');
        if (edit.kind === 'campus') {
          const id = await saveFacility(
            {
              resource: 'campuses',
              body: {
                campusCode: code,
                name: String(form.get('name')).trim(),
                active,
              },
            },
            item?.id,
          );
          onSaved(`Đã lưu cơ sở ${code}.`, id);
        } else {
          await saveFacility(
            {
              resource: 'rooms',
              body: {
                campusId: edit.campus.id,
                roomCode: code,
                capacity: Number(form.get('capacity')),
                equipment: String(form.get('equipment')).trim(),
                active,
              },
            },
            item?.id,
          );
          onSaved(`Đã lưu phòng ${code}.`);
        }
      }}
    >
      {edit.kind === 'campus' ? (
        <>
          <CodeField label="Mã cơ sở" code={edit.campus?.campusCode} />
          <div className="rbac-field">
            <label htmlFor="campus-name">Tên cơ sở</label>
            <input
              id="campus-name"
              name="name"
              defaultValue={edit.campus?.name}
              maxLength={120}
              required
            />
          </div>
        </>
      ) : (
        <>
          <p className="rbac-muted">
            {edit.campus.campusCode} · {edit.campus.name}
          </p>
          <CodeField label="Mã phòng" code={edit.room?.roomCode} />
          <div className="rbac-field">
            <label htmlFor="room-capacity">Sức chứa (chỗ)</label>
            <input
              id="room-capacity"
              name="capacity"
              type="number"
              required
              min={1}
              max={65535}
              defaultValue={edit.room?.capacity}
            />
          </div>
          <div className="rbac-field">
            <label htmlFor="room-equipment">Thiết bị</label>
            <input
              id="room-equipment"
              name="equipment"
              maxLength={500}
              defaultValue={edit.room?.equipment}
              placeholder="Máy chiếu, loa, bảng tương tác"
            />
          </div>
        </>
      )}
      <label>
        <input type="checkbox" name="active" defaultChecked={item?.active ?? true} /> Cho phép sử
        dụng {subject}
      </label>
    </CatalogDialog>
  );
}
