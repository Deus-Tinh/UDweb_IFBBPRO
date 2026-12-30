import { useState } from 'react';
import { useTuitionRequests } from '../hooks/useTuitionRequests';
import { listVoids, requestVoid, decideVoid } from '../services/paymentVoids';
import { money } from '../utils/preview';
import './discounts.css';

const labels = { approved: 'Đã hủy', pending: 'Chờ duyệt', rejected: 'Đã từ chối' };
type Props = { mode: 'staff' | 'admin'; onDataChanged: () => Promise<void> };

export function PaymentVoidsPanel({ mode, onDataChanged }: Props) {
  const { rows, busy, notice, error, submit, refresh } = useTuitionRequests(
    listVoids,
    onDataChanged,
  );
  const [selected, setSelected] = useState('');
  const [reason, setReason] = useState('');
  const [filter, setFilter] = useState('');
  const [history, setHistory] = useState(false);
  const [notes, setNotes] = useState<Record<number, string>>({});
  const receipts =
    rows?.receipts.filter((r) =>
      [r.referenceCode, r.invoiceCode, r.studentName]
        .join(' ')
        .toLowerCase()
        .includes(filter.trim().toLowerCase()),
    ) ?? [];
  const receipt = receipts.find((r) => String(r.paymentId) === selected);
  const pending = rows?.requests.filter((r) => r.status === 'pending') ?? [];
  const items = history ? (rows?.requests.filter((r) => r.status !== 'pending') ?? []) : pending;
  return (
    <section className="rp-card rp-stack discounts payment-voids">
      <div className="discount-line">
        <h2>Hủy phiếu thu sai</h2>
        <button
          type="button"
          className="rp-btn rp-btn--outline rp-btn--sm"
          disabled={busy}
          onClick={refresh}
        >
          Làm mới
        </button>
      </div>
      <p className="rp-muted">
        Khi Admin duyệt, công nợ tăng lại bằng số tiền của lần thu đã chọn. Phiếu gốc vẫn được lưu.
        Nếu cần trả tiền cho học viên, dùng quy trình hoàn phí.
      </p>
      {notice && (
        <div role="status" className="rp-alert rp-alert--success">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="rp-alert rp-alert--error">
          {error}
        </div>
      )}
      {!rows && !error && <p role="status">Đang tải phiếu thu…</p>}
      {rows &&
        mode === 'staff' &&
        (rows.receipts.length ? (
          <form
            className="rp-form-grid"
            onSubmit={async (e) => {
              e.preventDefault();
              if (!receipt || !reason.trim() || busy) return;
              if (
                await submit(
                  () => requestVoid(receipt.paymentId, reason),
                  'Đã gửi đề nghị hủy. Số tiền đã thu chưa thay đổi.',
                )
              ) {
                setSelected('');
                setReason('');
                setFilter('');
                setHistory(false);
              }
            }}
          >
            <label className="rp-field">
              Tìm phiếu thu
              <input
                type="search"
                placeholder="Mã giao dịch, hóa đơn hoặc học viên"
                value={filter}
                disabled={busy}
                onChange={(e) => {
                  setFilter(e.target.value);
                  setSelected('');
                }}
              />
            </label>
            <label className="rp-field">
              Giao dịch cần hủy
              <select
                required
                disabled={busy}
                value={selected}
                onChange={(e) => setSelected(e.target.value)}
              >
                <option value="">
                  {receipts.length ? 'Chọn một lần thu' : 'Không có kết quả'}
                </option>
                {receipts.map((r) => (
                  <option key={r.paymentId} value={r.paymentId}>
                    {r.referenceCode ?? '#' + r.paymentId} · {r.invoiceCode} · {r.studentName} ·{' '}
                    {money(r.amount)}
                  </option>
                ))}
              </select>
            </label>
            {receipt && (
              <div className="discount-preview rp-field--full" aria-live="polite">
                {receipt.studentName} · {receipt.transactedAt} · Công nợ tăng thêm{' '}
                <strong>{money(receipt.amount)}</strong>
              </div>
            )}
            <label className="rp-field rp-field--full">
              Lý do hủy phiếu
              <input
                maxLength={255}
                required
                disabled={busy}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Ghi rõ sai sót của lần thu này"
              />
            </label>
            <div>
              <button
                className="rp-btn rp-btn--primary"
                disabled={!receipt || !reason.trim() || busy}
              >
                Gửi đề nghị hủy
              </button>
            </div>
          </form>
        ) : (
          <p>Không có phiếu thu đủ điều kiện đề nghị hủy.</p>
        ))}
      {rows && (
        <>
          <div className="discount-line">
            {['Chờ duyệt (' + pending.length + ')', 'Lịch sử'].map((label, i) => (
              <button
                key={label}
                className={
                  'rp-btn rp-btn--sm ' +
                  (history === Boolean(i) ? 'rp-btn--primary' : 'rp-btn--outline')
                }
                aria-pressed={history === Boolean(i)}
                onClick={() => setHistory(Boolean(i))}
              >
                {label}
              </button>
            ))}
          </div>
          {!items.length && (
            <div className="rp-empty-box">
              {history ? 'Chưa có đề nghị đã xử lý.' : 'Không có đề nghị hủy đang chờ.'}
            </div>
          )}
          {items.map((item) => (
            <article className="discount-row" key={item.id}>
              <div className="discount-line">
                <h3>
                  {item.studentName} · {money(item.amount)}
                </h3>
                <strong className={'discount-status ' + item.status}>{labels[item.status]}</strong>
              </div>
              <div>
                Hóa đơn {item.invoiceCode} · Giao dịch {item.referenceCode ?? '#' + item.paymentId}{' '}
                · {item.transactedAt}
              </div>
              <div>
                {item.requestedBy} đề nghị lúc {item.createdAt} · {item.reason}
              </div>
              {item.decidedBy && (
                <div>
                  {item.decidedBy} xử lý lúc {item.decidedAt}
                  {item.decisionNote && ' · ' + item.decisionNote}
                </div>
              )}
              {mode === 'admin' && !history && (
                <div className="discount-line">
                  <input
                    className="rp-input-sm"
                    aria-label={'Ghi chú hủy phiếu ' + item.invoiceCode}
                    placeholder="Ghi chú quyết định (nếu có)"
                    disabled={busy}
                    maxLength={255}
                    value={notes[item.id] ?? ''}
                    onChange={(e) => setNotes({ ...notes, [item.id]: e.target.value })}
                  />
                  {(['approved', 'rejected'] as const).map((decision) => (
                    <button
                      key={decision}
                      disabled={busy}
                      className={
                        'rp-btn ' + (decision === 'approved' ? 'rp-btn--danger' : 'rp-btn--outline')
                      }
                      onClick={() => {
                        if (
                          decision === 'approved' &&
                          !window.confirm(
                            'Hủy lần thu ' +
                              money(item.amount) +
                              ' của ' +
                              item.studentName +
                              ' trên hóa đơn ' +
                              item.invoiceCode +
                              '? Công nợ sẽ tăng tương ứng.',
                          )
                        )
                          return;
                        void submit(
                          () => decideVoid(item.id, decision, notes[item.id] ?? ''),
                          labels[decision] + ' · ' + item.invoiceCode,
                        );
                      }}
                    >
                      {decision === 'approved' ? 'Duyệt hủy ' + money(item.amount) : 'Từ chối'}
                    </button>
                  ))}
                </div>
              )}
            </article>
          ))}
        </>
      )}
    </section>
  );
}
