import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  createClassTransfer,
  fetchClassTransferPreview,
  fetchClassTransfers,
  fetchEligibleTransferEnrollments,
} from '../services/classTransfersApi';
import type {
  ClassTransferPreview,
  ClassTransferRow,
  EligibleTransferEnrollment,
  TransferSettlementType,
} from '../types/classTransfers.types';

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

function formatSettlementLabel(type: TransferSettlementType): string {
  switch (type) {
    case 'additional_due':
      return 'Thu thêm chênh lệch';
    case 'credit_excess':
      return 'Còn dư sau cấn trừ';
    case 'even':
      return 'Cân bằng (0 đ)';
    case 'no_invoice':
      return 'Chưa phát sinh phiếu';
  }
}

function settlementBadgeClass(type: TransferSettlementType): string {
  switch (type) {
    case 'additional_due':
      return 'rp-badge rp-badge--warn';
    case 'credit_excess':
      return 'rp-badge rp-badge--info';
    case 'even':
      return 'rp-badge rp-badge--ok';
    case 'no_invoice':
      return 'rp-badge rp-badge--muted';
  }
}

export interface TransferClassOption {
  id: number;
  classCode: string;
  courseTitle: string;
  status: string;
  maxStudents?: number;
  studentCount: number;
}

export interface ClassTransferPanelProps {
  classes: TransferClassOption[];
  canAutoRequestRefund: boolean;
  onDataChanged?: () => void;
}

