import { useId } from 'react';
import { useCatalog } from '../hooks/useCatalog';
import { fetchCalendar } from '../services/calendar';
import { campusCalendar, dayWarning, formatSlot } from '../utils/calendar';

interface Props {
  campusId?: number | null;
  date: string;
  value: string;
  onChange: (value: string) => void;
}

export function ScheduleSlotField({ campusId, date, value, onChange }: Props) {
  const baseId = useId();
  const presetId = `${baseId}-preset`;
  const slotId = `${baseId}-slot`;
  const { data, error, reload } = useCatalog(fetchCalendar);
  const calendar = data && campusCalendar(data, campusId);
  const slots = calendar?.timeSlots.filter((slot) => slot.active) ?? [];
  const selected = slots.find((slot) => formatSlot(slot) === value);
  const warning = calendar && dayWarning(calendar, date);

  return (
    <div className="rp-field">
      <label htmlFor={slots.length ? presetId : slotId}>Ca học</label>
      {slots.length > 0 && (
        <select
          id={presetId}
          value={selected ? value : ''}
          onChange={(e) => onChange(e.target.value)}
        >
          <option value="">Nhập giờ khác</option>
          {slots.map((slot) => (
            <option key={slot.id} value={formatSlot(slot)}>
              {slot.slotCode} · {formatSlot(slot)}
            </option>
          ))}
        </select>
      )}
      {!selected && (
        <input
          id={slotId}
          aria-label="Khung giờ học"
          value={value}
          required
          placeholder="18:30 - 20:30"
          onChange={(e) => onChange(e.target.value)}
        />
      )}
      {warning && (
        <small role="alert" className="rp-field-error">
          {warning}
        </small>
      )}
      {error && (
        <small role="alert">
          Không tải được ca học.{' '}
          <button type="button" onClick={reload}>
            Thử lại
          </button>
        </small>
      )}
    </div>
  );
}
