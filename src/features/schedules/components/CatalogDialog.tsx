import { useEffect, useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import './catalog.css';

interface CatalogDialogProps {
  title: string;
  children: ReactNode;
  confirmLabel?: string;
  onCancel: () => void;
  onSave: (form: FormData) => Promise<void>;
}

export function CatalogDialog({
  title,
  children,
  confirmLabel,
  onCancel,
  onSave,
}: CatalogDialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setError('');
    try {
      await onSave(new FormData(event.currentTarget));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể lưu dữ liệu.');
      setSaving(false);
    }
  }

  return (
    <dialog
      className="rbac-card sc-dialog"
      ref={dialog}
      aria-labelledby="catalog-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!saving) onCancel();
      }}
    >
      <form onSubmit={(event) => void submit(event)}>
        <fieldset disabled={saving} className="rbac-form">
          <h2 id="catalog-title">{title}</h2>
          {children}
          {error && (
            <p className="rbac-alert rbac-alert--error" role="alert">
              {error}
            </p>
          )}
          <div className="sc-actions">
            <button type="button" className="rbac-btn rbac-btn--outline" onClick={onCancel}>
              Hủy
            </button>
            <button
              type="submit"
              className={`rbac-btn rbac-btn--${confirmLabel ? 'danger' : 'primary'}`}
            >
              {saving ? 'Đang lưu…' : (confirmLabel ?? 'Lưu')}
            </button>
          </div>
        </fieldset>
      </form>
    </dialog>
  );
}
