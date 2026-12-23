import { saveCatalogItem } from '../services/catalog';
import { deleteHoliday, updateStudyDays } from '../services/calendar';
import type { CalendarCampus, Holiday, TimeSlot } from '../types/calendar';
import { weekdays } from '../utils/calendar';
import { CatalogDialog, CodeField } from './CatalogDialog';

export type CalendarEdit =
  | { kind: 'days'; campus: CalendarCampus }
  | { kind: 'slot'; campus: CalendarCampus; slot?: TimeSlot }
  | { kind: 'holiday'; campus?: CalendarCampus; holiday?: Holiday }
  | { kind: 'delete'; holiday: Holiday };

interface Props {
  edit: CalendarEdit;
  onCancel: () => void;
  onSaved: (message: string, holidayId?: number) => void;
}

export function CalendarEditor({ edit, onSaved, onCancel }: Props) {
  if (edit.kind === 'days') {
    const { campus } = edit;
    return (
      <CatalogDialog
        title={`Ngày học · ${campus.campusCode}`}
        onCancel={onCancel}
        onSave={async (form) => {
          const days = form.getAll('day').map(Number);
          if (!days.length) throw new Error('Chọn ít nhất một ngày học trong tuần.');
          await updateStudyDays(campus.id, days);
          onSaved('Đã cập nhật ngày học trong tuần.');
        }}
      >
        <p className="rbac-muted">Chọn các ngày được phép xếp buổi mới tại {campus.name}.</p>
        {weekdays.map((label, index) => (
          <label key={label}>
            <input
              type="checkbox"
              name="day"
              value={index + 1}
              defaultChecked={campus.studyDays.includes(index + 1)}
            />{' '}
            {label}
          </label>
        ))}
      </CatalogDialog>
    );
  }
  if (edit.kind === 'slot') {
    const { campus, slot } = edit;
    return (
      <CatalogDialog
        title={`${slot ? 'Sửa' : 'Thêm'} ca học · ${campus.campusCode}`}
        onCancel={onCancel}
        onSave={async (form) => {
          const startTime = String(form.get('startTime'));
          const endTime = String(form.get('endTime'));
          if (startTime >= endTime) throw new Error('Giờ kết thúc phải sau giờ bắt đầu.');
          await saveCatalogItem(
            {
              resource: 'time-slots',
              body: {
                campusId: campus.id,
                slotCode: String(form.get('code')).toUpperCase(),
                startTime,
                endTime,
                active: form.has('active'),
              },
            },
            slot?.id,
          );
          onSaved('Đã lưu ca học. Các buổi đã xếp giữ nguyên khung giờ.');
        }}
      >
        <CodeField label="Mã ca" code={slot?.slotCode} />
        <div className="rbac-field-row">
          <div className="rbac-field">
            <label htmlFor="slot-start">Bắt đầu</label>
            <input
              id="slot-start"
              type="time"
              name="startTime"
              required
              defaultValue={slot?.startTime}
            />
          </div>
          <div className="rbac-field">
            <label htmlFor="slot-end">Kết thúc</label>
            <input id="slot-end" type="time" name="endTime" required defaultValue={slot?.endTime} />
          </div>
        </div>
        <label>
          <input type="checkbox" name="active" defaultChecked={slot?.active ?? true} /> Hiện trong
          danh sách chọn ca
        </label>
      </CatalogDialog>
    );
  }
  const { holiday } = edit;
  if (edit.kind === 'delete') {
    return (
      <CatalogDialog
        title="Xóa ngày nghỉ?"
        confirmLabel="Xóa ngày nghỉ"
        onCancel={onCancel}
        onSave={async () => {
          await deleteHoliday(edit.holiday.id);
          onSaved('Đã xóa ngày nghỉ.');
        }}
      >
        <p className="rbac-muted">
          {edit.holiday.title} · {edit.holiday.holidayDate.split('-').reverse().join('/')} ·{' '}
          {edit.holiday.campusId === null ? 'Toàn trung tâm' : 'Cơ sở đang chọn'}
        </p>
      </CatalogDialog>
    );
  }
  const { campus } = edit;
  return (
    <CatalogDialog
      title={holiday ? 'Sửa ngày nghỉ' : 'Thêm ngày nghỉ'}
      onCancel={onCancel}
      onSave={async (form) => {
        const scope = Number(form.get('campusId')) || null;
        const id = await saveCatalogItem(
          {
            resource: 'holidays',
            body: {
              campusId: scope,
              holidayDate: String(form.get('date')),
              title: String(form.get('title')).trim(),
            },
          },
          holiday?.id,
        );
        onSaved('Đã lưu ngày nghỉ.', id);
      }}
    >
      <div className="rbac-field">
        <label htmlFor="holiday-scope">Phạm vi áp dụng</label>
        <select
          id="holiday-scope"
          name="campusId"
          defaultValue={holiday ? (holiday.campusId ?? '') : (campus?.id ?? '')}
        >
          {campus && (
            <option value={campus.id}>
              {campus.campusCode} · {campus.name}
            </option>
          )}
          <option value="">Toàn trung tâm</option>
        </select>
      </div>
      <div className="rbac-field">
        <label htmlFor="holiday-date">Ngày nghỉ</label>
        <input
          id="holiday-date"
          type="date"
          required
          name="date"
          defaultValue={holiday?.holidayDate}
        />
      </div>
      <div className="rbac-field">
        <label htmlFor="holiday-title">Tên ngày nghỉ</label>
        <input
          id="holiday-title"
          required
          name="title"
          maxLength={180}
          defaultValue={holiday?.title}
        />
      </div>
      <p className="rbac-muted">
        Sau khi lưu, bạn sẽ thấy các buổi cần dời hoặc học bù. Lịch hiện tại được giữ nguyên.
      </p>
    </CatalogDialog>
  );
}
