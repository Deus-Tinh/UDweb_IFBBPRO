import { gradeMockTest, MOCK_TESTS } from '../utils/mockTests';

export function verifyMockTests(): void {
  const assert = (cond: boolean, message: string) => {
    if (!cond) {
      throw new Error(`mockTests assertion failed: ${message}`);
    }
  };

  assert(MOCK_TESTS.length >= 3, 'Should provide at least 3 mock tests');

  const ielts = MOCK_TESTS[0];
  const allCorrectAnswers = Object.fromEntries(ielts.questions.map((q) => [q.id, q.correctIndex]));
  const fullScore = gradeMockTest(ielts, allCorrectAnswers);
  assert(fullScore.score === ielts.questions.length, 'Expected full score for all-correct answers');
  assert(fullScore.percent === 100, 'Expected 100% for all-correct answers');

  const emptyScore = gradeMockTest(ielts, {});
  assert(emptyScore.score === 0, 'Expected 0 score for empty answers');
  assert(emptyScore.percent === 0, 'Expected 0% for empty answers');
}
