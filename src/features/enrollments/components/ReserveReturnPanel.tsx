import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import { fetchEligibleTransferEnrollments } from '../services/classTransfersApi';
import {
  createReserve,
  fetchReserveReturnPreview,
  fetchReserves,
  returnFromReserve,
} from '../services/reservesApi';
import type { EligibleTransferEnrollment } from '../types/classTransfers.types';
import type {
  EnrollmentReserveRow,
  ReserveReturnPreview,
  ReserveStatus,
  ReserveSummary,
} from '../types/reserves.types';
import type { TransferClassOption } from './ClassTransferPanel';

function formatMoney(value: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
}

function statusLabel(status: ReserveStatus): string {
  switch (status) {
    case 'active':
      return 'Đang bảo lưu';
    case 'returned':
      return 'Đã quay lại học';
    case 'expired':
      return 'Hết hạn bảo lưu';
    case 'cancelled':
      return 'Đã hủy';
  }
}

function statusBadge(status: ReserveStatus): string {
  switch (status) {
    case 'active':
      return 'rp-badge rp-badge--warn';
    case 'returned':
      return 'rp-badge rp-badge--ok';
    case 'expired':
      return 'rp-badge rp-badge--danger';
    case 'cancelled':
      return 'rp-badge rp-badge--muted';
  }
}

export interface ReserveReturnPanelProps {
  classes: TransferClassOption[];
  onDataChanged?: () => void;
}

