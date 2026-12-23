import { useState } from 'react';
import { requestClassSchedule } from '../services/generation';
import type { ClassSchedulePlan, GenerationRequest } from '../types/generation';

export function useGeneration(onSaved: (classId: number) => void) {
  const [preview, setPreview] = useState<{ input: GenerationRequest; plan: ClassSchedulePlan }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  function clearPreview() {
    setPreview(undefined);
    setError('');
  }

  async function run(input: GenerationRequest, plan?: ClassSchedulePlan) {
    if (busy) return;
    if (!input.weekdays.length) {
      setError('Chọn ít nhất một ngày học trong tuần.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const result = await requestClassSchedule(input, plan);
      setPreview({ input, plan: result });
      if (plan) onSaved(result.classId);
    } catch (err) {
      setPreview(undefined);
      setError(err instanceof Error ? err.message : 'Không thể tạo lịch. Vui lòng thử lại.');
    } finally {
      setBusy(false);
    }
  }

  return {
    plan: preview?.plan,
    busy,
    error,
    clearPreview,
    preview: (input: GenerationRequest) => run(input),
    confirm: () => preview && run(preview.input, preview.plan),
  };
}
