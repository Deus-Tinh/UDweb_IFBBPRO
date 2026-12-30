import { useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import {
  getRemainingBalance,
  type TuitionInvoiceRow,
  type RefundRequestRow,
} from '@/features/auth';
import { SHADCN_SPRING } from '@/shared/components';
import { useDiscounts } from '../hooks/useDiscounts';
import { requestDiscount, decideDiscount } from '../services/discounts';
import { categories, type Discount, type Decision } from '../types/discount';
import { money } from '../utils/preview';
import { DiscountForm } from './DiscountForm';
import './discounts.css';

type Props =
  | { mode: 'student'; onDataChanged?: never }
  | { mode: 'admin'; onDataChanged: () => Promise<void> }
  | {
      mode: 'staff';
      invoices: TuitionInvoiceRow[];
      refunds: RefundRequestRow[];
      onDataChanged: () => Promise<void>;
    };

const statusLabels = { pending: 'Chờ duyệt', approved: 'Đã duyệt', rejected: 'Đã từ chối' };
function DecisionActions({
  item,
  busy,
  onDecide,
}: {
  item: Discount;
  busy: boolean;
  onDecide: (decision: Decision, note: string) => void;
}) {
  const [note, setNote] = useState('');
  return (
    <div className="discount-line">
      <input
        className="rp-input-sm"
        aria-label={'Ghi chú nội bộ cho ' + item.invoiceCode}
        placeholder="Ghi chú nội bộ (nếu có)"
        maxLength={255}
        disabled={busy}
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <button
        className="rp-btn rp-btn--primary discount-submit"
        disabled={busy}
        onClick={() => onDecide('approved', note)}
      >
        Duyệt giảm {money(item.computedAmount)}
      </button>
      <button
        className="rp-btn rp-btn--outline"
        disabled={busy}
        onClick={() => onDecide('rejected', note)}
      >
        Từ chối
      </button>
    </div>
  );
}

export function TuitionDiscountsPanel(props: Props) {
  const { mode } = props;
  const { rows, busy, error, notice, refresh, submit } = useDiscounts(props.onDataChanged);
  const [history, setHistory] = useState(false);
  const reduced = useReducedMotion();
  const pending = new Set(
    rows?.filter((row) => row.status === 'pending').map((row) => row.invoiceId),
  );
  const visible = rows?.filter((row) =>
    mode === 'student'
      ? row.status === 'approved'
      : history
        ? row.status !== 'pending'
        : row.status === 'pending',
  );
  const blockedRefunds = new Set(
    mode === 'staff'
      ? props.refunds.filter((r) => r.status !== 'rejected').map((r) => r.invoiceId)
      : [],
  );
  return (
    <section className="rp-card rp-stack discounts">
      <div className="discount-line">
        <h2>{mode === 'student' ? 'Ưu đãi đã áp dụng' : 'Miễn giảm và học bổng'}</h2>
        {mode !== 'student' && (
          <button
            className="rp-btn rp-btn--sm rp-btn--outline"
            disabled={busy || (!rows && !error)}
            onClick={refresh}
          >
            Làm mới
          </button>
        )}
      </div>
      {notice && (
        <div className="rp-alert rp-alert--success" role="status">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="rp-alert rp-alert--error">
          {error}{' '}
          {mode === 'student' && (
            <button className="rp-btn rp-btn--outline" onClick={refresh}>
              Thử lại
            </button>
          )}
        </div>
      )}
      {!rows && !error && <p role="status">Đang tải ưu đãi…</p>}
      {mode === 'staff' && rows && (
        <DiscountForm
          invoices={props.invoices.filter(
            (inv) =>
              getRemainingBalance(inv) > 0 && !pending.has(inv.id) && !blockedRefunds.has(inv.id),
          )}
          busy={busy}
          onRequest={(body) =>
            submit(
              () => requestDiscount(body),
              'Đã gửi đề nghị. Học phí sẽ thay đổi khi Admin duyệt.',
            )
          }
        />
      )}
      {rows && mode !== 'student' && (
        <div className="discount-tabs" role="group" aria-label="Lọc đề nghị">
          {['Chờ duyệt (' + pending.size + ')', 'Lịch sử'].map((label, i) => (
            <button
              key={i}
              aria-pressed={history === Boolean(i)}
              onClick={() => setHistory(Boolean(i))}
            >
              {history === Boolean(i) && (
                <motion.span
                  layoutId="discount-filter"
                  transition={reduced ? { duration: 0 } : SHADCN_SPRING}
                />
              )}
              {label}
            </button>
          ))}
        </div>
      )}
      {visible?.length === 0 && (
        <div className="rp-empty-box">
          {mode === 'student'
            ? 'Chưa có ưu đãi đã áp dụng.'
            : history
              ? 'Chưa có đề nghị đã xử lý.'
              : 'Không có đề nghị chờ duyệt.'}
        </div>
      )}
      {visible?.map((item) => (
        <article key={item.id} className="discount-row">
          <div className="discount-line">
            <h3>
              {categories[item.discountCategory]}{' '}
              {item.discountType === 'percent' && ' · ' + item.discountValue + '%'}
            </h3>
            <strong className={'discount-status ' + item.status}>
              {statusLabels[item.status]}
            </strong>
          </div>
          <div>
            {item.invoiceCode}
            {mode !== 'student' && ' · ' + item.studentName} · {item.createdAt}
          </div>
          <div className="discount-preview">
            <span>
              Học phí trước giảm <strong>{money(item.amountDueBefore)}</strong>
            </span>
            <span>
              {item.status === 'approved' ? 'Đã giảm' : 'Đề nghị giảm'}{' '}
              <strong>{money(item.computedAmount)}</strong>
            </span>
            <span>
              {item.status === 'approved' ? 'Học phí sau giảm' : 'Học phí dự kiến'}{' '}
              <strong>{money(item.amountDueAfter)}</strong>
            </span>
          </div>
          {mode !== 'student' && item.reason && <div>Lý do đề nghị: {item.reason}</div>}
          {mode !== 'student' && item.decisionNote && (
            <div>Ghi chú nội bộ: {item.decisionNote}</div>
          )}
          {mode === 'admin' && item.status === 'pending' && (
            <DecisionActions
              item={item}
              busy={busy}
              onDecide={(decision, note) =>
                void submit(
                  () => decideDiscount(item.id, decision, note),
                  statusLabels[decision] + ' đề nghị cho phiếu ' + item.invoiceCode + '.',
                )
              }
            />
          )}
        </article>
      ))}
    </section>
  );
}