export function ReserveReturnPanel({ classes, onDataChanged }: ReserveReturnPanelProps) {
  const [reserves, setReserves] = useState<EnrollmentReserveRow[]>([]);
  const [summary, setSummary] = useState<ReserveSummary>({
    total: 0,
    active: 0,
    expired: 0,
    returned: 0,
    cancelled: 0,
  });
  const [eligible, setEligible] = useState<EligibleTransferEnrollment[]>([]);
  const [filterStatus, setFilterStatus] = useState('');
  const [reloadTick, setReloadTick] = useState(0);

  const [reserveEnrollmentId, setReserveEnrollmentId] = useState('');
  const [expiresAt, setExpiresAt] = useState('');
  const [reason, setReason] = useState('');
  const [creating, setCreating] = useState(false);

  const [selectedReserve, setSelectedReserve] = useState<EnrollmentReserveRow | null>(null);
  const [targetClassId, setTargetClassId] = useState('');
  const [returnNote, setReturnNote] = useState('');
  const [preview, setPreview] = useState<ReserveReturnPreview | null>(null);
  const [returning, setReturning] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchReserves(filterStatus || undefined), fetchEligibleTransferEnrollments()])
      .then(([resList, enrList]) => {
        if (cancelled) return;
        setReserves(resList.items);
        setSummary(resList.summary);
        setEligible(enrList.filter((e) => e.enrollmentStatus === 'confirmed'));
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof HttpClientError ? err.message : 'Không tải được dữ liệu bảo lưu.');
      });
    return () => {
      cancelled = true;
    };
  }, [filterStatus, reloadTick]);

  useEffect(() => {
    if (!selectedReserve || !targetClassId) return;
    let cancelled = false;
    fetchReserveReturnPreview(selectedReserve.id, Number(targetClassId))
      .then((res) => {
        if (!cancelled) setPreview(res);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setPreview(null);
          setError(
            err instanceof HttpClientError
              ? err.message
              : 'Không xem trước được thông tin quay lại học.',
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedReserve, targetClassId]);

  const activePreview =
    selectedReserve &&
    targetClassId &&
    preview &&
    preview.reserveId === selectedReserve.id &&
    String(preview.targetClassId) === targetClassId
      ? preview
      : null;

  const openTargetClasses = classes.filter(
    (c) =>
      (c.status === 'open' || c.status === 'ongoing') &&
      (!selectedReserve || c.id !== selectedReserve.sourceClassId),
  );

  const handleCreateReserve = async (e: FormEvent) => {
    e.preventDefault();
    const eid = Number(reserveEnrollmentId);
    if (!eid || !reason.trim()) {
      setError('Vui lòng chọn lượt học đang xác nhận và nhập lý do bảo lưu.');
      return;
    }
    setCreating(true);
    setError(null);
    setNotice(null);
    try {
      const res = await createReserve({
        enrollmentId: eid,
        expiresAt: expiresAt || undefined,
        reason: reason.trim(),
      });
      setNotice(res.message ?? 'Đã tạo hồ sơ bảo lưu.');
      setReserveEnrollmentId('');
      setExpiresAt('');
      setReason('');
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể tạo hồ sơ bảo lưu.');
    } finally {
      setCreating(false);
    }
  };

  const handleConfirmReturn = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedReserve || !targetClassId) {
      setError('Vui lòng chọn lớp đích để tiếp nhận học viên quay lại.');
      return;
    }
    setReturning(true);
    setError(null);
    setNotice(null);
    try {
      const res = await returnFromReserve(selectedReserve.id, {
        targetClassId: Number(targetClassId),
        note: returnNote.trim() || undefined,
      });
      setNotice(res.message ?? 'Đã tiếp nhận học viên quay lại sau bảo lưu.');
      setSelectedReserve(null);
      setTargetClassId('');
      setReturnNote('');
      setPreview(null);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không thể tiếp nhận học lại sau bảo lưu.',
      );
    } finally {
      setReturning(false);
    }
  };

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Bảo lưu &amp; Quay lại sau bảo lưu (TS07 / T16)</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Quản lý bảo lưu độc lập theo từng lượt học (không ảnh hưởng các khóa học khác đang học
            song song). Khi quay lại, kiểm tra hạn bảo lưu, sĩ số, lịch học (LH04) và{' '}
            <strong>chỉ chuyển số dư bảo lưu đúng một lần</strong> (Quy tắc 05).
          </p>
        </div>
        <div className="rp-actions">
          <span className="rp-badge rp-badge--warn">Đang bảo lưu: {summary.active}</span>
          <span className="rp-badge rp-badge--danger">Hết hạn: {summary.expired}</span>
          <span className="rp-badge rp-badge--ok">Đã quay lại: {summary.returned}</span>
        </div>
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
        <form className="rp-form" onSubmit={(e) => void handleCreateReserve(e)}>
          <div className="rp-field">
            <label htmlFor="ts07-enr">Lượt học đang xác nhận cần bảo lưu *</label>
            <select
              id="ts07-enr"
              value={reserveEnrollmentId}
              onChange={(e) => setReserveEnrollmentId(e.target.value)}
              required
            >
              <option value="">-- Chọn học viên &amp; lớp đang học --</option>
              {eligible.map((item) => (
                <option key={item.enrollmentId} value={item.enrollmentId}>
                  {item.studentCode} — {item.studentName} • {item.classCode} ({item.courseTitle} •
                  Đã đóng: {formatMoney(item.amountPaid + item.priorCreditIn)})
                </option>
              ))}
            </select>
          </div>
          <div className="rp-form-grid">
            <div className="rp-field">
              <label htmlFor="ts07-exp">Hạn bảo lưu (mặc định +180 ngày)</label>
              <input
                id="ts07-exp"
                type="date"
                value={expiresAt}
                onChange={(e) => setExpiresAt(e.target.value)}
              />
            </div>
            <div className="rp-field">
              <label htmlFor="ts07-reason">Lý do bảo lưu *</label>
              <input
                id="ts07-reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="VD: Công tác dài hạn 3 tháng"
                maxLength={500}
                required
              />
            </div>
          </div>
          <button type="submit" className="rp-btn rp-btn--primary" disabled={creating}>
            {creating ? 'Đang ghi nhận...' : 'Ghi nhận bảo lưu'}
          </button>
        </form>

        <div className="rp-stack">
          {selectedReserve ? (
            <form
              className="rp-card rp-stack"
              style={{ marginBottom: 0, borderColor: 'var(--rp-accent, #2563eb)' }}
              onSubmit={(e) => void handleConfirmReturn(e)}
            >
              <div className="rp-card__head" style={{ marginBottom: 0 }}>
                <div>
                  <h3>
                    Nhận học lại: {selectedReserve.studentCode} — {selectedReserve.studentName}
                  </h3>
                  <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                    Lớp cũ: <code>{selectedReserve.sourceClassCode}</code> • Hạn bảo lưu:{' '}
                    <strong>{selectedReserve.expiresAt}</strong> • Số dư bảo lưu:{' '}
                    <strong>{formatMoney(selectedReserve.preservedBalance)}</strong>
                  </p>
                </div>
                <button
                  type="button"
                  className="rp-btn"
                  onClick={() => {
                    setSelectedReserve(null);
                    setTargetClassId('');
                    setPreview(null);
                  }}
                >
                  Đóng
                </button>
              </div>

              <div className="rp-field">
                <label htmlFor="ts07-target-class">Chọn lớp học mới *</label>
                <select
                  id="ts07-target-class"
                  value={targetClassId}
                  onChange={(e) => {
                    setTargetClassId(e.target.value);
                    setPreview(null);
                    setError(null);
                  }}
                  required
                >
                  <option value="">-- Chọn lớp đang mở --</option>
                  {openTargetClasses.map((cl) => (
                    <option key={cl.id} value={cl.id}>
                      {cl.classCode} — {cl.courseTitle} ({cl.studentCount}/{cl.maxStudents ?? 20}{' '}
                      HV)
                    </option>
                  ))}
                </select>
              </div>

              {activePreview && (
                <>
                  {!activePreview.canReturn && activePreview.blockReason && (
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
                          <td>Học phí lớp đích</td>
                          <td>{formatMoney(activePreview.targetFee)}</td>
                        </tr>
                        <tr>
                          <td>Cấn trừ số dư bảo lưu (1 lần)</td>
                          <td>
                            <strong>{formatMoney(activePreview.creditApplied)}</strong>
                          </td>
                        </tr>
                        <tr>
                          <td>Phải thu thêm sau cấn trừ</td>
                          <td>
                            <strong>{formatMoney(activePreview.additionalDue)}</strong>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </>
              )}

              <div className="rp-field">
                <label htmlFor="ts07-return-note">Ghi chú nhận học lại</label>
                <input
                  id="ts07-return-note"
                  value={returnNote}
                  onChange={(e) => setReturnNote(e.target.value)}
                  placeholder="VD: Đã xác nhận lịch học mới phù hợp"
                  maxLength={500}
                />
              </div>

              <button
                type="submit"
                className="rp-btn rp-btn--primary"
                disabled={
                  returning || !targetClassId || Boolean(activePreview && !activePreview.canReturn)
                }
              >
                {returning ? 'Đang xếp lớp...' : 'Xác nhận quay lại học'}
              </button>
            </form>
          ) : (
            <div className="rp-empty-box">
              Chọn <strong>Quay lại học</strong> ở một hồ sơ đang bảo lưu còn hạn bên dưới để kiểm
              tra sĩ số, xung đột lịch (LH04) và cấn trừ số dư bảo lưu đúng một lần.
            </div>
          )}
        </div>
      </div>

      <div className="rp-field" style={{ maxWidth: '18rem' }}>
        <label htmlFor="ts07-filter">Lọc trạng thái bảo lưu</label>
        <select
          id="ts07-filter"
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
        >
          <option value="">Tất cả</option>
          <option value="active">Đang bảo lưu (còn hạn)</option>
          <option value="expired">Đã hết hạn</option>
          <option value="returned">Đã quay lại học</option>
        </select>
      </div>

      {reserves.length === 0 ? (
        <div className="rp-empty-box">Chưa có hồ sơ bảo lưu nào.</div>
      ) : (
        <div className="rp-table-wrap">
          <table className="rp-table">
            <thead>
              <tr>
                <th>Học viên</th>
                <th>Lớp bảo lưu</th>
                <th>Hạn bảo lưu</th>
                <th>Số dư bảo lưu</th>
                <th>Trạng thái</th>
                <th>Lớp quay lại &amp; Cấn trừ</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {reserves.map((row) => (
                <tr key={row.id}>
                  <td>
                    <code>{row.studentCode}</code>
                    <div>
                      <strong>{row.studentName}</strong>
                    </div>
                  </td>
                  <td>
                    <code>{row.sourceClassCode}</code>
                    <div className="rp-muted">{row.sourceCourseTitle}</div>
                  </td>
                  <td>
                    <strong>{row.expiresAt}</strong>
                    <div className="rp-muted">
                      {row.effectiveStatus === 'active'
                        ? `Còn ${row.daysRemaining} ngày`
                        : row.effectiveStatus === 'expired'
                          ? 'Quá hạn'
                          : '—'}
                    </div>
                  </td>
                  <td>
                    <strong>{formatMoney(row.preservedBalance)}</strong>
                    <div className="rp-muted">
                      {row.creditConsumed ? 'Đã chuyển (1 lần)' : 'Chưa sử dụng'}
                    </div>
                  </td>
                  <td>
                    <span className={statusBadge(row.effectiveStatus)}>
                      {statusLabel(row.effectiveStatus)}
                    </span>
                  </td>
                  <td>
                    {row.returnedClassCode ? (
                      <div>
                        <code>{row.returnedClassCode}</code>
                        <div className="rp-muted">
                          Cấn trừ: {formatMoney(row.creditAppliedAmount)} • Thu thêm:{' '}
                          {formatMoney(row.additionalDue)}
                        </div>
                        {row.returnedInvoiceCode && (
                          <div className="rp-muted">Phiếu: {row.returnedInvoiceCode}</div>
                        )}
                      </div>
                    ) : (
                      <span className="rp-muted">—</span>
                    )}
                  </td>
                  <td>
                    {row.canReturn ? (
                      <button
                        type="button"
                        className="rp-btn rp-btn--primary"
                        onClick={() => {
                          setSelectedReserve(row);
                          setTargetClassId('');
                          setPreview(null);
                          setError(null);
                        }}
                      >
                        Quay lại học
                      </button>
                    ) : (
                      <span className="rp-muted">—</span>
                    )}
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
