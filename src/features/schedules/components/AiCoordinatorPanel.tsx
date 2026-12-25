import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { HttpClientError } from '@/shared/services';
import {
  confirmAiProposalRequest,
  createAiProposalRequest,
  fetchAiProposalDetail,
  fetchAiProposals,
  rejectAiProposalRequest,
} from '../services/aiCoordinatorApi';
import type {
  AiIntentType,
  AiProposalDetail,
  AiProposalStatus,
  AiProposalSummary,
} from '../types/aiCoordinator.types';

export interface AiCoordinatorClassOption {
  id: number;
  classCode: string;
  courseTitle: string;
}

export interface AiCoordinatorScheduleOption {
  id: number;
  scheduleCode: string;
  classCode: string;
  eventDate: string;
  timeSlot: string;
  sessionStatus: string;
}

export interface AiCoordinatorTeacherOption {
  id: number;
  fullName: string;
  teacherCode?: string;
}

export interface AiCoordinatorPanelProps {
  classes: AiCoordinatorClassOption[];
  schedules: AiCoordinatorScheduleOption[];
  teachers: AiCoordinatorTeacherOption[];
  onDataChanged?: () => void;
}

const INTENT_LABELS: Record<AiIntentType, string> = {
  term_reschedule: 'Tối ưu / đổi lịch cả kỳ',
  substitute_or_makeup: 'So sánh dạy thay / học bù',
  conflict_analysis: 'Giải thích xung đột lịch',
  leave_impact: 'Ảnh hưởng đơn nghỉ GV',
};

const STATUS_LABELS: Record<AiProposalStatus, { label: string; cls: string }> = {
  proposed: { label: 'Chờ duyệt', cls: 'rp-status rp-status--warn' },
  confirmed: { label: 'Đã duyệt & áp dụng', cls: 'rp-status rp-status--ok' },
  rejected: { label: 'Đã từ chối', cls: 'rp-status' },
  conflict_blocked: { label: 'Chặn do trùng lịch', cls: 'rp-status rp-status--danger' },
};

const QUICK_PROMPTS: Array<{ label: string; prompt: string; intent: AiIntentType }> = [
  {
    label: 'Đổi lịch / tối ưu cả kỳ',
    prompt:
      'Đề xuất phương án đổi lịch và tối ưu lịch cả kỳ cho các lớp đang mở, giữ nguyên ràng buộc cứng và không tự công bố.',
    intent: 'term_reschedule',
  },
  {
    label: 'So sánh dạy thay / học bù',
    prompt:
      'So sánh phương án dạy thay giáo viên khác hoặc dời lịch/học bù cho buổi học đã chọn, nêu ưu nhược điểm.',
    intent: 'substitute_or_makeup',
  },
  {
    label: 'Giải thích xung đột lịch',
    prompt:
      'Kiểm tra và giải thích toàn bộ xung đột lịch hiện tại (phòng học, ngày lễ, đơn nghỉ giáo viên).',
    intent: 'conflict_analysis',
  },
  {
    label: 'Rà soát ảnh hưởng nghỉ dạy',
    prompt:
      'Kiểm tra các buổi học bị ảnh hưởng bởi đơn nghỉ giáo viên, phân biệt buổi đã khóa và đề xuất phương án xử lý.',
    intent: 'leave_impact',
  },
];

