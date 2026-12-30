import { useEffect, useState } from 'react';

export function useTuitionRequests<T>(load: () => Promise<T>, onDataChanged?: () => Promise<void>) {
  const [rows, setRows] = useState<T | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let cancelled = false;
    void load()
      .then((items) => {
        if (!cancelled) setRows(items);
      })
      .catch((err) => {
        if (!cancelled)
          setError(err instanceof Error ? err.message : 'Không tải được dữ liệu học phí.');
      });
    return () => {
      cancelled = true;
    };
  }, [revision, load]);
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
