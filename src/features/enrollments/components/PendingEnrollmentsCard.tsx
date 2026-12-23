import type { PendingEnrollmentRow } from '@/features/auth';

export interface PendingEnrollmentsCardProps {
  pendingEnrollments: PendingEnrollmentRow[];
  processingId: number | null;
  onDecision: (enrollmentId: number, decision: 'confirmed' | 'cancelled') => Promise<void>;
}

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

export function PendingEnrollmentsCard({
  pendingEnrollments,
  processingId,
  onDecision,
}: PendingEnrollmentsCardProps) {
  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Duyệt đơn ghi danh chờ xác nhận ({pendingEnrollments.length})</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Khi duyệt xác nhận, hệ thống chốt học phí theo giá báo lúc gửi đơn (hoặc giá ưu đãi hiện
            tại nếu dữ liệu cũ chưa có báo giá), tạo duy nhất 1 phiếu thu <code>unpaid</code> (hạn 7
            ngày) và mở quyền học/điểm danh cho học viên.
          </p>
        </div>
      </div>

      {pendingEnrollments.length === 0 ? (
        <div className="rp-empty-box">Hiện không có đơn ghi danh nào đang chờ duyệt.</div>
      ) : (
        <div className="rp-table-wrap">
          <table className="rp-table">
            <thead>
              <tr>
                <th>Mã đơn</th>
                <th>Học viên</th>
                <th>Lớp / Khóa học</th>
                <th>Học phí chốt</th>
                <th>Thời điểm gửi</th>
                <th>Xử lý</th>
              </tr>
            </thead>
            <tbody>
              {pendingEnrollments.map((enr) => {
                const fee = Number(enr.quotedFee ?? enr.promoFee);
                const busy = processingId !== null;
                return (
                  <tr key={enr.id}>
                    <td>
                      <code>GD-{String(enr.id).padStart(4, '0')}</code>
                    </td>
                    <td>
                      <strong>{enr.studentName}</strong>
                      <div className="rp-muted">
                        {enr.studentCode} • {enr.studentPhone}
                      </div>
                    </td>
                    <td>
                      <code>{enr.classCode}</code>
                      <div className="rp-muted">{enr.courseTitle}</div>
                    </td>
                    <td>
                      <strong>{formatMoney(fee)}</strong>
                      {enr.quotedFee !== null && (
                        <div className="rp-muted">Đã chốt lúc gửi đơn</div>
                      )}
                    </td>
                    <td>{enr.enrolledAt}</td>
                    <td>
                      <div className="rp-row-actions">
                        <button
                          type="button"
                          className="rp-btn rp-btn--primary rp-btn--sm"
                          disabled={busy}
                          onClick={() => void onDecision(enr.id, 'confirmed')}
                        >
                          {processingId === enr.id ? 'Đang xử lý...' : 'Duyệt & Tạo phiếu thu'}
                        </button>
                        <button
                          type="button"
                          className="rp-btn rp-btn--danger rp-btn--sm"
                          disabled={busy}
                          onClick={() => void onDecision(enr.id, 'cancelled')}
                        >
                          Hủy đơn
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
