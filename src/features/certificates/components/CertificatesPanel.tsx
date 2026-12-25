import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  fetchCertificateEligibility,
  fetchCertificates,
  issueCertificate,
  revokeCertificate,
  verifyCertificateCode,
} from '../services/certificatesApi';
import type {
  CertificateEligibilityResult,
  CertificateRow,
  CertificateVerifyResult,
} from '../types/certificates.types';

function escapeHtml(text: string): string {
  return text
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function openPrintableCertificate(cert: CertificateRow) {
  const win = window.open('', '_blank', 'width=1020,height=740');
  if (!win) return;
  const html = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>Chứng chỉ ${escapeHtml(cert.certificateCode)}</title>
  <style>
    @page { size: A4 landscape; margin: 14mm; }
    body { font-family: "Be Vietnam Pro", Arial, sans-serif; color: #0f172a; margin: 0; padding: 24px; background: #f8fafc; }
    .sheet { background: #fff; border: 6px double #1e3a8a; padding: 40px 56px; max-width: 960px; margin: 0 auto; text-align: center; }
    .brand { font-size: 14px; letter-spacing: 2px; font-weight: 700; color: #1e3a8a; text-transform: uppercase; }
    h1 { font-size: 32px; margin: 16px 0 8px; color: #0f172a; }
    .subtitle { font-size: 15px; color: #475569; margin-bottom: 24px; }
    .student { font-size: 30px; font-weight: 700; color: #1e3a8a; margin: 12px 0; }
    .course { font-size: 20px; font-weight: 600; margin: 10px 0 20px; }
    .meta { display: flex; justify-content: center; gap: 32px; flex-wrap: wrap; margin: 24px 0; padding: 14px 20px; background: #f8fafc; border: 1px solid #cbd5e1; }
    .meta div { font-size: 14px; }
    .footer { display: flex; justify-content: space-between; align-items: flex-end; margin-top: 36px; font-size: 13px; color: #475569; }
    .code { font-family: monospace; font-weight: 700; color: #0f172a; }
    @media print { body { background: #fff; padding: 0; } .no-print { display: none; } }
  </style>
</head>
<body>
  <div class="sheet">
    <div class="brand">Trung tâm Ngoại ngữ IFBBPRO</div>
    <h1>GIẤY XÁC NHẬN HOÀN THÀNH KHÓA HỌC</h1>
    <div class="subtitle">Chứng nhận học viên đã hoàn thành đầy đủ yêu cầu chuyên cần và đánh giá cuối khóa</div>
    <div class="student">${escapeHtml(cert.studentName)}</div>
    <div>Mã học viên: <span class="code">${escapeHtml(cert.studentCode)}</span></div>
    <div class="course">${escapeHtml(cert.courseTitle)} (${escapeHtml(cert.courseCode)} • ${escapeHtml(cert.levelLabel)})</div>
    <div class="meta">
      <div>Lớp: <strong>${escapeHtml(cert.classCode)}</strong></div>
      <div>Chuyên cần: <strong>${cert.attendanceRate.toFixed(1)}%</strong></div>
      <div>Điểm tổng kết: <strong>${cert.overallScore.toFixed(2)}</strong></div>
      <div>Xếp loại: <strong>${escapeHtml(cert.gradeClassification)}</strong></div>
    </div>
    <div class="footer">
      <div>Mã xác thực: <span class="code">${escapeHtml(cert.certificateCode)}</span></div>
      <div>Ngày cấp: <strong>${escapeHtml(cert.issuedAt)}</strong></div>
    </div>
  </div>
  <div class="no-print" style="text-align:center;margin-top:16px;">
    <button onclick="window.print()" style="padding:10px 22px;font-size:14px;cursor:pointer;">In chứng chỉ (A4)</button>
  </div>
</body>
</html>`;
  win.document.open();
  win.document.write(html);
  win.document.close();
}

export interface CertificateClassOption {
  id: number;
  classCode: string;
  courseTitle: string;
  status: string;
}

export interface CertificatesPanelProps {
  mode: 'staff' | 'student';
  isAdmin?: boolean;
  classes?: CertificateClassOption[];
  studentId?: number | null;
  onDataChanged?: () => void;
}

export function CertificatesPanel({
  mode,
  isAdmin = false,
  classes = [],
  studentId = null,
  onDataChanged,
}: CertificatesPanelProps) {
  const isStaff = mode === 'staff';
  const [selectedClassId, setSelectedClassId] = useState('');
  const [eligibility, setEligibility] = useState<CertificateEligibilityResult | null>(null);
  const [certificates, setCertificates] = useState<CertificateRow[]>([]);
  const [summary, setSummary] = useState({ total: 0, issued: 0, revoked: 0 });
  const [reloadTick, setReloadTick] = useState(0);

  const [verifyCode, setVerifyCode] = useState('');
  const [verifyResult, setVerifyResult] = useState<CertificateVerifyResult | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const activeClassId = selectedClassId || String(classes[0]?.id ?? '');

  useEffect(() => {
    let cancelled = false;
    fetchCertificates({
      studentId: !isStaff && studentId ? studentId : undefined,
    })
      .then((res) => {
        if (cancelled) return;
        setCertificates(res.items);
        setSummary(res.summary);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được danh sách chứng chỉ.',
        );
      });
    return () => {
      cancelled = true;
    };
  }, [isStaff, studentId, reloadTick]);

  useEffect(() => {
    if (!isStaff || !activeClassId) return;
    let cancelled = false;
    fetchCertificateEligibility(Number(activeClassId))
      .then((res) => {
        if (!cancelled) setEligibility(res);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setEligibility(null);
          setError(
            err instanceof HttpClientError
              ? err.message
              : 'Không kiểm tra được điều kiện cấp chứng chỉ.',
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [isStaff, activeClassId, reloadTick]);

  const handleIssue = async (enrollmentId: number) => {
    setBusyId(enrollmentId);
    setError(null);
    setNotice(null);
    try {
      const res = await issueCertificate(enrollmentId);
      setNotice(res.message ?? 'Đã cấp chứng chỉ thành công.');
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể cấp chứng chỉ.');
    } finally {
      setBusyId(null);
    }
  };

  const handleRevoke = async (cert: CertificateRow) => {
    const reason = window.prompt(`Nhập lý do thu hồi chứng chỉ ${cert.certificateCode}:`);
    if (!reason || !reason.trim()) return;
    setBusyId(cert.id);
    setError(null);
    setNotice(null);
    try {
      const res = await revokeCertificate(cert.id, reason.trim());
      setNotice(res.message ?? 'Đã thu hồi chứng chỉ.');
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể thu hồi chứng chỉ.');
    } finally {
      setBusyId(null);
    }
  };

  const handleVerify = async (e: FormEvent) => {
    e.preventDefault();
    if (!verifyCode.trim()) return;
    setError(null);
    setVerifyResult(null);
    try {
      const res = await verifyCertificateCode(verifyCode);
      setVerifyResult(res);
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không tìm thấy chứng chỉ với mã đã nhập.',
      );
    }
  };

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>
            {isStaff
              ? 'Xác nhận hoàn thành & Cấp chứng chỉ (CC01)'
              : 'Chứng chỉ & Xác nhận hoàn thành của tôi (CC01)'}
          </h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            Đối chiếu tự động tỷ lệ chuyên cần thực học (KQ03, bỏ buổi hủy) và điểm giữa kỳ / cuối
            kỳ bắt buộc theo từng khóa (<strong>Quy tắc 07</strong>). Chặn cấp khi thiếu điểm hoặc
            chưa đạt ngưỡng.
          </p>
        </div>
        <div className="rp-actions">
          <span className="rp-badge rp-badge--ok">Đang hiệu lực: {summary.issued}</span>
          {summary.revoked > 0 && (
            <span className="rp-badge rp-badge--danger">Đã thu hồi: {summary.revoked}</span>
          )}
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

      {isStaff && (
        <div className="rp-stack">
          <div className="rp-two-col rp-two-col--weighted">
            <div className="rp-field">
              <label htmlFor="cc01-class">Chọn lớp để rà soát điều kiện hoàn thành</label>
              <select
                id="cc01-class"
                value={activeClassId}
                onChange={(e) => setSelectedClassId(e.target.value)}
              >
                {classes.length === 0 && <option value="">Chưa có lớp học</option>}
                {classes.map((cl) => (
                  <option key={cl.id} value={cl.id}>
                    {cl.classCode} — {cl.courseTitle} ({cl.status})
                  </option>
                ))}
              </select>
            </div>

            <form className="rp-form" onSubmit={(e) => void handleVerify(e)}>
              <div className="rp-field">
                <label htmlFor="cc01-verify">Tra cứu xác thực mã chứng chỉ công khai</label>
                <div className="rp-actions">
                  <input
                    id="cc01-verify"
                    value={verifyCode}
                    onChange={(e) => setVerifyCode(e.target.value)}
                    placeholder="VD: CERT-2026-00001-XXXX"
                  />
                  <button type="submit" className="rp-btn">
                    Tra cứu
                  </button>
                </div>
              </div>
            </form>
          </div>

          {verifyResult && (
            <div
              className={`rp-alert ${verifyResult.valid ? 'rp-alert--success' : 'rp-alert--error'}`}
            >
              <strong>
                {verifyResult.valid ? 'CHỨNG CHỈ HỢP LỆ' : 'CHỨNG CHỈ ĐÃ THU HỒI'}:{' '}
                <code>{verifyResult.certificateCode}</code>
              </strong>{' '}
              — {verifyResult.studentName} ({verifyResult.studentCode}) • {verifyResult.courseTitle}{' '}
              ({verifyResult.classCode}) • Chuyên cần {verifyResult.attendanceRate.toFixed(1)}% •
              Điểm {verifyResult.overallScore.toFixed(2)} ({verifyResult.gradeClassification})
              {verifyResult.revokeReason ? ` • Lý do thu hồi: ${verifyResult.revokeReason}` : ''}
            </div>
          )}

          {eligibility && eligibility.items.length > 0 && (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Học viên</th>
                    <th>Chuyên cần (KQ03)</th>
                    <th>Điểm GK / CK / TK</th>
                    <th>Điều kiện &amp; Xếp loại</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {eligibility.items.map((row) => (
                    <tr key={row.enrollmentId}>
                      <td>
                        <code>{row.studentCode}</code>
                        <div>
                          <strong>{row.studentName}</strong>
                        </div>
                      </td>
                      <td>
                        {row.attendanceRate !== null ? (
                          <strong>{row.attendanceRate.toFixed(1)}%</strong>
                        ) : (
                          <span className="rp-muted">Chưa có</span>
                        )}{' '}
                        <span className="rp-muted">
                          (yêu cầu ≥ {row.minAttendancePercent}%, {row.markedSessions} buổi)
                        </span>
                      </td>
                      <td>
                        {row.midtermScore ?? '—'} / {row.finalScore ?? '—'} /{' '}
                        <strong>
                          {row.overallScore !== null ? row.overallScore.toFixed(2) : '—'}
                        </strong>
                        <div className="rp-muted">Đạt ≥ {row.passingScore.toFixed(1)}</div>
                      </td>
                      <td>
                        {row.alreadyIssued ? (
                          <span className="rp-badge rp-badge--ok">
                            Đã cấp: {row.certificateCode}
                          </span>
                        ) : row.eligible ? (
                          <span className="rp-badge rp-badge--ok">
                            Đủ điều kiện ({row.gradeClassification})
                          </span>
                        ) : (
                          <div>
                            <span className="rp-badge rp-badge--danger">Chưa đủ điều kiện</span>
                            {row.blockingReasons.map((r) => (
                              <div key={r} className="rp-muted">
                                • {r}
                              </div>
                            ))}
                          </div>
                        )}
                      </td>
                      <td>
                        {row.eligible ? (
                          <button
                            type="button"
                            className="rp-btn rp-btn--primary"
                            disabled={busyId === row.enrollmentId}
                            onClick={() => void handleIssue(row.enrollmentId)}
                          >
                            {busyId === row.enrollmentId ? 'Đang cấp...' : 'Cấp chứng chỉ'}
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
      )}

      {certificates.length === 0 ? (
        <div className="rp-empty-box">Chưa có chứng chỉ hoàn thành nào được cấp.</div>
      ) : (
        <div className="rp-table-wrap">
          <table className="rp-table">
            <thead>
              <tr>
                <th>Mã chứng chỉ</th>
                {isStaff && <th>Học viên</th>}
                <th>Khóa học &amp; Lớp</th>
                <th>Kết quả</th>
                <th>Trạng thái &amp; Ngày cấp</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {certificates.map((cert) => (
                <tr key={cert.id}>
                  <td>
                    <code>{cert.certificateCode}</code>
                  </td>
                  {isStaff && (
                    <td>
                      <code>{cert.studentCode}</code>
                      <div>
                        <strong>{cert.studentName}</strong>
                      </div>
                    </td>
                  )}
                  <td>
                    <strong>{cert.courseTitle}</strong>
                    <div className="rp-muted">
                      {cert.classCode} • {cert.levelLabel}
                    </div>
                  </td>
                  <td>
                    Điểm: <strong>{cert.overallScore.toFixed(2)}</strong> (
                    {cert.gradeClassification})
                    <div className="rp-muted">Chuyên cần: {cert.attendanceRate.toFixed(1)}%</div>
                  </td>
                  <td>
                    <span
                      className={
                        cert.status === 'issued'
                          ? 'rp-badge rp-badge--ok'
                          : 'rp-badge rp-badge--danger'
                      }
                    >
                      {cert.status === 'issued' ? 'Hợp lệ' : 'Đã thu hồi'}
                    </span>
                    <div className="rp-muted">{cert.issuedAt}</div>
                    {cert.revokeReason && (
                      <div className="rp-muted">Thu hồi: {cert.revokeReason}</div>
                    )}
                  </td>
                  <td>
                    <div className="rp-actions">
                      {cert.status === 'issued' && (
                        <button
                          type="button"
                          className="rp-btn"
                          onClick={() => openPrintableCertificate(cert)}
                        >
                          In A4
                        </button>
                      )}
                      {isStaff && isAdmin && cert.status === 'issued' && (
                        <button
                          type="button"
                          className="rp-btn rp-btn--danger"
                          disabled={busyId === cert.id}
                          onClick={() => void handleRevoke(cert)}
                        >
                          Thu hồi
                        </button>
                      )}
                    </div>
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
