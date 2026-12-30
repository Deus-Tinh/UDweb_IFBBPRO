import { useState } from 'react';
import { getRemainingBalance, type TuitionInvoiceRow } from '@/features/auth';
import { categories, type DiscountRequest } from '../types/discount';
import { previewDiscount, money } from '../utils/preview';

interface Props {
  invoices: TuitionInvoiceRow[];
  busy: boolean;
  onRequest: (body: DiscountRequest) => Promise<boolean>;
}
export function DiscountForm({ invoices, busy, onRequest }: Props) {
  const [invoiceId, setInvoiceId] = useState(0);
  const [category, setCategory] = useState<DiscountRequest['discountCategory']>('scholarship');
  const [type, setType] = useState<DiscountRequest['discountType']>('percent');
  const [value, setValue] = useState('');
  const [reason, setReason] = useState('');
  const invoice = invoices.find((row) => row.id === invoiceId);
  const remaining = invoice ? getRemainingBalance(invoice) : 0;
  const preview = invoice && previewDiscount(invoice.amountDue, remaining, type, Number(value));
  if (!invoices.length)
    return <p className="rp-muted">Không có phiếu thu đủ điều kiện để lập đề nghị.</p>;
  return (
    <form
      className="rp-form-grid"
      onSubmit={async (e) => {
        e.preventDefault();
        if (!invoice || !preview || busy || !reason.trim()) return;
        if (
          await onRequest({
            invoiceId,
            discountCategory: category,
            discountType: type,
            discountValue: Number(value),
            reason: reason.trim(),
          })
        ) {
          setInvoiceId(0);
          setReason('');
          setValue('');
        }
      }}
    >
      <label className="rp-field">
        Phiếu thu
        <select
          disabled={busy}
          required
          value={invoice?.id ?? ''}
          onChange={(e) => setInvoiceId(Number(e.target.value))}
        >
          <option value="">Chọn phiếu còn công nợ</option>
          {invoices.map((row) => (
            <option key={row.id} value={row.id}>
              {row.invoiceCode} · {row.studentName} ({row.classCode}) · Nợ{' '}
              {money(getRemainingBalance(row))}
            </option>
          ))}
        </select>
      </label>
      <label className="rp-field">
        Diện ưu đãi
        <select
          disabled={busy}
          value={category}
          onChange={(e) => setCategory(e.target.value as typeof category)}
        >
          {Object.entries(categories).map(([id, name]) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <label className="rp-field">
        Cách tính
        <select
          disabled={busy}
          value={type}
          onChange={(e) => {
            setType(e.target.value as typeof type);
            setValue('');
          }}
        >
          <option value="percent">Tỷ lệ trên học phí hiện tại</option>
          <option value="fixed">Số tiền cố định</option>
        </select>
      </label>
      <label className="rp-field">
        {type === 'percent' ? 'Tỷ lệ (%)' : 'Số tiền (đồng)'}
        <input
          disabled={busy}
          required
          type="number"
          min="1"
          max={type === 'percent' ? 100 : remaining || undefined}
          step="1"
          value={value}
          onChange={(e) => setValue(e.target.value)}
        />
      </label>
      <div className="rp-field--full discount-preview" aria-live="polite">
        {preview ? (
          <>
            <span>
              Giảm <strong>{money(preview.amount)}</strong>
            </span>
            <span>
              Học phí sau giảm <strong>{money(preview.after)}</strong>
            </span>
            <span>
              Còn nợ <strong>{money(preview.balance)}</strong>
            </span>
          </>
        ) : invoice && value ? (
          'Mức giảm phải là số nguyên dương, tối đa 100% và tương ứng từ 1 đồng đến ' +
          money(remaining) +
          '.'
        ) : (
          'Chọn phiếu và nhập mức giảm để xem trước học phí.'
        )}
      </div>
      <label className="rp-field rp-field--full">
        Lý do đề nghị
        <input
          required
          disabled={busy}
          maxLength={255}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </label>
      <div>
        <button
          className="rp-btn rp-btn--primary discount-submit"
          disabled={busy || !preview || !reason.trim()}
        >
          Gửi Admin duyệt
        </button>
      </div>
    </form>
  );
}
