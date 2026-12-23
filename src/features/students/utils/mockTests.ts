export interface MockTestQuestion {
  id: string;
  prompt: string;
  options: string[];
  correctIndex: number;
  explanation: string;
}

export interface MockTestDefinition {
  id: string;
  title: string;
  level: string;
  durationMinutes: number;
  summary: string;
  questions: MockTestQuestion[];
}

export interface MockTestAttempt {
  id: string;
  testId: string;
  testTitle: string;
  score: number;
  total: number;
  percent: number;
  submittedAt: string;
}

export interface MockTestGradeResult {
  score: number;
  total: number;
  percent: number;
  details: Array<{
    questionId: string;
    selectedIndex: number | null;
    correctIndex: number;
    isCorrect: boolean;
  }>;
}

const HISTORY_STORAGE_KEY = 'ifbbpro_student_mock_test_history_v1';

export const MOCK_TESTS: MockTestDefinition[] = [
  {
    id: 'ielts-mini',
    title: 'IELTS Mini Placement',
    level: 'Band 5.0 – 7.5',
    durationMinutes: 8,
    summary: 'Kiểm tra nhanh ngữ pháp học thuật, từ vựng và cấu trúc câu Writing Task 2.',
    questions: [
      {
        id: 'iel-1',
        prompt: 'The number of international students enrolling in the program ___ risen sharply.',
        options: ['have', 'has', 'are', 'were'],
        correctIndex: 1,
        explanation: 'Chủ ngữ chính là "The number" (số ít), nên động từ đi kèm là "has".',
      },
      {
        id: 'iel-2',
        prompt: '___ the heavy rain, the outdoor workshop continued as scheduled.',
        options: ['Although', 'Because of', 'Despite', 'Unless'],
        correctIndex: 2,
        explanation: '"Despite" đi với cụm danh từ ("the heavy rain").',
      },
      {
        id: 'iel-3',
        prompt: 'Choose the closest synonym for "mitigate" in academic writing:',
        options: ['worsen', 'alleviate', 'ignore', 'expand'],
        correctIndex: 1,
        explanation: '"Mitigate" nghĩa là làm giảm nhẹ, đồng nghĩa với "alleviate".',
      },
      {
        id: 'iel-4',
        prompt: 'Had she revised earlier, she ___ a much higher band score.',
        options: ['will achieve', 'achieved', 'would have achieved', 'achieves'],
        correctIndex: 2,
        explanation: 'Đảo ngữ câu điều kiện loại 3 diễn tả giả thiết trái với quá khứ.',
      },
      {
        id: 'iel-5',
        prompt: 'A significant ___ of respondents preferred blended learning classes.',
        options: ['amount', 'proportion', 'number of money', 'quantity'],
        correctIndex: 1,
        explanation: '"A proportion of + danh từ đếm được số nhiều" dùng phổ biến trong Task 1.',
      },
      {
        id: 'iel-6',
        prompt: 'The policy aims to ___ equal access to digital education resources.',
        options: ['ensure', 'assure', 'insure', 'reassure'],
        correctIndex: 0,
        explanation: '"Ensure" nghĩa là đảm bảo điều gì xảy ra.',
      },
    ],
  },
  {
    id: 'toeic-part5',
    title: 'TOEIC Part 5–6 Quick Drill',
    level: '500 – 800+',
    durationMinutes: 6,
    summary: 'Luyện phản xạ từ loại, giới từ và liên từ thường gặp trong môi trường công sở.',
    questions: [
      {
        id: 'toe-1',
        prompt: 'Ms. Nguyen will review the quarterly budget ___ she returns from Da Nang.',
        options: ['once', 'during', 'despite', 'within'],
        correctIndex: 0,
        explanation: '"Once" (ngay khi) là liên từ nối 2 mệnh đề chỉ thời gian.',
      },
      {
        id: 'toe-2',
        prompt: 'All invoices must be submitted ___ the 25th of each month.',
        options: ['until', 'by', 'since', 'among'],
        correctIndex: 1,
        explanation: '"By + mốc thời gian" diễn tả hạn chót (trước hoặc chậm nhất vào ngày đó).',
      },
      {
        id: 'toe-3',
        prompt: 'The updated schedule was sent to all staff members for their ___.',
        options: ['approve', 'approved', 'approval', 'approvingly'],
        correctIndex: 2,
        explanation: 'Sau tính từ sở hữu "their" cần danh từ "approval".',
      },
      {
        id: 'toe-4',
        prompt: 'Mr. Tran works ___ with the academic team to coordinate mock exams.',
        options: ['close', 'closely', 'closeness', 'closer'],
        correctIndex: 1,
        explanation: 'Cần trạng từ "closely" bổ nghĩa cho động từ "works".',
      },
      {
        id: 'toe-5',
        prompt: 'Please notify the front desk if you need ___ assistance during registration.',
        options: ['add', 'addition', 'additional', 'additionally'],
        correctIndex: 2,
        explanation: 'Cần tính từ "additional" bổ nghĩa cho danh từ "assistance".',
      },
      {
        id: 'toe-6',
        prompt: 'The seminar room has been reserved ___ 9:00 a.m. to 11:30 a.m.',
        options: ['from', 'at', 'between', 'for'],
        correctIndex: 0,
        explanation: 'Cấu trúc "from ... to ..." chỉ khoảng thời gian bắt đầu đến kết thúc.',
      },
    ],
  },
  {
    id: 'comm-applied',
    title: 'Tiếng Anh Giao Tiếp Ứng Dụng',
    level: 'Cơ bản – Khá',
    durationMinutes: 5,
    summary: 'Tình huống hội thoại tự nhiên trong lớp học, phỏng vấn và giao tiếp công việc.',
    questions: [
      {
        id: 'com-1',
        prompt: 'What is the most polite way to ask someone to repeat a sentence?',
        options: [
          'Say it again!',
          'What?',
          'Could you say that again, please?',
          'You speak too fast.',
        ],
        correctIndex: 2,
        explanation: '"Could you say that again, please?" lịch sự và tự nhiên nhất.',
      },
      {
        id: 'com-2',
        prompt: 'A colleague says "Thanks a lot for your help!" — Best reply:',
        options: [
          'No problem, happy to help.',
          'Yes, I helped you.',
          'Give me a moment.',
          'Never mind, goodbye.',
        ],
        correctIndex: 0,
        explanation: '"No problem, happy to help." là cách đáp lại thân thiện và chuyên nghiệp.',
      },
      {
        id: 'com-3',
        prompt: 'If you want to clarify your point politely during a meeting:',
        options: [
          'Listen to me now.',
          'What I mean to say is...',
          'You are completely wrong.',
          'I do not care.',
        ],
        correctIndex: 1,
        explanation: '"What I mean to say is..." giúp giải thích lại ý một cách lịch sự.',
      },
      {
        id: 'com-4',
        prompt: 'How do you reschedule an appointment professionally?',
        options: [
          'I am not coming tomorrow.',
          'Could we move our meeting to Thursday afternoon instead?',
          'Forget tomorrow.',
          'Change it yourself.',
        ],
        correctIndex: 1,
        explanation: 'Đề xuất trực tiếp khung giờ thay thế với cấu trúc "Could we move ...?".',
      },
      {
        id: 'com-5',
        prompt: 'Choose the best phrase to politely interrupt a speaker:',
        options: [
          'Stop talking.',
          'Sorry to jump in, may I add a quick point?',
          'Wait outside.',
          'I will talk over you.',
        ],
        correctIndex: 1,
        explanation:
          '"Sorry to jump in, may I add a quick point?" là cách xin phép phát biểu chuẩn mực.',
      },
    ],
  },
];

export function gradeMockTest(
  test: MockTestDefinition,
  answers: Record<string, number>,
): MockTestGradeResult {
  const details = test.questions.map((q) => {
    const selectedIndex = Object.prototype.hasOwnProperty.call(answers, q.id)
      ? answers[q.id]
      : null;
    const isCorrect = selectedIndex === q.correctIndex;
    return {
      questionId: q.id,
      selectedIndex,
      correctIndex: q.correctIndex,
      isCorrect,
    };
  });

  const score = details.filter((d) => d.isCorrect).length;
  const total = test.questions.length;
  const percent = total > 0 ? Math.round((score / total) * 100) : 0;

  return { score, total, percent, details };
}

export function loadMockTestHistory(): MockTestAttempt[] {
  try {
    const raw = window.localStorage.getItem(HISTORY_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    return Array.isArray(parsed) ? (parsed as MockTestAttempt[]) : [];
  } catch {
    return [];
  }
}

export function saveMockTestAttempt(attempt: MockTestAttempt): MockTestAttempt[] {
  const next = [attempt, ...loadMockTestHistory()].slice(0, 12);
  try {
    window.localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage quota or private-mode restrictions.
  }
  return next;
}
