import { useEffect, useState } from 'react';

export function useCatalog<T>(fetchData: () => Promise<T>) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let cancelled = false;
    void fetchData()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Không tải được danh mục.');
      });
    return () => {
      cancelled = true;
    };
  }, [fetchData, revision]);

  function reload() {
    setData(undefined);
    setError('');
    setRevision((value) => value + 1);
  }

  return { data, error, reload };
}
