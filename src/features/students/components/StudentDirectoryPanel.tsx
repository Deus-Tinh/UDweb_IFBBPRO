import { useEffect, useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  approveStudentLinkRequest,
  checkStudentDuplicateRequest,
  createStudentRecord,
  downloadStudentImportTemplate,
  exportStudentsSpreadsheet,
  fetchStudentLinkRequests,
  fetchStudentsDirectory,
  importStudentsBatch,
  rejectStudentLinkRequest,
  updateStudentRecord,
} from '../services/studentDirectoryApi';
import type {
  ApproveLinkRequestResult,
  StudentDirectoryRow,
  StudentDuplicateMatch,
  StudentImportResult,
  StudentLinkRequestRow,
  StudentSpreadsheetFormat,
  StudentStatus,
} from '../types/studentDirectory.types';
import { StudentProfile360Panel, StudentProfile360TriggerButton } from './StudentProfile360Panel';

const STATUS_LABELS: Record<StudentStatus, string> = {
  active: 'Đang học',
  paused: 'Bảo lưu',
  completed: 'Hoàn thành',
  inactive: 'Ngưng học',
};

function formatVnd(amount: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(amount)} đ`;
}

function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        resolve(reader.result);
      } else {
        reject(new Error('Không đọc được nội dung file Excel.'));
      }
    };
    reader.onerror = () => reject(new Error('Không đọc được nội dung file Excel.'));
    reader.readAsDataURL(file);
  });
}

function readFileAsUtf8Text(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        resolve(reader.result);
      } else {
        reject(new Error('Không đọc được nội dung file CSV.'));
      }
    };
    reader.onerror = () => reject(new Error('Không đọc được nội dung file CSV.'));
    reader.readAsText(file, 'utf-8');
  });
}

export interface StudentDirectoryPanelProps {
  onDataChanged?: () => void;
}

export function StudentDirectoryPanel({ onDataChanged }: StudentDirectoryPanelProps) {
  const [students, setStudents] = useState<StudentDirectoryRow[]>([]);
  const [linkRequests, setLinkRequests] = useState<StudentLinkRequestRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [approvedCreds, setApprovedCreds] = useState<ApproveLinkRequestResult | null>(null);

  const [q, setQ] = useState('');
  const [statusFilter, setStatusFilter] = useState<StudentStatus | ''>('');
  const [debtFilter, setDebtFilter] = useState<'has_debt' | 'settled' | ''>('');
  const [reloadTick, setReloadTick] = useState(0);

  const [form, setForm] = useState({
    fullName: '',
    phone: '',
    email: '',
    dateOfBirth: '',
    guardianName: '',
    guardianPhone: '',
    notes: '',
  });
  const [duplicates, setDuplicates] = useState<StudentDuplicateMatch[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editForm, setEditForm] = useState({
    fullName: '',
    phone: '',
    email: '',
    guardianName: '',
    guardianPhone: '',
    notes: '',
    status: 'active' as StudentStatus,
  });

  const [rejectReasons, setRejectReasons] = useState<Record<number, string>>({});
  const [selectedStudentForReq, setSelectedStudentForReq] = useState<Record<number, string>>({});

  const [selectedImportFile, setSelectedImportFile] = useState<File | null>(null);
  const [allowPartialImport, setAllowPartialImport] = useState(true);
  const [ioBusy, setIoBusy] = useState(false);
  const [importResult, setImportResult] = useState<StudentImportResult | null>(null);
  const [profile360StudentId, setProfile360StudentId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchStudentsDirectory({ q, status: statusFilter, debtStatus: debtFilter }),
      fetchStudentLinkRequests('pending'),
    ])
      .then(([stRows, reqRows]) => {
        if (cancelled) return;
        setStudents(stRows);
        setLinkRequests(reqRows);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof HttpClientError ? err.message : 'Không tải được danh sách học viên.',
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [q, statusFilter, debtFilter, reloadTick]);

  const handleCheckDuplicate = async () => {
    setError(null);
    try {
      const res = await checkStudentDuplicateRequest({
        phone: form.phone,
        fullName: form.fullName,
        dateOfBirth: form.dateOfBirth,
      });
      setDuplicates(res.matches);
      if (!res.hasPotentialDuplicate) {
        setNotice('Không phát hiện hồ sơ trùng số điện thoại hoặc họ tên + ngày sinh.');
      }
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Lỗi kiểm tra trùng hồ sơ.');
    }
  };

  const handleCreateStudent = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createStudentRecord({
        fullName: form.fullName,
        phone: form.phone,
        email: form.email || undefined,
        dateOfBirth: form.dateOfBirth || undefined,
        guardianName: form.guardianName || undefined,
        guardianPhone: form.guardianPhone || undefined,
        notes: form.notes || undefined,
      });
      setNotice(`Đã tạo hồ sơ ${created.studentCode} — ${created.fullName}.`);
      setForm({
        fullName: '',
        phone: '',
        email: '',
        dateOfBirth: '',
        guardianName: '',
        guardianPhone: '',
        notes: '',
      });
      setDuplicates([]);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể tạo hồ sơ học viên.');
    } finally {
      setSubmitting(false);
    }
  };

  const startEdit = (row: StudentDirectoryRow) => {
    setEditingId(row.id);
    setEditForm({
      fullName: row.fullName,
      phone: row.phone,
      email: row.email ?? '',
      guardianName: row.guardianName ?? '',
      guardianPhone: row.guardianPhone ?? '',
      notes: row.notes ?? '',
      status: row.status,
    });
  };

  const handleSaveEdit = async (studentId: number) => {
    setError(null);
    setNotice(null);
    try {
      await updateStudentRecord(studentId, editForm);
      setEditingId(null);
      setNotice('Đã cập nhật hồ sơ học viên.');
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể cập nhật hồ sơ.');
    }
  };

  const handleApproveLink = async (req: StudentLinkRequestRow) => {
    setError(null);
    setNotice(null);
    setApprovedCreds(null);
    const chosenId = selectedStudentForReq[req.id]
      ? Number(selectedStudentForReq[req.id])
      : (req.candidateStudentId ?? undefined);
    try {
      const res = await approveStudentLinkRequest(req.id, { studentId: chosenId });
      setApprovedCreds(res);
      setNotice(`Đã duyệt liên kết tài khoản ${res.email} với hồ sơ ${res.studentCode}.`);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể duyệt liên kết.');
    }
  };

  const handleRejectLink = async (reqId: number) => {
    const reason = (rejectReasons[reqId] ?? '').trim();
    if (!reason) {
      setError('Vui lòng nhập lý do từ chối yêu cầu liên kết.');
      return;
    }
    setError(null);
    setNotice(null);
    try {
      await rejectStudentLinkRequest(reqId, reason);
      setNotice('Đã từ chối yêu cầu liên kết và giải phóng email.');
      setReloadTick((t) => t + 1);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể từ chối yêu cầu.');
    }
  };

  const handleDownloadTemplate = async (format: StudentSpreadsheetFormat) => {
    setIoBusy(true);
    setError(null);
    setNotice(null);
    try {
      const filename = await downloadStudentImportTemplate(format);
      setNotice(`Đã tải file mẫu nhập học viên: ${filename}`);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể tải file mẫu.');
    } finally {
      setIoBusy(false);
    }
  };

  const handleExportStudents = async (format: StudentSpreadsheetFormat) => {
    setIoBusy(true);
    setError(null);
    setNotice(null);
    try {
      const filename = await exportStudentsSpreadsheet(
        { q, status: statusFilter, debtStatus: debtFilter },
        format,
      );
      setNotice(`Đã xuất danh sách theo bộ lọc hiện tại: ${filename}`);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể xuất danh sách học viên.');
    } finally {
      setIoBusy(false);
    }
  };

  const handleImportFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    setSelectedImportFile(file);
    setImportResult(null);
  };

  const handleRunImport = async (mode: 'dry_run' | 'commit') => {
    if (!selectedImportFile) {
      setError('Vui lòng chọn file .xlsx hoặc .csv trước khi nhập.');
      return;
    }
    const lowerName = selectedImportFile.name.toLowerCase();
    const isXlsx = lowerName.endsWith('.xlsx');
    const isCsv = lowerName.endsWith('.csv');
    if (!isXlsx && !isCsv) {
      setError('Chỉ hỗ trợ định dạng file Excel (.xlsx) hoặc CSV (.csv).');
      return;
    }

    setIoBusy(true);
    setError(null);
    setNotice(null);
    try {
      const payload = isXlsx
        ? {
            mode,
            allowPartial: allowPartialImport,
            fileName: selectedImportFile.name,
            xlsxBase64: await readFileAsDataUrl(selectedImportFile),
          }
        : {
            mode,
            allowPartial: allowPartialImport,
            fileName: selectedImportFile.name,
            csvText: await readFileAsUtf8Text(selectedImportFile),
          };
      const { result, message } = await importStudentsBatch(payload);
      setImportResult(result);
      setNotice(message);
      if (mode === 'commit' && result.importedCount > 0) {
        setReloadTick((t) => t + 1);
        onDataChanged?.();
      }
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError
          ? err.message
          : err instanceof Error
            ? err.message
            : 'Không thể nhập danh sách học viên.',
      );
    } finally {
      setIoBusy(false);
    }
  };

  const unlinkedStudents = students.filter((s) => !s.hasAccount);

  return (
    <div className="rp-stack">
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
      {approvedCreds && (
        <div className="rp-alert rp-alert--info" role="status">
          <strong>Mật khẩu tạm cấp 1 lần (AUTH04):</strong> Email <code>{approvedCreds.email}</code>{' '}
          · Hồ sơ <code>{approvedCreds.studentCode}</code> · Mật khẩu tạm:{' '}
          <code>{approvedCreds.temporaryPassword}</code> — Vui lòng bàn giao trực tiếp và yêu cầu
          học viên đổi mật khẩu ngay sau khi đăng nhập.
        </div>
      )}

      {linkRequests.length > 0 && (
        <div className="rp-card rp-stack">
          <h2>Hàng đợi duyệt liên kết hồ sơ cũ (AUTH04 · {linkRequests.length})</h2>
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Người đăng ký</th>
                  <th>Hồ sơ trùng / Chọn hồ sơ</th>
                  <th>Hết hạn</th>
                  <th>Xử lý</th>
                </tr>
              </thead>
              <tbody>
                {linkRequests.map((req) => (
                  <tr key={req.id}>
                    <td>
                      <strong>{req.requestedFullName}</strong>
                      <div>{req.requestedEmail}</div>
                      <div>{req.requestedPhone}</div>
                    </td>
                    <td>
                      {req.candidateStudentCode ? (
                        <div>
                          <code>{req.candidateStudentCode}</code> — {req.candidateStudentName}
                        </div>
                      ) : (
                        <select
                          aria-label={`Chọn hồ sơ học viên cho yêu cầu ${req.id}`}
                          value={selectedStudentForReq[req.id] ?? ''}
                          onChange={(e) =>
                            setSelectedStudentForReq((prev) => ({
                              ...prev,
                              [req.id]: e.target.value,
                            }))
                          }
                        >
                          <option value="">-- Chọn hồ sơ chưa có tài khoản --</option>
                          {unlinkedStudents.map((st) => (
                            <option key={st.id} value={st.id}>
                              {st.studentCode} — {st.fullName} ({st.phone})
                            </option>
                          ))}
                        </select>
                      )}
                    </td>
                    <td>{req.expiresAt}</td>
                    <td>
                      <div className="rp-stack">
                        <button
                          type="button"
                          className="rp-btn rp-btn--primary rp-btn--sm"
                          onClick={() => void handleApproveLink(req)}
                        >
                          Duyệt &amp; cấp mật khẩu tạm
                        </button>
                        <input
                          type="text"
                          placeholder="Lý do từ chối..."
                          value={rejectReasons[req.id] ?? ''}
                          onChange={(e) =>
                            setRejectReasons((prev) => ({ ...prev, [req.id]: e.target.value }))
                          }
                        />
                        <button
                          type="button"
                          className="rp-btn rp-btn--danger rp-btn--sm"
                          onClick={() => void handleRejectLink(req.id)}
                        >
                          Từ chối
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="rp-card rp-stack">
        <h2>Nhập / Xuất danh sách học viên Excel &amp; CSV (HS06)</h2>
        <div className="rp-form-grid">
          <div className="rp-field">
            <label htmlFor="hs-import-file">Chọn file nhập (.xlsx hoặc .csv)</label>
            <input
              id="hs-import-file"
              type="file"
              accept=".xlsx,.csv"
              onChange={handleImportFileChange}
              disabled={ioBusy}
            />
          </div>
          <div className="rp-field">
            <label htmlFor="hs-partial-toggle">Chế độ xử lý dòng lỗi</label>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, paddingTop: 8 }}>
              <input
                id="hs-partial-toggle"
                type="checkbox"
                checked={allowPartialImport}
                onChange={(e) => setAllowPartialImport(e.target.checked)}
                disabled={ioBusy}
              />
              <span>Lưu các dòng hợp lệ &amp; báo chi tiết dòng lỗi</span>
            </label>
          </div>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          <button
            type="button"
            className="rp-btn rp-btn--outline rp-btn--sm"
            disabled={ioBusy}
            onClick={() => void handleDownloadTemplate('xlsx')}
          >
            Tải file mẫu (.xlsx)
          </button>
          <button
            type="button"
            className="rp-btn rp-btn--outline rp-btn--sm"
            disabled={ioBusy}
            onClick={() => void handleDownloadTemplate('csv')}
          >
            Tải file mẫu (.csv)
          </button>
          <button
            type="button"
            className="rp-btn rp-btn--outline rp-btn--sm"
            disabled={ioBusy || !selectedImportFile}
            onClick={() => void handleRunImport('dry_run')}
          >
            Kiểm tra trước (Dry-run)
          </button>
          <button
            type="button"
            className="rp-btn rp-btn--primary rp-btn--sm"
            disabled={ioBusy || !selectedImportFile}
            onClick={() => void handleRunImport('commit')}
          >
            {ioBusy ? 'Đang xử lý...' : 'Nhập danh sách học viên'}
          </button>
          <button
            type="button"
            className="rp-btn rp-btn--outline rp-btn--sm"
            disabled={ioBusy}
            onClick={() => void handleExportStudents('xlsx')}
          >
            Xuất Excel theo bộ lọc (.xlsx)
          </button>
          <button
            type="button"
            className="rp-btn rp-btn--outline rp-btn--sm"
            disabled={ioBusy}
            onClick={() => void handleExportStudents('csv')}
          >
            Xuất CSV theo bộ lọc (.csv)
          </button>
        </div>

        {importResult && (
          <div className="rp-stack">
            <div className="rp-alert rp-alert--info" role="status">
              <strong>
                Kết quả {importResult.mode === 'dry_run' ? 'kiểm tra thử' : 'nhập dữ liệu'} (
                {importResult.fileName}):
              </strong>{' '}
              Tổng {importResult.totalRows} dòng · Hợp lệ: {importResult.validCount} · Đã lưu:{' '}
              {importResult.importedCount} · Lỗi: {importResult.failedCount} · Cảnh báo trùng:{' '}
              {importResult.warningsCount}
            </div>

            {importResult.rowErrors.length > 0 && (
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Dòng Excel</th>
                      <th>Trường lỗi</th>
                      <th>Chi tiết lỗi</th>
                    </tr>
                  </thead>
                  <tbody>
                    {importResult.rowErrors.map((errItem, idx) => (
                      <tr key={`${errItem.rowNumber}-${errItem.field}-${idx}`}>
                        <td>
                          <code>Dòng {errItem.rowNumber}</code>
                        </td>
                        <td>
                          <code>{errItem.field}</code>
                        </td>
                        <td>{errItem.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {importResult.warnings.length > 0 && (
              <div className="rp-table-wrap">
                <table className="rp-table">
                  <thead>
                    <tr>
                      <th>Dòng Excel</th>
                      <th>Học viên</th>
                      <th>Cảnh báo trùng (HS03)</th>
                      <th>Hồ sơ liên quan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {importResult.warnings.map((warn, idx) => (
                      <tr key={`${warn.rowNumber}-${idx}`}>
                        <td>
                          <code>Dòng {warn.rowNumber}</code>
                        </td>
                        <td>
                          {warn.fullName} ({warn.phone})
                        </td>
                        <td>{warn.reasons.join(', ')}</td>
                        <td>
                          <code>{warn.matchedStudentCodes.join(', ')}</code>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="rp-two-col rp-two-col--weighted">
        <div className="rp-card rp-stack">
          <h2>Thêm mới hồ sơ học viên (HS01 · HS03)</h2>
          <form className="rp-form" onSubmit={(e) => void handleCreateStudent(e)}>
            <div className="rp-field">
              <label htmlFor="hs-name">Họ và tên *</label>
              <input
                id="hs-name"
                value={form.fullName}
                onChange={(e) => setForm((prev) => ({ ...prev, fullName: e.target.value }))}
                placeholder="Nguyễn Minh Anh"
                required
              />
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="hs-phone">Số điện thoại *</label>
                <input
                  id="hs-phone"
                  value={form.phone}
                  onChange={(e) => setForm((prev) => ({ ...prev, phone: e.target.value }))}
                  placeholder="0912345678"
                  required
                />
              </div>
              <div className="rp-field">
                <label htmlFor="hs-dob">Ngày sinh</label>
                <input
                  id="hs-dob"
                  type="date"
                  value={form.dateOfBirth}
                  onChange={(e) => setForm((prev) => ({ ...prev, dateOfBirth: e.target.value }))}
                />
              </div>
            </div>
            <div className="rp-field">
              <label htmlFor="hs-email">Email</label>
              <input
                id="hs-email"
                type="email"
                value={form.email}
                onChange={(e) => setForm((prev) => ({ ...prev, email: e.target.value }))}
                placeholder="hocvien@ifbbpro.edu.vn"
              />
            </div>
            <div className="rp-form-grid">
              <div className="rp-field">
                <label htmlFor="hs-guardian">Phụ huynh</label>
                <input
                  id="hs-guardian"
                  value={form.guardianName}
                  onChange={(e) => setForm((prev) => ({ ...prev, guardianName: e.target.value }))}
                  placeholder="Họ tên phụ huynh"
                />
              </div>
              <div className="rp-field">
                <label htmlFor="hs-gphone">SĐT phụ huynh</label>
                <input
                  id="hs-gphone"
                  value={form.guardianPhone}
                  onChange={(e) => setForm((prev) => ({ ...prev, guardianPhone: e.target.value }))}
                  placeholder="0909..."
                />
              </div>
            </div>
            <div className="rp-field">
              <label htmlFor="hs-notes">Ghi chú học vụ</label>
              <textarea
                id="hs-notes"
                rows={2}
                value={form.notes}
                onChange={(e) => setForm((prev) => ({ ...prev, notes: e.target.value }))}
              />
            </div>

            {duplicates.length > 0 && (
              <div className="rp-alert rp-alert--info" role="status">
                <strong>Cảnh báo có thể trùng hồ sơ (HS03):</strong>
                <ul>
                  {duplicates.map((m) => (
                    <li key={m.id}>
                      <code>{m.studentCode}</code> — {m.fullName} ({m.phone}) [trùng:{' '}
                      {m.matchReasons.join(', ')}]
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="rp-form-grid">
              <button
                type="button"
                className="rp-btn rp-btn--outline"
                onClick={() => void handleCheckDuplicate()}
              >
                Kiểm tra trùng (HS03)
              </button>
              <button type="submit" className="rp-btn rp-btn--primary" disabled={submitting}>
                {submitting ? 'Đang lưu...' : 'Tạo hồ sơ học viên'}
              </button>
            </div>
          </form>
        </div>

        <div className="rp-card rp-stack">
          <h2>Tra cứu &amp; Bộ lọc học viên (HS02 · HS04)</h2>
          <div className="rp-form-grid">
            <div className="rp-field">
              <label htmlFor="hs-search">Tìm theo mã, tên, SĐT, email</label>
              <input
                id="hs-search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="VD: HV-001, An, 0912..."
              />
            </div>
            <div className="rp-field">
              <label htmlFor="hs-status-filter">Trạng thái</label>
              <select
                id="hs-status-filter"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as StudentStatus | '')}
              >
                <option value="">Tất cả trạng thái</option>
                <option value="active">Đang học</option>
                <option value="paused">Bảo lưu</option>
                <option value="completed">Hoàn thành</option>
                <option value="inactive">Ngưng học</option>
              </select>
            </div>
            <div className="rp-field">
              <label htmlFor="hs-debt-filter">Công nợ</label>
              <select
                id="hs-debt-filter"
                value={debtFilter}
                onChange={(e) => setDebtFilter(e.target.value as 'has_debt' | 'settled' | '')}
              >
                <option value="">Tất cả công nợ</option>
                <option value="has_debt">Còn nợ học phí</option>
                <option value="settled">Đã hoàn tất phí</option>
              </select>
            </div>
          </div>

          {loading ? (
            <p>Đang tải danh sách học viên...</p>
          ) : (
            <div className="rp-table-wrap">
              <table className="rp-table">
                <thead>
                  <tr>
                    <th>Mã HV</th>
                    <th>Học viên &amp; Liên hệ</th>
                    <th>Lượt học</th>
                    <th>Công nợ</th>
                    <th>Trạng thái</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {students.map((st) => (
                    <tr key={st.id}>
                      <td>
                        <code>{st.studentCode}</code>
                        <div>{st.hasAccount ? 'Đã liên kết TK' : 'Chưa có TK'}</div>
                      </td>
                      <td>
                        {editingId === st.id ? (
                          <div className="rp-stack">
                            <input
                              value={editForm.fullName}
                              onChange={(e) =>
                                setEditForm((p) => ({ ...p, fullName: e.target.value }))
                              }
                            />
                            <input
                              value={editForm.phone}
                              onChange={(e) =>
                                setEditForm((p) => ({ ...p, phone: e.target.value }))
                              }
                            />
                            <input
                              placeholder="Phụ huynh"
                              value={editForm.guardianName}
                              onChange={(e) =>
                                setEditForm((p) => ({ ...p, guardianName: e.target.value }))
                              }
                            />
                          </div>
                        ) : (
                          <>
                            <strong>{st.fullName}</strong>
                            <div>
                              {st.phone}
                              {st.email ? ` · ${st.email}` : ''}
                            </div>
                            {st.guardianName && (
                              <div>
                                PH: {st.guardianName}
                                {st.guardianPhone ? ` (${st.guardianPhone})` : ''}
                              </div>
                            )}
                          </>
                        )}
                      </td>
                      <td>{st.classCodes || 'Chưa ghi danh'}</td>
                      <td>{formatVnd(st.totalDebt)}</td>
                      <td>
                        {editingId === st.id ? (
                          <select
                            value={editForm.status}
                            onChange={(e) =>
                              setEditForm((p) => ({
                                ...p,
                                status: e.target.value as StudentStatus,
                              }))
                            }
                          >
                            <option value="active">Đang học</option>
                            <option value="paused">Bảo lưu</option>
                            <option value="completed">Hoàn thành</option>
                            <option value="inactive">Ngưng học</option>
                          </select>
                        ) : (
                          STATUS_LABELS[st.status]
                        )}
                      </td>
                      <td>
                        {editingId === st.id ? (
                          <div className="rp-stack">
                            <button
                              type="button"
                              className="rp-btn rp-btn--primary rp-btn--sm"
                              onClick={() => void handleSaveEdit(st.id)}
                            >
                              Lưu
                            </button>
                            <button
                              type="button"
                              className="rp-btn rp-btn--outline rp-btn--sm"
                              onClick={() => setEditingId(null)}
                            >
                              Hủy
                            </button>
                          </div>
                        ) : (
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                            <StudentProfile360TriggerButton
                              onClick={() => setProfile360StudentId(st.id)}
                            />
                            <button
                              type="button"
                              className="rp-btn rp-btn--outline rp-btn--sm"
                              onClick={() => startEdit(st)}
                            >
                              Sửa
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {profile360StudentId !== null && (
        <StudentProfile360Panel
          studentId={profile360StudentId}
          mode="drawer"
          onClose={() => setProfile360StudentId(null)}
        />
      )}
    </div>
  );
}
