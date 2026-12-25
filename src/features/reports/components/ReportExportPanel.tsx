import { useState } from 'react';
import { HttpClientError } from '@/shared/services';
import { downloadReportExport } from '../services/reportsApi';
import type { ReportExportFormat, ReportExportType } from '../types/reports.types';

const ALL_REPORT_OPTIONS: Array<{ value: ReportExportType; label: string; desc: string }> = [
  {
    value: 'enrollments',
    label: 'Tuyển sinh & Sĩ số lớp (QT02)',
    desc: 'Danh sách lớp, sức chứa, sĩ số xác nhận/chờ và tỷ lệ lấp đầy.',
  },
  {
    value: 'learning',
    label: 'Kết quả học tập & Chuyên cần (QT03)',
    desc: 'Chuyên cần KQ03 (bỏ buổi hủy), tỷ lệ đạt và số chứng chỉ theo lớp.',
  },
  {
    value: 'teaching_hours',
    label: 'Giờ thực dạy giáo viên (QT03 / Quy tắc 14)',
    desc: 'Bản chấm công đã duyệt tách dạy chính & dạy thay (bỏ buổi hủy).',
  },
  {
    value: 'tuition',
    label: 'Đối soát học phí & Công nợ (Quy tắc 06)',
    desc: 'Phải thu, đã thu tiền mặt, đã chi hoàn, thực thu và công nợ từng phiếu.',
  },
];

export interface ReportExportPanelProps {
  roleScope: 'admin' | 'staff' | 'teacher';
}

function triggerBlobDownload(blob: Blob, fallbackName: string, headerFilename: string | null) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = headerFilename || fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function ReportExportPanel({ roleScope }: ReportExportPanelProps) {
  const options =
    roleScope === 'teacher'
      ? ALL_REPORT_OPTIONS.filter((o) => o.value === 'teaching_hours')
      : ALL_REPORT_OPTIONS;

  const [reportType, setReportType] = useState<ReportExportType>(
    roleScope === 'teacher' ? 'teaching_hours' : 'enrollments',
  );
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [busyFormat, setBusyFormat] = useState<ReportExportFormat | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const selectedMeta = options.find((o) => o.value === reportType) ?? options[0];

  const handleExport = async (format: ReportExportFormat) => {
    setBusyFormat(format);
    setError(null);
    setNotice(null);
    try {
      const res = await downloadReportExport({
        reportType,
        format,
        fromDate: fromDate || undefined,
        toDate: toDate || undefined,
      });
      const fallback = `ifbbpro-${reportType}.${format}`;
      triggerBlobDownload(res.blob, fallback, res.filename);
      setNotice(`Đã tải xuống tệp báo cáo ${res.filename || fallback}.`);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể xuất tệp báo cáo.');
    } finally {
      setBusyFormat(null);
    }
  };

  return (
    <div className="rp-card rp-stack">
      <div className="rp-card__head" style={{ marginBottom: 0 }}>
        <div>
          <h2>Xuất dữ liệu báo cáo Excel / CSV / PDF (QT05)</h2>
          <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
            {roleScope === 'teacher'
              ? 'Xuất bảng tổng hợp giờ thực dạy cá nhân đã duyệt (tách dạy chính & dạy thay).'
              : 'Xuất trực tiếp từ nguồn đối soát chuẩn (chống Excel formula-injection, tự động ghi nhật ký kiểm toán EXPORT_REPORT).'}
          </p>
        </div>
        <span className="rp-badge rp-badge--info">
          Phạm vi quyền:{' '}
          {roleScope === 'admin'
            ? 'Admin'
            : roleScope === 'staff'
              ? 'Giáo vụ'
              : 'Giáo viên cá nhân'}
        </span>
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

      <div className="rp-form-grid">
        <div className="rp-field">
          <label htmlFor="qt05-type">Loại báo cáo</label>
          <select
            id="qt05-type"
            value={reportType}
            onChange={(e) => setReportType(e.target.value as ReportExportType)}
            disabled={options.length <= 1}
          >
            {options.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
          {selectedMeta && (
            <span className="rp-muted" style={{ marginTop: '0.25rem', display: 'block' }}>
              {selectedMeta.desc}
            </span>
          )}
        </div>
        <div className="rp-field">
          <label htmlFor="qt05-from">Từ ngày (tùy chọn)</label>
          <input
            id="qt05-from"
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
          />
        </div>
        <div className="rp-field">
          <label htmlFor="qt05-to">Đến ngày (tùy chọn)</label>
          <input
            id="qt05-to"
            type="date"
            value={toDate}
            onChange={(e) => setToDate(e.target.value)}
          />
        </div>
      </div>

      <div className="rp-actions">
        <button
          type="button"
          className="rp-btn rp-btn--primary"
          disabled={busyFormat !== null}
          onClick={() => void handleExport('xlsx')}
        >
          {busyFormat === 'xlsx' ? 'Đang xuất Excel...' : 'Xuất Excel (.xlsx)'}
        </button>
        <button
          type="button"
          className="rp-btn"
          disabled={busyFormat !== null}
          onClick={() => void handleExport('pdf')}
        >
          {busyFormat === 'pdf' ? 'Đang tạo PDF...' : 'Xuất PDF (.pdf)'}
        </button>
        <button
          type="button"
          className="rp-btn"
          disabled={busyFormat !== null}
          onClick={() => void handleExport('csv')}
        >
          {busyFormat === 'csv' ? 'Đang xuất CSV...' : 'Xuất CSV (.csv)'}
        </button>
      </div>
    </div>
  );
}