export function ClassTransferPanel({
  classes,
  canAutoRequestRefund,
  onDataChanged,
}: ClassTransferPanelProps) {
  const [eligible, setEligible] = useState<EligibleTransferEnrollment[]>([]);
  const [history, setHistory] = useState<ClassTransferRow[]>([]);
  const [reloadTick, setReloadTick] = useState(0);

  const [enrollmentId, setEnrollmentId] = useState('');
  const [targetClassId, setTargetClassId] = useState('');
  const [reason, setReason] = useState('');
  const [autoRequestExcessRefund, setAutoRequestExcessRefund] = useState(false);

  const [preview, setPreview] = useState<ClassTransferPreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchEligibleTransferEnrollments(), fetchClassTransfers()])
      .then(([enrRows, histRows]) => {
        if (cancelled) return;
        setEligible(enrRows);
        setHistory(histRows);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu chuyển lớp.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  const selectedEnrollment = eligible.find((e) => String(e.enrollmentId) === enrollmentId) ?? null;
  const openTargetClasses = classes.filter(
    (c) =>
      (c.status === 'open' || c.status === 'ongoing') &&
      (!selectedEnrollment || c.id !== selectedEnrollment.classId),
  );

  useEffect(() => {
    const eid = Number(enrollmentId);
    const tid = Number(targetClassId);
    if (!eid || !tid) {
      return;
    }
    let cancelled = false;
    fetchClassTransferPreview(eid, tid)
      .then((res) => {
        if (cancelled) return;
        setPreview(res);
        setPreviewLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setPreview(null);
        setPreviewLoading(false);
        setError(
          err instanceof HttpClientError
            ? err.message
            : 'Không thể xem trước chênh lệch chuyển lớp.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [enrollmentId, targetClassId]);

  const activePreview =
    enrollmentId &&
    targetClassId &&
    preview &&
    String(preview.enrollmentId) === enrollmentId &&
    String(preview.toClassId) === targetClassId
      ? preview
      : null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const eid = Number(enrollmentId);
    const tid = Number(targetClassId);
    if (!eid || !tid || !reason.trim()) {
      setError('Vui lòng chọn lượt ghi danh nguồn, lớp đích và nhập lý do chuyển lớp.');
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await createClassTransfer({
        enrollmentId: eid,
        targetClassId: tid,
        reason: reason.trim(),
        autoRequestExcessRefund: canAutoRequestRefund ? autoRequestExcessRefund : false,
      });
      setNotice(res.message ?? 'Đã chuyển lớp thành công.');
      setEnrollmentId('');
      setTargetClassId('');
      setReason('');
      setAutoRequestExcessRefund(false);
      setPreview(null);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể thực hiện chuyển lớp.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Chuyển lớp &amp; Xử lý chênh lệch học phí (TS05)</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Kiểm tra sĩ số &amp; trùng lịch lớp đích (LH04), cập nhật sĩ số hai bên, giữ nguyên lịch
            sử lớp cũ và cấn trừ học phí nội bộ theo <strong>Quy tắc 02 &amp; Quy tắc 06</strong>{' '}
            (không tính tiền cấn trừ thành doanh thu thu mới).
          </p>
        </div>
        <span className="rp-badge rp-badge--info">Đã chuyển: {history.length} lượt</span>
      </div>

      {error && (
        <p className="rp-alert rp-alert--error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="rp-alert rp-alert--success" role="status">
          {notice}
        </p>
      )}

      <div className="rp-two-col rp-two-col--weighted">
        <form className="rp-form" onSubmit={(e) => void handleSubmit(e)}>
          <div className="rp-field">
            <label htmlFor="ts05-enrollment">Lượt ghi danh nguồn (đang học / chờ duyệt) *</label>
            <select
              id="ts05-enrollment"
              value={enrollmentId}
              onChange={(e) => {
                setEnrollmentId(e.target.value);
                setTargetClassId('');
                setPreview(null);
                setError(null);
              }}
              required
            >
              <option value="">-- Chọn học viên &amp; lớp hiện tại --</option>
              {eligible.map((item) => (
                <option key={item.enrollmentId} value={item.enrollmentId}>
                  {item.studentCode} — {item.studentName} • {item.classCode} ({item.courseTitle} •{' '}
                  {item.enrollmentStatus === 'confirmed' ? 'Đã xác nhận' : 'Chờ duyệt'} • Đã đóng:{' '}
                  {formatMoney(item.amountPaid + item.priorCreditIn)})
                </option>
              ))}
            </select>
          </div>

          <div className="rp-field">
            <label htmlFor="ts05-target-class">Lớp học đích (đang mở / đang học) *</label>
            <select
              id="ts05-target-class"
              value={targetClassId}
              disabled={!enrollmentId}
              onChange={(e) => {
                setTargetClassId(e.target.value);
                setPreviewLoading(Boolean(e.target.value));
                setError(null);
              }}
              required
            >
              <option value="">-- Chọn lớp đích --</option>
              {openTargetClasses.map((cl) => (
                <option key={cl.id} value={cl.id}>
                  {cl.classCode} — {cl.courseTitle} ({cl.studentCount}/{cl.maxStudents ?? 20} HV)
                </option>
              ))}
            </select>
          </div>

          <div className="rp-field">
            <label htmlFor="ts05-reason">Lý do chuyển lớp *</label>
            <input
              id="ts05-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="VD: Đổi ca học sang tối 3-5-7 theo lịch làm việc mới"
              maxLength={500}
              required
            />
          </div>

          {canAutoRequestRefund && activePreview && activePreview.excessCredit > 0 && (
            <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <input
                type="checkbox"
                checked={autoRequestExcessRefund}
                onChange={(e) => setAutoRequestExcessRefund(e.target.checked)}
              />
              <span>
                Tự động lập đề nghị hoàn khoản dư{' '}
                <strong>{formatMoney(activePreview.excessCredit)}</strong> gửi Admin phê duyệt
                (Maker-Checker)
              </span>
            </label>
          )}

          <button
            type="submit"
            className="rp-btn rp-btn--primary"
            disabled={
              submitting ||
              !enrollmentId ||
              !targetClassId ||
              Boolean(activePreview && !activePreview.canTransfer)
            }
          >
            {submitting ? 'Đang chuyển lớp...' : 'Xác nhận chuyển lớp'}
          </button>
        </form>

        <div className="rp-stack">
          {previewLoading && !activePreview ? (
            <div className="rp-empty-box">Đang tính toán chênh lệch học phí &amp; sĩ số...</div>
          ) : activePreview ? (
            <div className="rp-card rp-stack" style={{ marginBottom: 0 }}>
              <div className="rp-card__head" style={{ marginBottom: 0 }}>
                <h3>
                  Xem trước: {activePreview.fromClassCode} → {activePreview.toClassCode}
                </h3>
                <span className={settlementBadgeClass(activePreview.settlementType)}>
                  {formatSettlementLabel(activePreview.settlementType)}
                </span>
              </div>

              {!activePreview.canTransfer && activePreview.blockReason && (
                <p className="rp-alert rp-alert--error" style={{ margin: 0 }}>
                  {activePreview.blockReason}
                </p>
              )}

              <div className="rp-table-wrap">
                <table className="rp-table">
                  <tbody>
                    <tr>
                      <td>Sĩ số lớp đích</td>
                      <td>
                        <strong>
                          {activePreview.targetOccupiedSeats}/{activePreview.targetMaxStudents}
                        </strong>{' '}
                        (còn {activePreview.targetSeatsRemaining} chỗ)
                      </td>
                    </tr>
                    <tr>
                      <td>Học phí lớp nguồn → lớp đích</td>
                      <td>
                        {formatMoney(activePreview.fromFee)} →{' '}
                        <strong>{formatMoney(activePreview.toFee)}</strong> (chênh lệch:{' '}
                        {activePreview.feeDelta >= 0 ? '+' : ''}
                        {formatMoney(activePreview.feeDelta)})
                      </td>
                    </tr>
                    <tr>
                      <td>Số tiền đã đóng có thể cấn trừ</td>
                      <td>
                        <strong>{formatMoney(activePreview.transferableCredit)}</strong>
                      </td>
                    </tr>
                    <tr>
                      <td>Cấn trừ nội bộ sang lớp mới</td>
                      <td>
                        <strong>{formatMoney(activePreview.creditApplied)}</strong>{' '}
                        <span className="rp-muted">(không tính doanh thu mới)</span>
                      </td>
                    </tr>
                    <tr>
                      <td>Phải thu bổ sung ở lớp đích</td>
                      <td>
                        <strong>{formatMoney(activePreview.additionalDue)}</strong>
                      </td>
                    </tr>
                    <tr>
                      <td>Chênh lệch dư sau cấn trừ</td>
                      <td>
                        <strong>{formatMoney(activePreview.excessCredit)}</strong>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div className="rp-empty-box">
              Chọn lượt ghi danh nguồn và lớp đích để xem trước sĩ số còn trống, mức cấn trừ nội bộ
              và khoản chênh lệch học phí trước khi xác nhận.
            </div>
          )}
        </div>
      </div>

      {history.length === 0 ? (
        <div className="rp-empty-box">Chưa có lịch sử chuyển lớp nào.</div>
      ) : (
        <div className="rp-table-wrap">
          <table className="rp-table">
            <thead>
              <tr>
                <th>Học viên</th>
                <th>Chuyển lớp</th>
                <th>Học phí cũ → mới</th>
                <th>Cấn trừ nội bộ</th>
                <th>Thu thêm / Dư hoàn</th>
                <th>Phiếu lớp mới</th>
                <th>Lý do &amp; Thời điểm</th>
              </tr>
            </thead>
            <tbody>
              {history.map((row) => (
                <tr key={row.id}>
                  <td>
                    <code>{row.studentCode}</code>
                    <div>
                      <strong>{row.studentName}</strong>
                    </div>
                  </td>
                  <td>
                    <code>{row.fromClassCode}</code> → <code>{row.toClassCode}</code>
                    <div className="rp-muted">
                      {row.fromCourseCode} → {row.toCourseCode}
                    </div>
                  </td>
                  <td>
                    {formatMoney(row.fromFee)} → <strong>{formatMoney(row.toFee)}</strong>
                  </td>
                  <td>
                    <strong>{formatMoney(row.creditApplied)}</strong>
                  </td>
                  <td>
                    <span className={settlementBadgeClass(row.settlementType)}>
                      {formatSettlementLabel(row.settlementType)}
                    </span>
                    {row.additionalDue > 0 && <div>Thu thêm: {formatMoney(row.additionalDue)}</div>}
                    {row.excessCredit > 0 && <div>Dư: {formatMoney(row.excessCredit)}</div>}
                  </td>
                  <td>
                    {row.targetInvoiceCode ? (
                      <code>{row.targetInvoiceCode}</code>
                    ) : (
                      <span className="rp-muted">—</span>
                    )}
                  </td>
                  <td>
                    <div>{row.reason}</div>
                    <span className="rp-muted">
                      {row.transferredByName || 'Hệ thống'} • {row.createdAt}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
