import { useState } from 'react';
import type { ExamRegistrationRow, ExamScheduleRow, OpenClassCatalogRow } from '@/features/auth';

export interface StudentRegisterViewProps {
  openClasses: OpenClassCatalogRow[];
  examSchedules: ExamScheduleRow[];
  examRegistrations: ExamRegistrationRow[];
  isSubmitting: boolean;
  onEnrollClass: (classId: number) => Promise<void>;
  onRegisterExam: (scheduleId: number, note?: string) => Promise<void>;
}

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

function formatEnrollmentBadge(status: string | null): { label: string; cls: string } | null {
  switch (status) {
    case 'confirmed':
      return { label: 'Đã xác nhận', cls: 'rp-status--ok' };
    case 'pending':
      return { label: 'Chờ duyệt', cls: 'rp-status--warn' };
    case 'reserved':
      return { label: 'Đang bảo lưu', cls: 'rp-status--info' };
    case 'transferred':
      return { label: 'Đã chuyển lớp', cls: 'rp-status--info' };
    case 'cancelled':
      return { label: 'Đã hủy (đăng ký lại)', cls: 'rp-status--danger' };
    default:
      return null;
  }
}

export function StudentRegisterView({
  openClasses,
  examSchedules,
  examRegistrations,
  isSubmitting,
  onEnrollClass,
  onRegisterExam,
}: StudentRegisterViewProps) {
  const [examNote, setExamNote] = useState('');

  return (
    <div className="rp-stack">
      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Đăng ký lớp học đang mở</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              Đơn đăng ký mới giữ chỗ ở trạng thái <strong>Chờ duyệt</strong> và chốt mức học phí ưu
              đãi tại thời điểm gửi đơn. Lịch học &amp; điểm danh sẽ mở sau khi Giáo vụ xác nhận.
            </p>
          </div>
          <span className="rp-tag">{openClasses.length} lớp</span>
        </div>

        {openClasses.length === 0 ? (
          <div className="rp-empty-box">Hiện chưa có lớp học nào đang mở đăng ký.</div>
        ) : (
          <div className="rp-three-col">
            {openClasses.map((cls) => {
              const statusBadge = formatEnrollmentBadge(cls.myEnrollmentStatus);
              return (
                <div key={cls.id} className="rp-course-card">
                  <div className="rp-stack" style={{ gap: '0.45rem' }}>
                    <div className="rp-course-card__head">
                      <code>{cls.classCode}</code>
                      {statusBadge ? (
                        <span className={`rp-status ${statusBadge.cls}`}>{statusBadge.label}</span>
                      ) : (
                        <span
                          className={`rp-status ${cls.seatsRemaining > 0 ? 'rp-status--ok' : 'rp-status--danger'}`}
                        >
                          {cls.seatsRemaining > 0 ? `Còn ${cls.seatsRemaining} chỗ` : 'Hết chỗ'}
                        </span>
                      )}
                    </div>
                    <h3>{cls.courseTitle}</h3>
                    <p className="rp-muted">
                      GV: {cls.teacherName ?? 'Đang cập nhật'}
                      {cls.teacherSpecialization ? ` (${cls.teacherSpecialization})` : ''} •{' '}
                      {cls.room}
                    </p>
                    <p className="rp-muted">
                      Khai giảng: <strong>{cls.startDate}</strong> • Sĩ số: {cls.studentCount}/
                      {cls.maxStudents}
                    </p>
                  </div>

                  <div className="rp-course-card__foot">
                    <div>
                      <span className="rp-price-promo">{formatMoney(cls.promoFee)}</span>
                      {cls.discountPercent > 0 && (
                        <span className="rp-price-orig">{formatMoney(cls.originalFee)}</span>
                      )}
                    </div>
                    <button
                      type="button"
                      className="rp-btn rp-btn--primary rp-btn--sm"
                      disabled={isSubmitting || !cls.canEnroll}
                      onClick={() => void onEnrollClass(cls.id)}
                    >
                      {cls.myEnrollmentStatus === 'confirmed'
                        ? 'Đang theo học'
                        : cls.myEnrollmentStatus === 'pending'
                          ? 'Đã giữ chỗ'
                          : cls.myEnrollmentStatus === 'cancelled'
                            ? 'Đăng ký lại'
                            : cls.seatsRemaining <= 0
                              ? 'Đã đủ sĩ số'
                              : 'Đăng ký lớp'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Đăng ký kỳ thi đánh giá năng lực</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              Hỗ trợ đăng ký các kỳ thi đang mở hoặc sắp đóng hạn (<code>closing_soon</code>). Mỗi
              học viên gửi tối đa 1 đơn cho mỗi kỳ thi.
            </p>
          </div>
          <span className="rp-tag">{examSchedules.length} kỳ thi</span>
        </div>

        <div className="rp-field" style={{ maxWidth: '460px' }}>
          <label htmlFor="st-exam-note">Ghi chú kèm đơn đăng ký thi (tùy chọn)</label>
          <input
            id="st-exam-note"
            value={examNote}
            maxLength={500}
            placeholder="Ví dụ: Mong muốn xếp ca thi buổi sáng nếu có..."
            onChange={(e) => setExamNote(e.target.value)}
          />
        </div>

        {examSchedules.length === 0 ? (
          <div className="rp-empty-box">Hiện chưa có kỳ thi sắp tới nào mở đăng ký.</div>
        ) : (
          <div className="rp-two-col">
            {examSchedules.map((ex) => (
              <div key={ex.id} className="rp-course-card">
                <div className="rp-stack" style={{ gap: '0.4rem' }}>
                  <div className="rp-course-card__head">
                    <code>{ex.scheduleCode}</code>
                    {ex.alreadyRegistered ? (
                      <span className="rp-status rp-status--info">Đã gửi đăng ký</span>
                    ) : (
                      <span
                        className={`rp-status ${ex.registrationStatus === 'closing_soon' ? 'rp-status--warn' : 'rp-status--ok'}`}
                      >
                        {ex.registrationStatus === 'closing_soon' ? 'Sắp đóng hạn' : 'Đang mở'}
                      </span>
                    )}
                  </div>
                  <h3>{ex.title}</h3>
                  <p className="rp-muted">
                    Ngày thi: <strong>{ex.eventDate}</strong> • {ex.timeSlot}
                  </p>
                  <p className="rp-muted">Địa điểm: {ex.location}</p>
                  <p className="rp-muted">{ex.summary}</p>
                </div>

                <div className="rp-course-card__foot">
                  <span className="rp-muted">
                    Trạng thái: {ex.alreadyRegistered ? 'Chờ liên hệ' : 'Sẵn sàng'}
                  </span>
                  <button
                    type="button"
                    className={
                      ex.alreadyRegistered
                        ? 'rp-btn rp-btn--outline rp-btn--sm'
                        : 'rp-btn rp-btn--primary rp-btn--sm'
                    }
                    disabled={isSubmitting || ex.alreadyRegistered}
                    onClick={() => void onRegisterExam(ex.id, examNote)}
                  >
                    {ex.alreadyRegistered ? 'Đã gửi đăng ký' : 'Đăng ký thi'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {examRegistrations.length > 0 && (
          <div style={{ paddingTop: '0.75rem', borderTop: '1px solid #d5e0f0' }}>
            <h3 style={{ marginBottom: '0.6rem' }}>
              Đơn đăng ký thi đã gửi ({examRegistrations.length})
            </h3>
            <div className="rp-list-card">
              {examRegistrations.map((reg) => (
                <div key={reg.id} className="rp-list-row">
                  <div className="rp-list-row__main">
                    <div className="rp-list-row__title">
                      <code>{reg.scheduleCode}</code>
                      <span>{reg.title}</span>
                    </div>
                    <span className="rp-muted">
                      {reg.eventDate} • {reg.timeSlot} • {reg.location}
                    </span>
                  </div>
                  <span className="rp-status rp-status--info">Đã gửi đăng ký</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
