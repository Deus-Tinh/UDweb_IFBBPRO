import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, CheckCircle, Clock } from '@phosphor-icons/react';
import {
  gradeMockTest,
  loadMockTestHistory,
  MOCK_TESTS,
  saveMockTestAttempt,
} from '@/features/students/utils/mockTests';
import type {
  MockTestAttempt,
  MockTestDefinition,
  MockTestGradeResult,
} from '@/features/students/utils/mockTests';

function formatCountdown(totalSeconds: number): string {
  const safe = Math.max(0, totalSeconds);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function StudentMockTestView() {
  const [activeTest, setActiveTest] = useState<MockTestDefinition | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [result, setResult] = useState<MockTestGradeResult | null>(null);
  const [history, setHistory] = useState<MockTestAttempt[]>(() => loadMockTestHistory());

  const finalizeAttempt = useCallback(
    (test: MockTestDefinition, currentAnswers: Record<string, number>) => {
      const graded = gradeMockTest(test, currentAnswers);
      setResult(graded);
      const saved = saveMockTestAttempt({
        id: `${test.id}-${Date.now()}`,
        testId: test.id,
        testTitle: test.title,
        score: graded.score,
        total: graded.total,
        percent: graded.percent,
        submittedAt: new Date().toLocaleString('vi-VN'),
      });
      setHistory(saved);
    },
    [],
  );

  useEffect(() => {
    if (!activeTest || result !== null) return;
    if (secondsLeft <= 0) {
      const doneTimer = window.setTimeout(() => {
        finalizeAttempt(activeTest, answers);
      }, 0);
      return () => window.clearTimeout(doneTimer);
    }
    const timer = window.setTimeout(() => {
      setSecondsLeft((prev) => prev - 1);
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [activeTest, result, secondsLeft, answers, finalizeAttempt]);

  const startTest = (test: MockTestDefinition) => {
    setActiveTest(test);
    setAnswers({});
    setResult(null);
    setSecondsLeft(test.durationMinutes * 60);
  };

  if (activeTest) {
    return (
      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>{activeTest.title}</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              {activeTest.level} • {activeTest.questions.length} câu hỏi trắc nghiệm
            </p>
          </div>
          <div className="rp-row-actions">
            {result === null && (
              <span className="rp-tag">
                <Clock size={14} weight="bold" aria-hidden="true" />
                <span>{formatCountdown(secondsLeft)}</span>
              </span>
            )}
            <button
              type="button"
              className="rp-btn rp-btn--outline rp-btn--sm"
              onClick={() => {
                setActiveTest(null);
                setResult(null);
              }}
            >
              <ArrowLeft size={14} weight="bold" aria-hidden="true" />
              <span>Danh sách đề</span>
            </button>
          </div>
        </div>

        {result && (
          <div className="rp-alert rp-alert--success" role="status">
            <CheckCircle
              size={16}
              weight="bold"
              style={{ verticalAlign: 'middle', marginRight: 6 }}
            />
            Kết quả:{' '}
            <strong>
              {result.score}/{result.total}
            </strong>{' '}
            câu đúng ({result.percent}%). Lịch sử làm bài đã được lưu trên trình duyệt.
          </div>
        )}

        <div className="rp-stack">
          {activeTest.questions.map((q, idx) => {
            const detail = result?.details.find((d) => d.questionId === q.id);
            return (
              <div
                key={q.id}
                className="rp-course-card"
                style={{ backgroundColor: '#ffffff', gap: '0.6rem' }}
              >
                <strong>
                  Câu {idx + 1}. {q.prompt}
                </strong>
                <div className="rp-stack" style={{ gap: '0.45rem' }}>
                  {q.options.map((opt, optIdx) => {
                    const isSelected = answers[q.id] === optIdx;
                    let cls = 'rp-quiz-option';
                    if (result) {
                      if (optIdx === q.correctIndex) cls += ' is-correct';
                      else if (isSelected && optIdx !== q.correctIndex) cls += ' is-wrong';
                    } else if (isSelected) {
                      cls += ' is-selected';
                    }
                    return (
                      <button
                        key={optIdx}
                        type="button"
                        className={cls}
                        disabled={result !== null}
                        onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: optIdx }))}
                      >
                        {String.fromCharCode(65 + optIdx)}. {opt}
                      </button>
                    );
                  })}
                </div>
                {result && (
                  <p
                    className="rp-muted"
                    style={{ color: detail?.isCorrect ? '#166534' : '#991b1b' }}
                  >
                    <strong>Giải thích:</strong> {q.explanation}
                  </p>
                )}
              </div>
            );
          })}
        </div>

        <div className="rp-row-actions">
          {result === null ? (
            <button
              type="button"
              className="rp-btn rp-btn--primary"
              onClick={() => finalizeAttempt(activeTest, answers)}
            >
              Nộp bài &amp; Xem đáp án
            </button>
          ) : (
            <button
              type="button"
              className="rp-btn rp-btn--primary"
              onClick={() => startTest(activeTest)}
            >
              Làm lại bài thi này
            </button>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="rp-stack">
      <div className="rp-card rp-stack">
        <div className="rp-card__head" style={{ marginBottom: 0 }}>
          <div>
            <h2>Phòng Thi thử Trực tuyến (Mini-Test)</h2>
            <p className="rp-muted" style={{ marginTop: '0.2rem' }}>
              Luyện tập nhanh có đồng hồ đếm ngược, chấm điểm và giải thích đáp án ngay trên trình
              duyệt (lịch sử lưu tại thiết bị của bạn).
            </p>
          </div>
          <span className="rp-tag">{MOCK_TESTS.length} bộ đề</span>
        </div>

        <div className="rp-three-col">
          {MOCK_TESTS.map((test) => (
            <div key={test.id} className="rp-course-card">
              <div className="rp-stack" style={{ gap: '0.4rem' }}>
                <div className="rp-course-card__head">
                  <span className="rp-tag">{test.level}</span>
                  <span className="rp-muted">{test.durationMinutes} phút</span>
                </div>
                <h3>{test.title}</h3>
                <p className="rp-muted">{test.questions.length} câu trắc nghiệm</p>
                <p className="rp-muted">{test.summary}</p>
              </div>
              <button
                type="button"
                className="rp-btn rp-btn--primary rp-btn--sm"
                onClick={() => startTest(test)}
              >
                Bắt đầu làm bài
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="rp-card rp-stack">
        <h3>Lịch sử làm bài gần đây ({history.length})</h3>
        {history.length === 0 ? (
          <div className="rp-empty-box">Bạn chưa hoàn thành bài thi thử nào.</div>
        ) : (
          <div className="rp-list-card">
            {history.map((att) => (
              <div key={att.id} className="rp-list-row">
                <div className="rp-list-row__main">
                  <div className="rp-list-row__title">
                    <span>{att.testTitle}</span>
                  </div>
                  <span className="rp-muted">Nộp lúc: {att.submittedAt}</span>
                </div>
                <span
                  className={`rp-status ${att.percent >= 70 ? 'rp-status--ok' : 'rp-status--warn'}`}
                >
                  {att.score}/{att.total} ({att.percent}%)
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
