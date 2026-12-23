import { useState } from 'react';
import { useCatalog } from '../hooks/useCatalog';
import { fetchAvailability, removePeriod, savePeriod } from '../services/rules';
import type { TeachingPeriod } from '../types/rules';
import { weekdays } from '../utils/calendar';
import { CatalogDialog } from './CatalogDialog';

type PeriodEdit =
  { action: 'save'; period?: TeachingPeriod } | { action: 'delete'; period: TeachingPeriod };

function periodText(period: TeachingPeriod) {
  return `${weekdays[period.weekday - 1]} · ${period.startTime} – ${period.endTime}`;
}

export function PeriodList({
  periods,
  onEdit,
}: {
  periods: TeachingPeriod[];
  onEdit?: (edit: PeriodEdit) => void;
}) {
  if (!periods.length) return <p className="rbac-muted">Chưa khai báo khung giờ rảnh hoặc bận.</p>;
  return (
    <div className="sc-periods">
      {periods.map((period) => (
        <div key={period.id} className="sc-toolbar">
          <div className="sc-actions">
            <span className={`rbac-tag${period.kind === 'available' ? '' : ' rbac-tag--danger'}`}>
              {period.kind === 'available' ? 'Rảnh' : 'Bận'}
            </span>
            {periodText(period)}
          </div>
          {onEdit && (
            <div className="sc-actions">
              <button
                className="rbac-btn rbac-btn--outline rbac-btn--sm"
                onClick={() => onEdit({ action: 'save', period })}
              >
                Sửa
              </button>
              <button
                className="rbac-btn rbac-btn--danger rbac-btn--sm"
                onClick={() => onEdit({ action: 'delete', period })}
              >
                Xóa
              </button>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

export function TeachingAvailability() {
  const { data, error, reload } = useCatalog(fetchAvailability);
  const [edit, setEdit] = useState<PeriodEdit>();
  const [notice, setNotice] = useState('');
  const period = edit?.period;

  return (
    <section className="rbac-card sc-catalog">
      <div className="sc-toolbar">
        <h2>Giờ rảnh và bận hằng tuần</h2>
        <button
          className="rbac-btn rbac-btn--primary"
          disabled={!data}
          onClick={() => setEdit({ action: 'save' })}
        >
          Thêm khung giờ
        </button>
      </div>
      <p className="rbac-muted">
        Nếu khai báo giờ rảnh, hãy nhập đủ các khoảng có thể dạy trong tuần. Giờ bận luôn được ưu
        tiên. Thay đổi chỉ áp dụng khi xếp buổi mới.
      </p>
      {notice && (
        <p role="status" className="rp-alert rp-alert--success">
          {notice}
        </p>
      )}
      {error ? (
        <div role="alert">
          {error}{' '}
          <button className="rp-btn rp-btn--outline" onClick={reload}>
            Thử lại
          </button>
        </div>
      ) : data ? (
        <PeriodList periods={data} onEdit={setEdit} />
      ) : (
        <p role="status">Đang tải…</p>
      )}
      {edit && (
        <CatalogDialog
          title={
            edit.action === 'delete'
              ? 'Xóa khung giờ?'
              : period
                ? 'Sửa khung giờ'
                : 'Thêm khung giờ'
          }
          onCancel={() => setEdit(undefined)}
          confirmLabel={edit.action === 'delete' ? 'Xóa khung giờ' : undefined}
          onSave={async (form) => {
            if (edit.action === 'delete') {
              await removePeriod(edit.period.id);
              setNotice('Đã xóa khung giờ.');
            } else {
              const startTime = String(form.get('start'));
              const endTime = String(form.get('end'));
              if (startTime >= endTime) throw new Error('Giờ kết thúc phải sau giờ bắt đầu.');
              await savePeriod(
                {
                  weekday: Number(form.get('weekday')),
                  startTime,
                  endTime,
                  kind: form.get('kind') === 'available' ? 'available' : 'unavailable',
                },
                period?.id,
              );
              setNotice('Đã lưu khung giờ.');
            }
            setEdit(undefined);
            reload();
          }}
        >
          {edit.action === 'delete' ? (
            <p>{periodText(edit.period)}</p>
          ) : (
            <>
              <div className="rbac-field-row">
                <div className="rbac-field">
                  <label htmlFor="period-day">Ngày trong tuần</label>
                  <select id="period-day" name="weekday" defaultValue={period?.weekday}>
                    {weekdays.map((day, index) => (
                      <option key={day} value={index + 1}>
                        {day}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="rbac-field">
                  <label htmlFor="period-kind">Trạng thái</label>
                  <select id="period-kind" name="kind" defaultValue={period?.kind ?? 'unavailable'}>
                    <option value="unavailable">Bận</option>
                    <option value="available">Rảnh</option>
                  </select>
                </div>
              </div>
              <div className="rbac-field-row">
                <div className="rbac-field">
                  <label htmlFor="period-start">Bắt đầu</label>
                  <input
                    id="period-start"
                    type="time"
                    name="start"
                    defaultValue={period?.startTime}
                    required
                  />
                </div>
                <div className="rbac-field">
                  <label htmlFor="period-end">Kết thúc</label>
                  <input
                    id="period-end"
                    type="time"
                    name="end"
                    defaultValue={period?.endTime}
                    required
                  />
                </div>
              </div>
            </>
          )}
        </CatalogDialog>
      )}
    </section>
  );
}
