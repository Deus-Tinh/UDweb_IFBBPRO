import { useCallback, useState } from 'react';
import type { ClassOverviewRow } from '@/features/auth';
import { useCatalog } from '../hooks/useCatalog';
import { fetchScheduleReviews, fetchScheduleVersions, reviewSchedule } from '../services/approval';
import type { ReviewAction, ReviewRequest, ReviewStatus, ScheduleVersion } from '../types/approval';
import { describeDay } from '../utils/generation';
import { CatalogDialog } from './CatalogDialog';
import { ScheduleSlotField } from './ScheduleSlotField';
import './generation.css';

const labels: Record<ReviewStatus, string> = {
  draft: 'Bản nháp',
  approved: 'Đã duyệt',
  published: 'Đã công bố',
  discarded: 'Đã bỏ',
};
const actions: Record<ReviewAction, string> = {
  edit: 'Sửa buổi học',
  approve: 'Duyệt lịch',
  publish: 'Công bố lịch',
  discard: 'Bỏ bản nháp',
};
const messages: Record<ReviewAction, string> = {
  edit: 'Đã lưu phiên bản mới. Cần duyệt lại trước khi công bố.',
  approve: 'Đã duyệt lịch. Giáo viên và học viên chỉ thấy lịch sau khi công bố.',
  publish: 'Đã công bố lịch cho giáo viên và học viên đã ghi danh.',
  discard: 'Đã bỏ bản nháp và giữ lại lịch sử.',
};
interface Props {
  classes: ClassOverviewRow[];
  initialClassId?: number;
  onPublished: () => Promise<void>;
}
type DialogAction = { action: 'edit'; index: number } | { action: Exclude<ReviewAction, 'edit'> };

function ReviewDialog({
  dialog,
  current,
  cls,
  onCancel,
  onSave,
}: {
  dialog: DialogAction;
  current: ScheduleVersion;
  cls: ClassOverviewRow;
  onCancel: () => void;
  onSave: (body: ReviewRequest) => Promise<void>;
}) {
  const { action } = dialog;
  const { sessions, startDate } = current.snapshot;
  const lesson = dialog.action === 'edit' ? sessions[dialog.index] : undefined;
  const [date, setDate] = useState(lesson?.eventDate ?? '');
  const [slot, setSlot] = useState(lesson?.timeSlot ?? '');
  return (
    <CatalogDialog
      title={actions[action]}
      confirmLabel={action === 'discard' ? actions.discard : undefined}
      submitLabel={action === 'edit' ? 'Lưu bản nháp' : actions[action]}
      onCancel={onCancel}
      onSave={async (form) => {
        const reason = String(form.get('reason')).trim();
        if (!reason) throw new Error('Vui lòng nhập lý do.');
        const base = { expectedVersion: current.version, reason };
        await onSave(
          dialog.action === 'edit'
            ? {
                ...base,
                action: 'edit',
                lessonNumber: dialog.index + 1,
                title: String(form.get('title')).trim(),
                eventDate: date,
                timeSlot: slot,
              }
            : { ...base, action: dialog.action },
        );
      }}
    >
      <strong>
        {cls.classCode} · Phiên bản {current.version} · {sessions.length} buổi
      </strong>
      {lesson && (
        <>
          <div className="rp-field">
            <label htmlFor="review-title">Nội dung buổi học</label>
            <input
              id="review-title"
              name="title"
              required
              defaultValue={lesson.title}
              maxLength={180}
            />
          </div>
          <div className="rp-field">
            <label htmlFor="review-date">Ngày học</label>
            <input
              id="review-date"
              type="date"
              required
              value={date}
              min={startDate ?? '1000-01-01'}
              max="9999-12-31"
              onChange={(e) => setDate(e.target.value)}
            />
          </div>
          <ScheduleSlotField campusId={cls.campusId} date={date} value={slot} onChange={setSlot} />
          {current.status === 'approved' && (
            <p>Thay đổi này đưa lịch về bản nháp và cần duyệt lại.</p>
          )}
        </>
      )}
      {action === 'approve' && (
        <p>Sau khi duyệt, bạn vẫn cần công bố để giáo viên và học viên thấy lịch.</p>
      )}
      {action === 'publish' && (
        <p>
          Hệ thống sẽ kiểm tra lại xung đột rồi đưa toàn bộ {sessions.length} buổi lên thời khóa
          biểu.
        </p>
      )}
      {action === 'discard' && (
        <p>Bản này sẽ chỉ còn trong lịch sử. Các buổi đã công bố được giữ nguyên.</p>
      )}
      <div className="rp-field">
        <label htmlFor="review-reason">Lý do nội bộ</label>
        <textarea id="review-reason" name="reason" required rows={3} maxLength={255} />
      </div>
    </CatalogDialog>
  );
}