export function AiCoordinatorPanel({
  classes,
  schedules,
  teachers,
  onDataChanged,
}: AiCoordinatorPanelProps) {
  const [proposals, setProposals] = useState<AiProposalSummary[]>([]);
  const [summaryStats, setSummaryStats] = useState({
    total: 0,
    proposed: 0,
    confirmed: 0,
    rejected: 0,
    conflictBlocked: 0,
  });
  const [activeProposal, setActiveProposal] = useState<AiProposalDetail | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [prompt, setPrompt] = useState('');
  const [intentType, setIntentType] = useState<'' | AiIntentType>('');
  const [selectedClassId, setSelectedClassId] = useState('');
  const [selectedScheduleId, setSelectedScheduleId] = useState('');
  const [selectedTeacherId, setSelectedTeacherId] = useState('');
  const [startDate, setStartDate] = useState('2027-01-04');
  const [decisionNote, setDecisionNote] = useState('');

  const [submitting, setSubmitting] = useState(false);
  const [processingAction, setProcessingAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchAiProposals()
      .then((res) => {
        if (!cancelled) {
          setProposals(res.items);
          setSummaryStats(res.summary);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof HttpClientError
              ? err.message
              : 'Không tải được lịch sử đề xuất của AI Agent.',
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  const handleCreateProposal = async (e: FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) {
      setError('Vui lòng nhập yêu cầu điều phối bằng tiếng Việt.');
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await createAiProposalRequest({
        prompt: prompt.trim(),
        intentType: intentType || undefined,
        classId: selectedClassId ? Number(selectedClassId) : undefined,
        scheduleId: selectedScheduleId ? Number(selectedScheduleId) : undefined,
        teacherId: selectedTeacherId ? Number(selectedTeacherId) : undefined,
        startDate: startDate || undefined,
      });
      setActiveProposal(res.data);
      setNotice(res.message);
      setReloadTick((t) => t + 1);
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError
          ? err.message
          : 'AI Agent không thể phân tích yêu cầu lúc này.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleInspect = async (proposalId: number) => {
    setError(null);
    setNotice(null);
    try {
      const detail = await fetchAiProposalDetail(proposalId);
      setActiveProposal(detail);
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError ? err.message : 'Không tải được chi tiết đề xuất AI.',
      );
    }
  };

  const handleConfirm = async (proposalId: number, optionId: string) => {
    setProcessingAction(`confirm:${optionId}`);
    setError(null);
    setNotice(null);
    try {
      const res = await confirmAiProposalRequest(
        proposalId,
        optionId,
        decisionNote.trim() || undefined,
      );
      setNotice(res.message);
      setDecisionNote('');
      const refreshed = await fetchAiProposalDetail(proposalId);
      setActiveProposal(refreshed);
      setReloadTick((t) => t + 1);
      onDataChanged?.();
    } catch (err: unknown) {
      setError(
        err instanceof HttpClientError
          ? err.message
          : 'Phát hiện xung đột mới khi kiểm tra lại trước khi lưu.',
      );
      try {
        const refreshed = await fetchAiProposalDetail(proposalId);
        setActiveProposal(refreshed);
        setReloadTick((t) => t + 1);
      } catch {
        // ignore secondary refresh error
      }
    } finally {
      setProcessingAction(null);
    }
  };

  const handleReject = async (proposalId: number) => {
    const reason = decisionNote.trim() || 'Người phụ trách chưa chọn phương án đề xuất này.';
    setProcessingAction('reject');
    setError(null);
    setNotice(null);
    try {
      const res = await rejectAiProposalRequest(proposalId, reason);
      setNotice(res.message);
      setDecisionNote('');
      const refreshed = await fetchAiProposalDetail(proposalId);
      setActiveProposal(refreshed);
      setReloadTick((t) => t + 1);
    } catch (err: unknown) {
      setError(err instanceof HttpClientError ? err.message : 'Không thể từ chối đề xuất AI.');
    } finally {
      setProcessingAction(null);
    }
  };

  const activeSchedules = schedules.filter(
    (s) => s.sessionStatus === 'scheduled' || s.sessionStatus === 'ongoing',
  );

  return (
    <div className="rp-stack">
      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>AI Agent điều phối đào tạo (LH14)</h2>
            <p className="rp-muted" style={{ marginTop: '0.25rem' }}>
              Quy tắc 15: Chỉ truy xuất dữ liệu theo quyền, đề xuất và so sánh phương án. Người phụ
              trách duyệt trực tiếp; hệ thống kiểm tra lại xung đột trước khi lưu và không tự công
              bố lịch hay duyệt công.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <span className="rp-status">Tổng: {summaryStats.total}</span>
            <span className="rp-status rp-status--warn">Chờ duyệt: {summaryStats.proposed}</span>
            <span className="rp-status rp-status--ok">Đã duyệt: {summaryStats.confirmed}</span>
            <span className="rp-status rp-status--danger">
              Chặn trùng: {summaryStats.conflictBlocked}
            </span>
          </div>
        </div>

        {notice && <div className="rp-alert rp-alert--ok">{notice}</div>}
        {error && <div className="rp-alert rp-alert--err">{error}</div>}

        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q.intent}
              type="button"
              className="rp-btn rp-btn--outline"
              onClick={() => {
                setPrompt(q.prompt);
                setIntentType(q.intent);
              }}
            >
              {q.label}
            </button>
          ))}
        </div>

        <form className="rp-form" onSubmit={(e) => void handleCreateProposal(e)}>
          <div className="rp-field">
            <label htmlFor="ai-prompt">Yêu cầu điều phối (tiếng Việt)</label>
            <textarea
              id="ai-prompt"
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Ví dụ: Giáo viên lớp IELTS-K12 bận buổi tối thứ 4, hãy so sánh phương án dạy thay và học bù..."
              required
            />
          </div>

          <div className="rp-form-grid">
            <div className="rp-field">
              <label htmlFor="ai-intent">Loại tác vụ (tự nhận diện nếu để trống)</label>
              <select
                id="ai-intent"
                value={intentType}
                onChange={(e) => setIntentType(e.target.value as '' | AiIntentType)}
              >
                <option value="">Tự động nhận diện từ câu tiếng Việt</option>
                <option value="term_reschedule">Tối ưu / đổi lịch cả kỳ</option>
                <option value="substitute_or_makeup">So sánh dạy thay / học bù</option>
                <option value="conflict_analysis">Giải thích xung đột lịch</option>
                <option value="leave_impact">Ảnh hưởng đơn nghỉ GV</option>
              </select>
            </div>

            <div className="rp-field">
              <label htmlFor="ai-class">Lớp học mục tiêu (tùy chọn)</label>
              <select
                id="ai-class"
                value={selectedClassId}
                onChange={(e) => setSelectedClassId(e.target.value)}
              >
                <option value="">Tất cả lớp trong phạm vi</option>
                {classes.map((c) => (
                  <option key={c.id} value={String(c.id)}>
                    {c.classCode} — {c.courseTitle}
                  </option>
                ))}
              </select>
            </div>

            <div className="rp-field">
              <label htmlFor="ai-schedule">Buổi học cần điều phối (tùy chọn)</label>
              <select
                id="ai-schedule"
                value={selectedScheduleId}
                onChange={(e) => setSelectedScheduleId(e.target.value)}
              >
                <option value="">Tự tìm buổi sắp tới</option>
                {activeSchedules.slice(0, 40).map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    {s.scheduleCode} ({s.classCode} · {s.eventDate} {s.timeSlot})
                  </option>
                ))}
              </select>
            </div>

            <div className="rp-field">
              <label htmlFor="ai-teacher">Giáo viên liên quan (tùy chọn)</label>
              <select
                id="ai-teacher"
                value={selectedTeacherId}
                onChange={(e) => setSelectedTeacherId(e.target.value)}
              >
                <option value="">Tất cả giáo viên</option>
                {teachers.map((t) => (
                  <option key={t.id} value={String(t.id)}>
                    {t.fullName}
                  </option>
                ))}
              </select>
            </div>

            <div className="rp-field">
              <label htmlFor="ai-start-date">Ngày bắt đầu (khi tối ưu cả kỳ)</label>
              <input
                id="ai-start-date"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
              />
            </div>
          </div>

          <div>
            <button type="submit" className="rp-btn rp-btn--primary" disabled={submitting}>
              {submitting ? 'AI đang phân tích & kiểm tra ràng buộc…' : 'Phân tích & tạo đề xuất'}
            </button>
          </div>
        </form>
      </div>

      {activeProposal && (
        <div className="rp-card rp-stack">
          <div className="rp-card__head" style={{ marginBottom: 0 }}>
            <div>
              <h3>
                Đề xuất <code>{activeProposal.proposalCode}</code> ·{' '}
                {INTENT_LABELS[activeProposal.intentType]}
              </h3>
              <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
                Yêu cầu: &ldquo;{activeProposal.promptText}&rdquo;
              </p>
            </div>
            <span className={STATUS_LABELS[activeProposal.status].cls}>
              {STATUS_LABELS[activeProposal.status].label}
            </span>
          </div>

          <div
            style={{
              padding: '0.85rem 1rem',
              border: '1px solid var(--border, #d8dee9)',
              borderRadius: '5px',
              background: 'var(--surface-soft, #f8fafc)',
            }}
          >
            <strong>Phân tích & giải thích phạm vi ảnh hưởng:</strong>
            <p style={{ marginTop: '0.35rem', lineHeight: 1.55 }}>
              {activeProposal.analysisSummary}
            </p>
          </div>

          {activeProposal.policyWarnings.length > 0 && (
            <div className="rp-alert rp-alert--err">
              {activeProposal.policyWarnings.map((w, idx) => (
                <div key={idx}>{w}</div>
              ))}
            </div>
          )}

          {activeProposal.status === 'proposed' && activeProposal.options.length > 0 && (
            <div className="rp-field">
              <label htmlFor="ai-decision-note">
                Ghi chú người duyệt (tùy chọn khi duyệt / lý do khi từ chối)
              </label>
              <input
                id="ai-decision-note"
                type="text"
                maxLength={255}
                value={decisionNote}
                onChange={(e) => setDecisionNote(e.target.value)}
                placeholder="Ví dụ: Đã trao đổi với giáo viên dạy thay và thông báo nhóm lớp"
              />
            </div>
          )}

          {activeProposal.options.length > 0 ? (
            <div className="rp-form-grid">
              {activeProposal.options.map((opt) => {
                const isSelected = activeProposal.selectedOptionId === opt.optionId;
                return (
                  <div
                    key={opt.optionId}
                    style={{
                      border: opt.recommended
                        ? '1.5px solid var(--navy, #1b365d)'
                        : '1px solid var(--border, #d8dee9)',
                      borderRadius: '5px',
                      padding: '0.9rem',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.5rem',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        gap: '0.5rem',
                        alignItems: 'center',
                      }}
                    >
                      <strong>{opt.title}</strong>
                      {opt.recommended && (
                        <span className="rp-status rp-status--ok">Khuyến nghị</span>
                      )}
                      {isSelected && <span className="rp-status">Đã chọn</span>}
                    </div>
                    <p className="rp-muted" style={{ fontSize: '0.9rem', lineHeight: 1.45 }}>
                      {opt.impactSummary}
                    </p>
                    <div style={{ fontSize: '0.88rem' }}>
                      <div>
                        <strong>Ưu điểm:</strong>
                      </div>
                      <ul style={{ margin: '0.2rem 0 0.4rem 1.1rem', padding: 0 }}>
                        {opt.pros.map((p, i) => (
                          <li key={i}>{p}</li>
                        ))}
                      </ul>
                      <div>
                        <strong>Lưu ý / Hạn chế:</strong>
                      </div>
                      <ul style={{ margin: '0.2rem 0 0 1.1rem', padding: 0 }}>
                        {opt.cons.map((c, i) => (
                          <li key={i}>{c}</li>
                        ))}
                      </ul>
                    </div>

                    {activeProposal.status === 'proposed' && (
                      <div style={{ marginTop: 'auto', paddingTop: '0.4rem' }}>
                        <button
                          type="button"
                          className="rp-btn rp-btn--primary"
                          disabled={processingAction !== null}
                          onClick={() => void handleConfirm(activeProposal.id, opt.optionId)}
                        >
                          {processingAction === `confirm:${opt.optionId}`
                            ? 'Đang kiểm tra trùng lịch & lưu…'
                            : 'Xác nhận áp dụng phương án này'}
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="rp-muted">
              Không có hành động thay đổi lịch khả dụng cho đề xuất này (hoặc buổi học đang bị
              khóa).
            </p>
          )}

          {activeProposal.status === 'proposed' && (
            <div>
              <button
                type="button"
                className="rp-btn rp-btn--outline"
                disabled={processingAction !== null}
                onClick={() => void handleReject(activeProposal.id)}
              >
                {processingAction === 'reject' ? 'Đang lưu…' : 'Từ chối đề xuất'}
              </button>
            </div>
          )}

          {activeProposal.executionResult && (
            <div
              style={{
                padding: '0.75rem 0.9rem',
                border: '1px solid var(--border, #d8dee9)',
                borderRadius: '5px',
                fontSize: '0.88rem',
              }}
            >
              <strong>Kết quả thực thi / kiểm tra lại:</strong>
              {activeProposal.decisionNote && (
                <div className="rp-muted" style={{ marginTop: '0.2rem' }}>
                  Ghi chú: {activeProposal.decisionNote}
                </div>
              )}
              <pre
                style={{
                  marginTop: '0.4rem',
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-word',
                  fontSize: '0.82rem',
                }}
              >
                {JSON.stringify(activeProposal.executionResult, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}

      <div className="rp-card rp-stack">
        <h3>Lịch sử điều phối của AI Agent</h3>
        {proposals.length === 0 ? (
          <p className="rp-muted">Chưa có đề xuất điều phối nào được ghi nhận.</p>
        ) : (
          <div className="rp-table-wrap">
            <table className="rp-table">
              <thead>
                <tr>
                  <th>Mã đề xuất</th>
                  <th>Loại tác vụ</th>
                  <th>Yêu cầu</th>
                  <th>Phương án</th>
                  <th>Trạng thái</th>
                  <th>Người tạo / Người duyệt</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {proposals.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <code>{item.proposalCode}</code>
                    </td>
                    <td>{INTENT_LABELS[item.intentType]}</td>
                    <td style={{ maxWidth: '280px' }}>{item.promptText}</td>
                    <td>{item.optionsCount}</td>
                    <td>
                      <span className={STATUS_LABELS[item.status].cls}>
                        {STATUS_LABELS[item.status].label}
                      </span>
                    </td>
                    <td>
                      <div>{item.createdByName}</div>
                      {item.decidedByName && (
                        <div className="rp-muted">Duyệt: {item.decidedByName}</div>
                      )}
                    </td>
                    <td>
                      <button
                        type="button"
                        className="rp-btn rp-btn--outline"
                        onClick={() => void handleInspect(item.id)}
                      >
                        Xem chi tiết
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
