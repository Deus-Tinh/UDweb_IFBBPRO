import { useEffect, useState } from 'react';
import { listDiscounts } from '../services/discounts';
import type { Discount } from '../types/discount';

export function useDiscounts(onDataChanged?: () => Promise<void>) {
  const [rows, setRows] = useState<Discount[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let cancelled = false;
    void listDiscounts()
      .then((items) => {
        if (!cancelled) setRows(items);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Không tải được ưu đãi.');
      });
    return () => {
      cancelled = true;
    };
  }, [revision]);
  function refresh() {
    setRows(null);
    setError('');
    setRevision((n) => n + 1);
    void onDataChanged?.();
  }
  async function submit(action: () => Promise<unknown>, message: string) {
    if (busy) return false;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await action();
      setNotice(message);
      refresh();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không xử lý được đề nghị.');
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { rows, busy, error, notice, refresh, submit };
}