function VersionHistory({
  cls,
  onChanged,
}: {
  cls: ClassOverviewRow;
  onChanged: (action: ReviewAction) => void;
}) {
  const load = useCallback(() => fetchScheduleVersions(cls.id), [cls.id]);
  const { data, error, reload } = useCatalog(load);
  const [selected, setSelected] = useState<number>();
  const [dialog, setDialog] = useState<DialogAction>();
  if (error)
    return (
      <p role="alert">
        {error}{' '}
        <button className="rp-btn rp-btn--outline" onClick={reload}>
          Thử lại
        </button>
      </p>
    );
  if (!data) return <p role="status">Đang tải phiên bản…</p>;
  const latest = data[0];
  if (!latest) return <p>Chưa có phiên bản lịch.</p>;
  const current = data.find((v) => v.version === selected) ?? latest;
  const { snapshot, status } = current;
  const approval =
    status === 'published' ? data.find((v) => v.version === current.version - 1) : undefined;
  const editable = current === latest && (status === 'draft' || status === 'approved');
  const next = status === 'draft' ? 'approve' : 'publish';
  return (
    <>
      <div className="rp-field">
        <label htmlFor="review-version">Lịch sử phiên bản</label>
        <select
          id="review-version"
          value={current.version}
          onChange={(e) => setSelected(Number(e.target.value))}
        >
          {data.map((v) => (
            <option key={v.version} value={v.version}>
              #{v.version} · {labels[v.status]} · {v.createdAt}
            </option>
          ))}
        </select>
      </div>
      <div className="sg-summary">
        <strong>
          {snapshot.wholeCourse ? `Cả khóa · ${snapshot.sessions.length} buổi` : 'Buổi lẻ'} ·{' '}
          {snapshot.location}
        </strong>
        <span>Giáo viên · {snapshot.teacherName}</span>
        {approval && (
          <span>
            Người duyệt · {approval.actorName} · {approval.createdAt}
          </span>
        )}
        <span>
          {labels[status]} · {current.actorName} · {current.createdAt}
        </span>
        <span>Lý do · {current.reason}</span>
      </div>
      {current !== latest ? (
        <div className="sc-toolbar">
          <span className="rp-muted">Đang xem bản cũ, chỉ đọc.</span>
          <button className="rp-btn rp-btn--outline" onClick={() => setSelected(undefined)}>
            Về bản mới nhất
          </button>
        </div>
      ) : (
        editable && (
          <div className="sc-toolbar">
            <span className="rp-muted">
              {status === 'draft'
                ? 'Kiểm tra từng buổi trước khi duyệt.'
                : 'Chưa hiển thị trên thời khóa biểu.'}
            </span>
            <div className="sc-actions">
              <button
                className="rp-btn rp-btn--outline"
                onClick={() => setDialog({ action: 'discard' })}
              >
                Bỏ bản nháp
              </button>
              <button
                className="rp-btn rp-btn--primary"
                onClick={() => setDialog({ action: next })}
              >
                {actions[next]}
              </button>
            </div>
          </div>
        )
      )}
      <div className="rp-table-wrap sg-sessions">
        <table className="rp-table">
          <thead>
            <tr>
              <th>Buổi học</th>
              <th>Ngày học</th>
              <th>Khung giờ</th>
              {editable && <th>Thao tác</th>}
            </tr>
          </thead>
          <tbody>
            {snapshot.sessions.map((s, i) => (
              <tr key={i}>
                <td>
                  {s.title}
                  {s.scheduleCode && (
                    <div>
                      <code>{s.scheduleCode}</code>
                    </div>
                  )}
                </td>
                <td>{describeDay(s.eventDate)}</td>
                <td>{s.timeSlot}</td>
                {editable && (
                  <td>
                    <button
                      className="rp-btn rp-btn--outline rp-btn--sm"
                      onClick={() => setDialog({ action: 'edit', index: i })}
                    >
                      Sửa buổi
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {dialog && (
        <ReviewDialog
          current={current}
          dialog={dialog}
          cls={cls}
          onCancel={() => setDialog(undefined)}
          onSave={async (body) => {
            await reviewSchedule(cls.id, body);
            setDialog(undefined);
            onChanged(body.action);
          }}
        />
      )}
    </>
  );
}

export function ScheduleReviewPanel({ classes, initialClassId, onPublished }: Props) {
  const { data, error, reload } = useCatalog(fetchScheduleReviews);
  const [classId, setClassId] = useState(initialClassId);
  const [notice, setNotice] = useState('');
  const review = data?.find((item) => item.classId === classId) ?? data?.[0];
  const cls = classes.find((item) => item.id === review?.classId);
  return (
    <section className="rp-card rp-stack sg-review">
      <div className="sc-toolbar">
        <h2>Duyệt và công bố lịch</h2>
        <button
          className="rp-btn rp-btn--outline rp-btn--sm"
          onClick={() => {
            setNotice('');
            reload();
          }}
        >
          Tải lại
        </button>
      </div>
      {notice && (
        <p className="rp-alert rp-alert--success" role="status">
          {notice}
        </p>
      )}
      {error ? (
        <p className="rp-alert rp-alert--error" role="alert">
          {error}
        </p>
      ) : !data ? (
        <p role="status">Đang tải danh sách lịch…</p>
      ) : !review ? (
        <p className="rp-muted">
          Chưa có bản nháp. Chọn Xếp từng buổi hoặc Tạo lịch tự động để bắt đầu.
        </p>
      ) : (
        <>
          <div className="rp-field">
            <label htmlFor="review-class">Lớp học</label>
            <select
              id="review-class"
              value={review.classId}
              onChange={(e) => {
                setClassId(Number(e.target.value));
                setNotice('');
              }}
            >
              {data.map((r) => (
                <option key={r.classId} value={r.classId}>
                  {r.classCode} · {labels[r.status]} · Phiên bản {r.version}
                </option>
              ))}
            </select>
          </div>
          {cls ? (
            <VersionHistory
              key={cls.id}
              cls={cls}
              onChanged={(action) => {
                setClassId(cls.id);
                setNotice(messages[action]);
                reload();
                if (action === 'publish') void onPublished();
              }}
            />
          ) : (
            <p role="alert">Lớp mới chưa có trong danh sách. Hãy tải lại trang.</p>
          )}
        </>
      )}
    </section>
  );
}
