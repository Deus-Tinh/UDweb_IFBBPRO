import {
  ArrowRight,
  CalendarCheck,
  CheckSquare,
  GraduationCap,
  Sparkle,
} from '@phosphor-icons/react';
import { formatMissingFieldLabels } from '@/features/auth';
import type { ClassOverviewRow, TeacherClassDetailData, UserProfileData } from '@/features/auth';

export interface TeacherOverviewViewProps {
  teacherName: string;
  isAdmin: boolean;
  isStaff: boolean;
  classes: ClassOverviewRow[];
  selectedDetail: TeacherClassDetailData | null;
  profile: UserProfileData | null;
  onNavigate: (section: string) => void;
}

export function TeacherOverviewView({
  teacherName,
  isAdmin,
  isStaff,
  classes,
  selectedDetail,
  profile,
  onNavigate,
}: TeacherOverviewViewProps) {
  const totalStudents = classes.reduce((sum, cls) => sum + (cls.studentCount ?? 0), 0);
  const schedules = selectedDetail?.schedules ?? [];
  const openCheckinCount = schedules.filter((s) => s.effectiveCheckinOpen).length;
  const ungradedCount = (selectedDetail?.students ?? []).filter(
    (s) => s.finalScore === null,
  ).length;

  const missingLabels = profile ? formatMissingFieldLabels(profile.missingFields) : [];
  const todos: Array<{
    key: string;
    title: string;
    desc: string;
    target: string;
    tone: 'warn' | 'info' | 'ok';
  }> = [];

  if (!isAdmin && !isStaff && profile && profile.completionPercent < 100) {
    todos.push({
      key: 'complete-profile',
      title: 'Hoàn thiện hồ sơ giảng viên',
      desc: `Còn thiếu: ${missingLabels.join(', ')} (${profile.completionPercent}% hoàn tất).`,
      target: 'profile',
      tone: 'warn',
    });
  }
  if (ungradedCount > 0 && selectedDetail) {
    todos.push({
      key: 'pending-grades',
      title: isStaff ? 'Theo dõi bảng điểm cuối kỳ' : 'Cập nhật điểm cuối kỳ',
      desc: `Lớp ${selectedDetail.classInfo.classCode} còn ${ungradedCount} học viên chưa có điểm cuối kỳ.`,
      target: 'grades',
      tone: 'info',
    });
  }
  if (openCheckinCount > 0 && selectedDetail) {
    todos.push({
      key: 'active-checkin',
      title: `${openCheckinCount} buổi đang mở cổng Check-in`,
      desc: `Lớp ${selectedDetail.classInfo.classCode} đang tiếp nhận học viên tự điểm danh.`,
      target: 'schedules',
      tone: 'ok',
    });
  }
  if (todos.length === 0) {
    todos.push({
      key: 'all-ready',
      title: 'Công tác giảng dạy đã cập nhật',
      desc: 'Chọn lớp phụ trách hoặc mở mục Lịch dạy & Check-in để kiểm tra các buổi tới.',
      target: 'classes',
      tone: 'ok',
    });
  }

  return (
    <div className="rp-stack">
      <div className="rp-card rp-hero">
        <div className="rp-hero__intro">
          <span className="rp-tag">
            <Sparkle size={14} weight="bold" aria-hidden="true" />
            <span>
              {isAdmin
                ? 'Admin — Quản lý giảng dạy'
                : isStaff
                  ? 'Giáo vụ — Chỉ xem giảng dạy'
                  : 'Tổng quan giảng viên'}
            </span>
          </span>
          <h1>Xin chào, {teacherName}</h1>
          <p className="rp-muted" style={{ maxWidth: '58ch', lineHeight: 1.55 }}>
            {isStaff
              ? 'Theo dõi lịch dạy, tình hình điểm danh và bảng điểm tất cả các lớp trong trung tâm ở chế độ Chỉ xem.'
              : 'Theo dõi lớp được phân công, mở cổng điểm danh theo khung giờ, chấm chuyên cần và nhập điểm nhanh gọn.'}
          </p>
          <div className="rp-hero__actions">
            <button
              type="button"
              className="rp-btn rp-btn--primary"
              onClick={() => onNavigate('attendance')}
            >
              <CheckSquare size={15} weight="bold" aria-hidden="true" />
              <span>{isStaff ? 'Xem điểm danh' : 'Điểm danh lớp'}</span>
            </button>
            <button
              type="button"
              className="rp-btn rp-btn--outline"
              onClick={() => onNavigate('grades')}
            >
              <GraduationCap size={15} weight="bold" aria-hidden="true" />
              <span>{isStaff ? 'Xem bảng điểm' : 'Nhập điểm lớp'}</span>
            </button>
          </div>
        </div>

        <div className="rp-kpi-grid">
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Lớp phụ trách</span>
            <strong className="rp-kpi-tile__value">{classes.length}</strong>
            <span className="rp-kpi-tile__sub">Trong phạm vi hiển thị</span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Tổng học viên</span>
            <strong className="rp-kpi-tile__value">{totalStudents}</strong>
            <span className="rp-kpi-tile__sub">Gồm cả đơn giữ chỗ</span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Buổi dạy</span>
            <strong className="rp-kpi-tile__value">{schedules.length}</strong>
            <span className="rp-kpi-tile__sub">
              {selectedDetail ? `Lớp ${selectedDetail.classInfo.classCode}` : 'Chưa chọn lớp'}
            </span>
          </div>
          <div className="rp-kpi-tile">
            <span className="rp-kpi-tile__label">Cổng Check-in</span>
            <strong className="rp-kpi-tile__value rp-kpi-tile__value--accent">
              {openCheckinCount}
            </strong>
            <span className="rp-kpi-tile__sub">Đang mở trực tuyến</span>
          </div>
        </div>
      </div>

      <div className="rp-overview-grid">
        <div className="rp-card">
          <div className="rp-card__head">
            <div>
              <h2>Lịch dạy sắp tới</h2>
              <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                Các buổi học thuộc lớp bạn đang chọn để theo dõi và điều phối điểm danh.
              </p>
            </div>
            {selectedDetail && (
              <span className="rp-tag">Lớp {selectedDetail.classInfo.classCode}</span>
            )}
          </div>

          {schedules.length === 0 ? (
            <div className="rp-empty-box">
              <CalendarCheck size={28} weight="duotone" aria-hidden="true" />
              <span>Chưa có buổi học nào cho lớp đang chọn.</span>
            </div>
          ) : (
            <div className="rp-list-card">
              {schedules.slice(0, 6).map((sch) => (
                <div key={sch.id} className="rp-list-row">
                  <div className="rp-list-row__main">
                    <div className="rp-list-row__title">
                      <code>{sch.scheduleCode}</code>
                      <span>{sch.title}</span>
                    </div>
                    <span className="rp-muted">
                      {sch.eventDate} • {sch.timeSlot} • {sch.location}
                    </span>
                  </div>
                  <span
                    className={`rp-status ${sch.effectiveCheckinOpen ? 'rp-status--ok' : 'rp-status--warn'}`}
                  >
                    {sch.effectiveCheckinOpen ? 'Đang mở Check-in' : 'Đã lên lịch'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rp-card rp-stack">
          <div className="rp-card__head" style={{ marginBottom: 0 }}>
            <div>
              <h2>Bảng điều khiển nhanh</h2>
              <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                Xem trạng thái và thao tác chính ở cùng một khu vực.
              </p>
            </div>
            <span className="rp-tag">Tổng quan</span>
          </div>

          <div
            className="rp-list-card"
            style={{ borderTop: '1px solid #d5e0f0', paddingTop: '0.9rem' }}
          >
            <div className="rp-card__head" style={{ marginBottom: '0.25rem' }}>
              <div>
                <h3>Việc cần làm</h3>
                <p className="rp-muted">Các bước nên xử lý trước.</p>
              </div>
              <span className="rp-nav-badge">{todos.length} mục</span>
            </div>

            {todos.map((todo) => (
              <button
                key={todo.key}
                type="button"
                className={`rp-todo-btn${todo.tone === 'warn' ? ' rp-todo-btn--warn' : todo.tone === 'ok' ? ' rp-todo-btn--ok' : ''}`}
                onClick={() => onNavigate(todo.target)}
              >
                <div>
                  <strong>{todo.title}</strong>
                  <span>{todo.desc}</span>
                </div>
                <ArrowRight size={16} weight="bold" aria-hidden="true" />
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
