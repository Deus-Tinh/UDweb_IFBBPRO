import {
  BRAND_CONTACT,
  EXAM_SCHEDULES,
  FEATURED_ANNOUNCEMENTS,
  FEATURED_COURSES,
} from '@/layouts/static/data/portalData';
import type {
  AnnouncementItem,
  ExamScheduleItem,
  PortalCourseItem,
} from '@/layouts/static/data/portalData';

export interface PortalRichSection {
  heading: string;
  paragraphs?: readonly string[];
  bullets?: readonly string[];
}

export interface PortalExamDetailItem extends ExamScheduleItem {
  registrationDeadline: string;
  examFee: number;
  formatLabel: string;
  targetGroup: string;
  resultRelease: string;
  examTypeTag: string;
  descriptionSections: readonly PortalRichSection[];
  checklist: readonly string[];
}

export interface PortalCourseCohort {
  classCode: string;
  scheduleDays: string;
  timeSlot: string;
  startDate: string;
  campus: string;
  seatsLeft: number;
  status: 'open' | 'almost_full' | 'upcoming';
}

export interface PortalCourseDetailItem extends PortalCourseItem {
  updatedAt: string;
  targetAudience: string;
  outcomeLabel: string;
  curriculum: readonly string[];
  benefits: readonly string[];
  cohorts: readonly PortalCourseCohort[];
  relatedDocuments: readonly { code: string; title: string; format: string; sizeLabel: string }[];
}

export type DocumentCategory =
  'Tất cả' | 'IELTS' | 'TOEIC' | 'VSTEP' | 'Giao tiếp' | 'Nhật - Hàn - Trung' | 'Biểu mẫu học vụ';

export interface PortalDocumentItem {
  id: number;
  code: string;
  title: string;
  category: Exclude<DocumentCategory, 'Tất cả'>;
  fileType: 'PDF' | 'DOCX' | 'ZIP' | 'MP3';
  sizeLabel: string;
  downloadsCount: number;
  updatedAt: string;
  description: string;
  accessLevel: 'public' | 'student_only';
  thumbnailUrl: string;
}

export interface PortalAnnouncementDetailItem extends AnnouncementItem {
  author: string;
  readTimeLabel: string;
  isFeatured: boolean;
  sections: readonly PortalRichSection[];
}

export interface PortalInstructorItem {
  id: string;
  name: string;
  title: string;
  specialty: string;
  credentials: string;
  experienceYears: string;
  initials: string;
}

export interface PortalAboutPillar {
  id: string;
  code: string;
  title: string;
  description: string;
}

export interface PortalFaqItem {
  id: string;
  category: 'Tuyển sinh' | 'Khóa học & Lịch học' | 'Lịch thi & Kết quả' | 'Học phí & Bảo lưu';
  question: string;
  answer: string;
}

export interface PortalSupportGuideStep {
  step: string;
  title: string;
  description: string;
}

export interface PortalCampusLocation {
  id: string;
  code: string;
  name: string;
  address: string;
  phone: string;
  hours: string;
  facilities: readonly string[];
}

export const EXAM_STATUS_LABELS: Record<ExamScheduleItem['registrationStatus'], string> = {
  open: 'Đang mở đăng ký',
  closing_soon: 'Sắp đóng sổ',
  upcoming: 'Sắp diễn ra',
  closed: 'Đã đóng',
};

export const PORTAL_EXAMS: readonly PortalExamDetailItem[] = [
  {
    ...EXAM_SCHEDULES[0],
    registrationDeadline: '18/12/2026',
    examFee: 350000,
    formatLabel: 'Thi trên máy tính (Listening, Reading, Writing) + Speaking 1-1',
    targetGroup: 'Học viên ôn luyện IELTS và thí sinh cần kiểm tra năng lực thực tế',
    resultRelease: 'Sau 02 ngày làm việc qua email và tài khoản học viên',
    examTypeTag: 'IELTS',
    descriptionSections: [
      {
        heading: '1. Mục đích kỳ thi',
        paragraphs: [
          'Kỳ thi thử IELTS Academic 4 kỹ năng giúp thí sinh trải nghiệm quy trình khảo thí chuẩn hóa trên máy tính, kiểm soát áp lực thời gian và đánh giá sát năng lực hiện tại trước kỳ thi chính thức.',
        ],
      },
      {
        heading: '2. Cấu trúc bài thi',
        bullets: [
          'Listening: 30 phút (4 phần, 40 câu hỏi) trên hệ thống tai nghe chống ồn.',
          'Reading: 60 phút (3 bài đọc học thuật, 40 câu hỏi).',
          'Writing: 60 phút (Task 1 biểu đồ và Task 2 bài luận học thuật).',
          'Speaking: 11–14 phút phỏng vấn trực tiếp 1-1 với giảng viên chấm thi.',
        ],
      },
      {
        heading: '3. Quy định phòng thi & nhận kết quả',
        bullets: [
          'Có mặt trước giờ thi tối thiểu 20 phút để kiểm tra danh sách và niêm phong thiết bị.',
          'Mang theo CCCD hoặc thẻ sinh viên còn hiệu lực để đối chiếu thông tin dự thi.',
          'Phiếu đánh giá chi tiết từng tiêu chí chấm Writing và Speaking gửi sau 48 giờ làm việc.',
        ],
      },
    ],
    checklist: [
      'CCCD / Thẻ sinh viên bản gốc',
      'Xác nhận mã ca thi từ phòng Khảo thí',
      'Có mặt tại Phòng Lab 201 trước 07:40',
    ],
  },
  {
    ...EXAM_SCHEDULES[1],
    registrationDeadline: '24/12/2026',
    examFee: 250000,
    formatLabel: 'Trắc nghiệm Nghe - Đọc trên giấy chuẩn 200 câu',
    targetGroup: 'Sinh viên xét chuẩn đầu ra và học viên TOEIC mục tiêu 500–850+',
    resultRelease: 'Sau 02 ngày làm việc',
    examTypeTag: 'TOEIC',
    descriptionSections: [
      {
        heading: '1. Tổng quan đợt đánh giá',
        paragraphs: [
          'Đợt thi tập trung vào hai kỹ năng Nghe hiểu và Đọc hiểu theo cấu trúc đề mới, giúp thí sinh định vị điểm số chính xác theo thang 990 và nhận phân tích tỷ lệ đúng từng Part.',
        ],
      },
      {
        heading: '2. Cấu trúc & thời lượng',
        bullets: [
          'Listening (Part 1 – Part 4): 45 phút, 100 câu hỏi.',
          'Reading (Part 5 – Part 7): 75 phút, 100 câu hỏi.',
          'Không nghỉ giải lao giữa hai phần thi.',
        ],
      },
    ],
    checklist: [
      'CCCD hoặc Thẻ sinh viên bản gốc',
      'Bút chì 2B và gôm (trung tâm có hỗ trợ dự phòng)',
      'Kiểm tra số báo danh trước ngày thi 01 ngày',
    ],
  },
  {
    ...EXAM_SCHEDULES[2],
    registrationDeadline: '02/01/2027',
    examFee: 0,
    formatLabel: 'Bài test năng lực trực tuyến tại phòng máy + phỏng vấn ngắn',
    targetGroup: 'Người mới đăng ký tư vấn các khóa Tiếng Anh, Nhật, Hàn, Trung',
    resultRelease: 'Trả kết quả và lộ trình đề xuất ngay sau buổi thi',
    examTypeTag: 'Xếp lớp',
    descriptionSections: [
      {
        heading: '1. Miễn phí kiểm tra đầu vào',
        paragraphs: [
          'Mọi học viên mới đều được kiểm tra đầu vào miễn phí để đảm bảo xếp đúng cấp độ, tránh học lệch trình độ và tối ưu thời gian đạt mục tiêu.',
        ],
      },
      {
        heading: '2. Các ngôn ngữ hỗ trợ xếp lớp',
        bullets: [
          'Tiếng Anh (IELTS, TOEIC, VSTEP, Giao tiếp ứng dụng).',
          'Tiếng Nhật (JLPT N5 – N3).',
          'Tiếng Hàn (TOPIK I – II) và Tiếng Trung (HSK 1 – 5).',
        ],
      },
    ],
    checklist: [
      'Chọn khung giờ dự thi phù hợp qua biểu mẫu liên hệ',
      'Không cần chuẩn bị tài liệu ôn tập trước',
      'Nhận tư vấn lộ trình trực tiếp sau 45 phút làm bài',
    ],
  },
  {
    id: 4,
    slug: 'ky-thi-chung-chi-tieng-anh-quoc-te-vept',
    scheduleCode: 'EX-2027-01B',
    title: 'Kỳ thi chứng chỉ tiếng Anh quốc tế VEPT 4 kỹ năng (Đợt tháng 01)',
    eventDate: '17/01/2027',
    timeSlot: '08:00 - 11:00',
    location: 'Phòng Lab 202 - Cơ sở 1, 128 Nguyễn Văn Cừ',
    registrationStatus: 'open',
    summary:
      'Kỳ thi đánh giá năng lực 4 kỹ năng trên máy tính cho kết quả quy đổi chuẩn CEFR (A1–C1), phục vụ học tập và hồ sơ tuyển dụng.',
    thumbnailUrl: '/images/exam-center.jpg',
    registrationDeadline: '10/01/2027',
    examFee: 1150000,
    formatLabel: 'Thi 4 kỹ năng tích hợp trên máy tính tại phòng khảo thí chuẩn',
    targetGroup: 'Sinh viên, học viên cao học và người đi làm cần chứng chỉ quốc tế',
    resultRelease: 'Từ 03 – 05 ngày làm việc',
    examTypeTag: 'VEPT',
    descriptionSections: [
      {
        heading: '1. Giá trị kỳ thi VEPT',
        paragraphs: [
          'Bài thi đánh giá toàn diện 4 kỹ năng Nghe – Nói – Đọc – Viết trong một phiên làm bài gọn nhẹ trên máy tính, phản ánh khả năng sử dụng tiếng Anh học thuật và công sở theo khung tham chiếu châu Âu CEFR.',
        ],
      },
      {
        heading: '2. Hướng dẫn đăng ký và lệ phí',
        bullets: [
          'Thí sinh hoàn tất đăng ký trực tiếp tại văn phòng ghi danh hoặc gửi yêu cầu qua cổng hỗ trợ IFBBPRO.',
          'Xuất trình giấy tờ tùy thân hợp lệ trùng khớp họ tên khi nhận thẻ dự thi.',
          'Hỗ trợ đổi ca thi trước ngày chốt danh sách ít nhất 05 ngày làm việc.',
        ],
      },
    ],
    checklist: [
      '01 bản sao CCCD (đem bản gốc đối chiếu)',
      'Hoàn tất xác nhận lệ phí trước ngày 10/01/2027',
      'Thử thiết bị âm thanh trước khi bắt đầu giờ thi chính thức',
    ],
  },
  {
    id: 5,
    slug: 'danh-gia-nang-luc-tieng-anh-b2-c1-dot-thang-01',
    scheduleCode: 'EX-2027-01C',
    title: 'Đợt thi đánh giá năng lực tiếng Anh B2 - C1 định kỳ tháng 01/2027',
    eventDate: '24/01/2027',
    timeSlot: '07:30 - 12:00',
    location: 'Hội trường A & Khu Khảo thí - Cơ sở 1',
    registrationStatus: 'upcoming',
    summary:
      'Đợt thi tập trung đánh giá năng lực bậc 4 và bậc 5 theo định dạng chuẩn hóa, dành cho thí sinh cần hoàn thiện hồ sơ đầu ra.',
    thumbnailUrl: '/images/gallery-workshop.jpg',
    registrationDeadline: '16/01/2027',
    examFee: 900000,
    formatLabel: 'Đủ 4 kỹ năng (Nghe, Đọc, Viết trên máy; Nói trực tiếp)',
    targetGroup: 'Sinh viên năm cuối, học viên sau đại học và thí sinh tự do',
    resultRelease: 'Sau 05 ngày làm việc',
    examTypeTag: 'B2-C1',
    descriptionSections: [
      {
        heading: '1. Đối tượng & phạm vi đánh giá',
        paragraphs: [
          'Phù hợp với thí sinh cần kiểm tra và xác nhận năng lực tiếng Anh ở ngưỡng B2–C1. Phòng Khảo thí tổ chức phổ biến quy chế và hướng dẫn thao tác trước khi mở cổng thi.',
        ],
      },
      {
        heading: '2. Lịch trình dự kiến',
        bullets: [
          '07:30 – 08:00: Kiểm tra giấy tờ tùy thân và ổn định vị trí phòng thi.',
          '08:00 – 10:45: Thi lần lượt Nghe, Đọc và Viết.',
          '10:50 – 12:00: Phân ca phỏng vấn Speaking theo số báo danh.',
        ],
      },
    ],
    checklist: [
      'Đăng ký đúng mã đợt thi EX-2027-01C',
      'Kiểm tra email thông báo phòng thi trước 48 giờ',
      'Không mang thiết bị thu phát sóng vào khu vực khảo thí',
    ],
  },
  {
    id: 6,
    slug: 'thi-thu-vstep-b1-b2-dot-thang-11',
    scheduleCode: 'EX-2026-11A',
    title: 'Kỳ thi thử VSTEP B1 - B2 trên phòng máy (Đợt tháng 11/2026)',
    eventDate: '29/11/2026',
    timeSlot: '08:00 - 11:30',
    location: 'Phòng Lab 201 - Cơ sở 1, 128 Nguyễn Văn Cừ',
    registrationStatus: 'closed',
    summary:
      'Đợt thi đã hoàn tất và trả phiếu điểm phân tích cho thí sinh. Bạn có thể tham khảo lịch thi tháng 12 và tháng 01 kế tiếp.',
    thumbnailUrl: '/images/hero-campus.jpg',
    registrationDeadline: '25/11/2026',
    examFee: 300000,
    formatLabel: '4 kỹ năng chuẩn VSTEP trên máy tính',
    targetGroup: 'Học viên lớp luyện thi VSTEP và thí sinh ôn tập chuẩn đầu ra',
    resultRelease: 'Đã công bố ngày 02/12/2026',
    examTypeTag: 'VSTEP',
    descriptionSections: [
      {
        heading: '1. Tình trạng kỳ thi',
        paragraphs: [
          'Kỳ thi đợt tháng 11 đã khép lại đúng kế hoạch với hơn 120 thí sinh tham gia. Toàn bộ bảng điểm chi tiết và nhận xét kỹ năng Viết/Nói đã được gửi về email đăng ký của học viên.',
        ],
      },
      {
        heading: '2. Đăng ký đợt tiếp theo',
        paragraphs: [
          'Nếu bỏ lỡ đợt này, thí sinh vui lòng theo dõi các đợt thi thử tháng 12/2026 và tháng 01/2027 hoặc liên hệ bộ phận Khảo thí IFBBPRO để giữ chỗ sớm.',
        ],
      },
    ],
    checklist: [
      'Đợt thi đã đóng sổ đăng ký',
      'Thí sinh đã dự thi kiểm tra email để nhận phiếu phân tích',
      'Đăng ký lịch đợt tháng 01 tại danh mục Lịch thi',
    ],
  },
];

export const PORTAL_COURSES: readonly PortalCourseDetailItem[] = [
  {
    ...FEATURED_COURSES[0],
    updatedAt: '15/12/2026',
    targetAudience: 'Học viên đã có nền tảng khoảng 5.0 IELTS muốn nâng lên 6.5+',
    outcomeLabel: 'IELTS 6.5+ (4 kỹ năng)',
    curriculum: [
      'Hệ thống chiến thuật Listening & Reading theo từng dạng câu hỏi học thuật.',
      'Viết chuẩn bố cục Task 1 (biểu đồ, bản đồ, quy trình) và Task 2 (lập luận phản biện).',
      'Luyện Speaking Part 1–3 cùng giảng viên, chỉnh phát âm và mở rộng vốn từ tự nhiên.',
      '04 buổi thi thử phòng máy tiêu chuẩn kèm nhận xét chi tiết từng tiêu chí band điểm.',
    ],
    benefits: [
      'Chấm chữa Writing 1-1 định kỳ hàng tuần.',
      'Miễn phí tham gia CLB Tiếng Anh Học thuật vào cuối tuần.',
      'Hỗ trợ bảo lưu và chuyển ca học linh hoạt.',
    ],
    cohorts: [
      {
        classCode: 'IFB-IEL65-T12A',
        scheduleDays: 'Thứ 2 - 4 - 6',
        timeSlot: '18:00 - 20:00',
        startDate: '28/12/2026',
        campus: 'Cơ sở 1 — 128 Nguyễn Văn Cừ',
        seatsLeft: 4,
        status: 'almost_full',
      },
      {
        classCode: 'IFB-IEL65-T01B',
        scheduleDays: 'Thứ 3 - 5 - 7',
        timeSlot: '18:30 - 20:30',
        startDate: '05/01/2027',
        campus: 'Cơ sở 2 — 45 Nguyễn Thị Minh Khai',
        seatsLeft: 9,
        status: 'open',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-IEL-01',
        title: 'Đề cương lộ trình IELTS Academic 5.5 -> 6.5+',
        format: 'PDF',
        sizeLabel: '2.4 MB',
      },
      {
        code: 'DOC-IEL-02',
        title: 'Bộ tiêu chí chấm Writing Task 2 bản tóm tắt',
        format: 'PDF',
        sizeLabel: '1.1 MB',
      },
    ],
  },
  {
    ...FEATURED_COURSES[1],
    updatedAt: '14/12/2026',
    targetAudience: 'Sinh viên năm 3–4 và nhân sự văn phòng mục tiêu 700+ TOEIC',
    outcomeLabel: 'TOEIC 700+ & Giao tiếp công sở',
    curriculum: [
      'Ôn trọng tâm ngữ pháp ứng dụng trong Part 5–6 và tốc độ đọc hiểu Part 7.',
      'Luyện nghe nối âm, đồng nghĩa và kỹ thuật bắt từ khóa trong Part 1–4.',
      'Thực hành Speaking & Writing theo tình huống email, báo cáo và phỏng vấn.',
      'Thi thử định kỳ 03 lần xuyên suốt khóa học để theo dõi đường tăng điểm.',
    ],
    benefits: [
      'Bộ ngân hàng đề luyện bám sát format hiện hành.',
      'Nhóm sĩ số tối đa 16 học viên tăng thời lượng sửa bài.',
      'Tặng buổi kiểm tra đánh giá cuối khóa miễn phí.',
    ],
    cohorts: [
      {
        classCode: 'IFB-TOE70-T12A',
        scheduleDays: 'Thứ 2 - 4 - 6',
        timeSlot: '19:00 - 20:45',
        startDate: '29/12/2026',
        campus: 'Cơ sở 1 — 128 Nguyễn Văn Cừ',
        seatsLeft: 6,
        status: 'open',
      },
      {
        classCode: 'IFB-TOE70-WK01',
        scheduleDays: 'Thứ 7 - Chủ nhật',
        timeSlot: '08:30 - 11:00',
        startDate: '09/01/2027',
        campus: 'Cơ sở 1 — 128 Nguyễn Văn Cừ',
        seatsLeft: 5,
        status: 'open',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-TOE-01',
        title: 'Tổng hợp 600 từ vựng TOEIC trọng tâm theo chủ đề',
        format: 'PDF',
        sizeLabel: '3.2 MB',
      },
    ],
  },
  {
    ...FEATURED_COURSES[2],
    updatedAt: '12/12/2026',
    targetAudience: 'Học viên muốn cải thiện phản xạ nghe nói và tự tin thuyết trình',
    outcomeLabel: 'Phản xạ giao tiếp tự tin môi trường làm việc',
    curriculum: [
      'Chuẩn hóa bảng phiên âm IPA, trọng âm từ và ngữ điệu câu.',
      'Hội thoại thực tế theo 12 chủ đề: công việc, phỏng vấn, du lịch, họp nhóm.',
      'Kỹ thuật thuyết trình ngắn và xử lý câu hỏi phản biện bằng tiếng Anh.',
    ],
    benefits: [
      'Thực hành nói chiếm trên 70% thời lượng mỗi buổi.',
      'Ghi âm đánh giá tiến bộ phát âm sau mỗi 04 tuần.',
      'Lớp nhỏ tối đa 14 học viên.',
    ],
    cohorts: [
      {
        classCode: 'IFB-COM01-T01A',
        scheduleDays: 'Thứ 3 - 5 - 7',
        timeSlot: '18:00 - 19:45',
        startDate: '06/01/2027',
        campus: 'Cơ sở 2 — 45 Nguyễn Thị Minh Khai',
        seatsLeft: 7,
        status: 'open',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-COM-01',
        title: 'Sổ tay 120 mẫu câu giao tiếp công sở thông dụng',
        format: 'PDF',
        sizeLabel: '1.8 MB',
      },
    ],
  },
  {
    ...FEATURED_COURSES[3],
    updatedAt: '11/12/2026',
    targetAudience: 'Người mới bắt đầu hoặc học viên đã biết Hiragana/Katakana',
    outcomeLabel: 'JLPT N5 - N4 & Hội thoại cơ bản',
    curriculum: [
      'Nắm vững bảng chữ cái, quy tắc phát âm trường âm/âm ngắt và 350+ Kanji căn bản.',
      'Xây dựng 100+ mẫu ngữ pháp sơ cấp và kỹ năng đọc hiểu đoạn ngắn.',
      'Luyện nghe đề chuẩn JLPT và giao tiếp tình huống đời sống tại Nhật.',
    ],
    benefits: [
      'Giảng viên giàu kinh nghiệm làm việc và giảng dạy tiếng Nhật.',
      'Hệ thống thẻ từ vựng và bài tập ôn tập sau mỗi buổi.',
      'Thi thử định dạng JLPT chuẩn trước khi kết thúc khóa.',
    ],
    cohorts: [
      {
        classCode: 'IFB-JPNN4-T01A',
        scheduleDays: 'Thứ 2 - 4 - 6',
        timeSlot: '18:00 - 20:00',
        startDate: '04/01/2027',
        campus: 'Cơ sở 1 — 128 Nguyễn Văn Cừ',
        seatsLeft: 8,
        status: 'open',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-JPN-01',
        title: 'Bảng tổng hợp Kanji N5 - N4 theo bộ thủ',
        format: 'PDF',
        sizeLabel: '4.1 MB',
      },
    ],
  },
  {
    ...FEATURED_COURSES[4],
    updatedAt: '10/12/2026',
    targetAudience: 'Học viên yêu thích tiếng Hàn hoặc định hướng làm việc doanh nghiệp Hàn',
    outcomeLabel: 'TOPIK I - II (Cấp 2 - 3)',
    curriculum: [
      'Làm chủ bảng chữ Hangul, biến âm và phát âm tự nhiên ngay từ tuần đầu.',
      'Từ vựng và ngữ pháp tổng hợp phục vụ giao tiếp hằng ngày và môi trường công ty.',
      'Chiến lược làm bài Nghe, Đọc và cấu trúc đoạn văn ngắn phần Viết TOPIK.',
    ],
    benefits: [
      'Chấm bài tập viết đều đặn theo từng tuần.',
      'Học phí rõ ràng, hỗ trợ chia 02 đợt thanh toán.',
      'Lịch học buổi tối linh hoạt cho sinh viên và người đi làm.',
    ],
    cohorts: [
      {
        classCode: 'IFB-KORT2-T01A',
        scheduleDays: 'Thứ 3 - 5',
        timeSlot: '18:30 - 21:00',
        startDate: '07/01/2027',
        campus: 'Cơ sở 2 — 45 Nguyễn Thị Minh Khai',
        seatsLeft: 10,
        status: 'open',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-KOR-01',
        title: 'Hướng dẫn quy tắc biến âm tiếng Hàn cơ bản',
        format: 'PDF',
        sizeLabel: '1.5 MB',
      },
    ],
  },
  {
    ...FEATURED_COURSES[5],
    updatedAt: '09/12/2026',
    targetAudience: 'Học viên đã đạt HSK 2 muốn nâng lên HSK 3–4 ứng dụng thương mại',
    outcomeLabel: 'HSK 3 - 4 & Giao dịch thương mại cơ bản',
    curriculum: [
      'Phân tích Hán tự theo bộ thủ giúp nhớ lâu và gõ Pinyin chuẩn xác.',
      'Thực hành hội thoại mua bán, đặt hàng, email và lịch hẹn thương mại.',
      'Luyện đề HSK 3–4 bám sát cấu trúc đọc hiểu và sắp xếp câu.',
    ],
    benefits: [
      'Lớp quy mô nhỏ tối đa 15 học viên.',
      'Tài liệu tình huống thực tế cập nhật theo doanh nghiệp xuất nhập khẩu.',
    ],
    cohorts: [
      {
        classCode: 'IFB-CHNH4-T01B',
        scheduleDays: 'Thứ 7 - Chủ nhật',
        timeSlot: '13:30 - 16:00',
        startDate: '16/01/2027',
        campus: 'Cơ sở 1 — 128 Nguyễn Văn Cừ',
        seatsLeft: 12,
        status: 'upcoming',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-CHN-01',
        title: 'Bộ từ vựng giao dịch thương mại HSK 3 - 4',
        format: 'PDF',
        sizeLabel: '2.9 MB',
      },
    ],
  },
  {
    id: 7,
    slug: 'toeic-2-ky-nang-500',
    courseCode: 'IFB-TOE-50',
    languageGroup: 'TOEIC',
    title: 'TOEIC 2 Kỹ Năng Mục Tiêu 500+',
    summary:
      'Xây lại gốc ngữ pháp và kỹ năng nghe đọc căn bản giúp sinh viên đạt mốc chuẩn đầu ra 500–550+ nhanh và chắc.',
    levelLabel: 'Cơ bản',
    durationWeeks: 8,
    sessionsCount: 24,
    originalFee: 3200000,
    promoFee: 2400000,
    discountPercent: 25,
    enrollmentStatus: 'open',
    thumbnailUrl: '/images/about-students.jpg',
    updatedAt: '16/12/2026',
    targetAudience: 'Sinh viên mất gốc hoặc cần đạt mốc TOEIC 500+ trong 02 tháng',
    outcomeLabel: 'TOEIC 500+ (Nghe - Đọc)',
    curriculum: [
      'Hệ thống 12 chuyên đề ngữ pháp xuất hiện nhiều nhất trong Part 5.',
      'Phương pháp nghe bắt từ khóa Part 1–2 và đọc câu hỏi nhanh Part 3–4.',
      'Giải bộ đề chọn lọc theo đúng ngưỡng điểm 500–600.',
    ],
    benefits: [
      'Tài liệu cô đọng, dễ theo kịp dù đã nghỉ học tiếng Anh lâu.',
      'Học bù miễn phí khi trùng lịch thi học kỳ.',
    ],
    cohorts: [
      {
        classCode: 'IFB-TOE50-T01A',
        scheduleDays: 'Thứ 2 - 4 - 6',
        timeSlot: '17:45 - 19:30',
        startDate: '04/01/2027',
        campus: 'Cơ sở 1 — 128 Nguyễn Văn Cừ',
        seatsLeft: 7,
        status: 'open',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-TOE-02',
        title: 'Sổ tay 12 chuyên đề ngữ pháp TOEIC 500+',
        format: 'PDF',
        sizeLabel: '2.1 MB',
      },
    ],
  },
  {
    id: 8,
    slug: 'luyen-thi-vstep-b1-c1',
    courseCode: 'IFB-VST-B2',
    languageGroup: 'VSTEP',
    title: 'Luyện Thi VSTEP B1 - B2 - C1 Toàn Diện',
    summary:
      'Bám sát định dạng đề thi đánh giá năng lực 6 bậc trên máy tính, tập trung cấu trúc viết thư/luận và phản xạ nói 3 phần.',
    levelLabel: 'Cơ bản -> Cao cấp',
    durationWeeks: 8,
    sessionsCount: 24,
    originalFee: 4100000,
    promoFee: 2870000,
    discountPercent: 30,
    enrollmentStatus: 'open',
    thumbnailUrl: '/images/exam-center.jpg',
    updatedAt: '16/12/2026',
    targetAudience: 'Sinh viên, học viên cao học và thí sinh chuẩn bị thi B1/B2/C1',
    outcomeLabel: 'VSTEP bậc 3 – bậc 5 (B1 – C1)',
    curriculum: [
      'Phân tích cấu trúc đề thi máy tính cho cả 4 kỹ năng VSTEP.',
      'Khung viết thư trang trọng/thân mật và bài luận đa chủ đề.',
      'Luyện đề Speaking Part 1–3 theo đồng hồ bấm giờ thực tế.',
    ],
    benefits: [
      'Thực hành trực tiếp trên hệ thống phòng máy tương đương phòng thi.',
      'Chấm chữa chi tiết tối thiểu 06 bài Writing và Speaking.',
    ],
    cohorts: [
      {
        classCode: 'IFB-VSTB2-T01A',
        scheduleDays: 'Thứ 3 - 5 - 7',
        timeSlot: '19:00 - 20:45',
        startDate: '05/01/2027',
        campus: 'Cơ sở 1 — 128 Nguyễn Văn Cừ',
        seatsLeft: 5,
        status: 'almost_full',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-VST-01',
        title: 'Khung cấu trúc đề thi VSTEP 4 kỹ năng',
        format: 'PDF',
        sizeLabel: '2.7 MB',
      },
    ],
  },
  {
    id: 9,
    slug: 'tieng-duc-co-ban-a1-a2',
    courseCode: 'IFB-GER-A1',
    languageGroup: 'Tiếng Đức',
    title: 'Tiếng Đức Cơ Bản A1 - A2',
    summary:
      'Xây dựng nền tảng phát âm, cấu trúc câu và giao tiếp sinh hoạt chuẩn CEFR dành cho người mới bắt đầu.',
    levelLabel: 'Nhập môn',
    durationWeeks: 12,
    sessionsCount: 36,
    originalFee: 5200000,
    promoFee: 4160000,
    discountPercent: 20,
    enrollmentStatus: 'upcoming',
    thumbnailUrl: '/images/gallery-workshop.jpg',
    updatedAt: '13/12/2026',
    targetAudience: 'Học viên định hướng du học nghề, học thuật hoặc làm việc môi trường Đức',
    outcomeLabel: 'Chuẩn năng lực A1 - A2 CEFR',
    curriculum: [
      'Phát âm chuẩn bảng chữ cái tiếng Đức và ngữ điệu câu hỏi/trần thuật.',
      'Hệ thống giống danh từ, chia động từ và mẫu câu giao tiếp đời sống.',
      'Luyện nghe đọc theo dạng bài đánh giá A1 – A2 quốc tế.',
    ],
    benefits: [
      'Lớp ít người, giảng viên theo sát từng bài tập phát âm.',
      'Cấp lộ trình ôn tiếp lên B1 ngay sau khi hoàn tất A2.',
    ],
    cohorts: [
      {
        classCode: 'IFB-GERA1-T01B',
        scheduleDays: 'Thứ 2 - 4 - 6',
        timeSlot: '18:30 - 20:30',
        startDate: '18/01/2027',
        campus: 'Cơ sở 2 — 45 Nguyễn Thị Minh Khai',
        seatsLeft: 11,
        status: 'upcoming',
      },
    ],
    relatedDocuments: [
      {
        code: 'DOC-GER-01',
        title: 'Tổng quan ngữ pháp tiếng Đức nhập môn A1',
        format: 'PDF',
        sizeLabel: '2.0 MB',
      },
    ],
  },
];

export const PORTAL_DOCUMENTS: readonly PortalDocumentItem[] = [
  {
    id: 1,
    code: 'DOC-IEL-01',
    title: 'Đề cương lộ trình IELTS Academic 5.5 -> 6.5+',
    category: 'IELTS',
    fileType: 'PDF',
    sizeLabel: '2.4 MB',
    downloadsCount: 412,
    updatedAt: '15/12/2026',
    description:
      'Tài liệu tổng hợp cấu trúc khóa học, phân bổ thời lượng 30 buổi và tiêu chí đánh giá giữa kỳ.',
    accessLevel: 'public',
    thumbnailUrl: '/images/course-academic.jpg',
  },
  {
    id: 2,
    code: 'DOC-TOE-01',
    title: 'Tổng hợp 600 từ vựng TOEIC trọng tâm theo chủ đề',
    category: 'TOEIC',
    fileType: 'PDF',
    sizeLabel: '3.2 MB',
    downloadsCount: 685,
    updatedAt: '14/12/2026',
    description:
      'Chia theo 20 chủ đề văn phòng, kèm phiên âm chuẩn, ví dụ ngữ cảnh và bài tập kiểm tra ngắn.',
    accessLevel: 'public',
    thumbnailUrl: '/images/hero-campus.jpg',
  },
  {
    id: 3,
    code: 'DOC-VST-01',
    title: 'Khung cấu trúc đề thi VSTEP B1 - B2 - C1 (Bản cập nhật)',
    category: 'VSTEP',
    fileType: 'PDF',
    sizeLabel: '2.7 MB',
    downloadsCount: 329,
    updatedAt: '12/12/2026',
    description:
      'Mô tả chi tiết thời gian từng phần thi, thang điểm quy đổi và lưu ý thao tác trên phòng máy.',
    accessLevel: 'public',
    thumbnailUrl: '/images/exam-center.jpg',
  },
  {
    id: 4,
    code: 'DOC-COM-01',
    title: 'Sổ tay 120 mẫu câu giao tiếp công sở thông dụng',
    category: 'Giao tiếp',
    fileType: 'PDF',
    sizeLabel: '1.8 MB',
    downloadsCount: 518,
    updatedAt: '10/12/2026',
    description:
      'Ứng dụng cho họp nhóm, gọi điện trao đổi công việc, viết email và phỏng vấn xin việc.',
    accessLevel: 'public',
    thumbnailUrl: '/images/about-students.jpg',
  },
  {
    id: 5,
    code: 'DOC-JPN-01',
    title: 'Bảng tổng hợp Kanji N5 - N4 theo hệ thống bộ thủ',
    category: 'Nhật - Hàn - Trung',
    fileType: 'PDF',
    sizeLabel: '4.1 MB',
    downloadsCount: 274,
    updatedAt: '09/12/2026',
    description:
      'Kèm thứ tự nét viết, âm On/Kun thông dụng và ví dụ ghép từ thường xuất hiện trong đề JLPT.',
    accessLevel: 'public',
    thumbnailUrl: '/images/gallery-workshop.jpg',
  },
  {
    id: 6,
    code: 'DOC-TOE-02',
    title: 'Bộ audio luyện nghe TOEIC Part 1 - 2 (Cơ bản)',
    category: 'TOEIC',
    fileType: 'MP3',
    sizeLabel: '18.6 MB',
    downloadsCount: 391,
    updatedAt: '08/12/2026',
    description:
      'File nghe luyện phản xạ với tốc độ chuẩn kèm phụ đề hướng dẫn phân tích bẫy phát âm.',
    accessLevel: 'student_only',
    thumbnailUrl: '/images/exam-center.jpg',
  },
  {
    id: 7,
    code: 'DOC-IEL-02',
    title: 'Bộ đề mẫu Reading & Writing học thuật (Lưu hành nội bộ)',
    category: 'IELTS',
    fileType: 'ZIP',
    sizeLabel: '6.5 MB',
    downloadsCount: 204,
    updatedAt: '06/12/2026',
    description:
      'Gồm 03 bộ đề luyện tập chuẩn thời gian kèm đáp án chi tiết và bài viết mẫu tham khảo band 7.0+.',
    accessLevel: 'student_only',
    thumbnailUrl: '/images/course-academic.jpg',
  },
  {
    id: 8,
    code: 'DOC-HV-01',
    title: 'Biểu mẫu đăng ký bảo lưu, chuyển ca học & phúc khảo điểm',
    category: 'Biểu mẫu học vụ',
    fileType: 'DOCX',
    sizeLabel: '480 KB',
    downloadsCount: 162,
    updatedAt: '05/12/2026',
    description:
      'Biểu mẫu chuẩn dành cho học viên gửi hồ sơ trực tiếp hoặc đính kèm email cho phòng Học vụ IFBBPRO.',
    accessLevel: 'public',
    thumbnailUrl: '/images/support-desk.jpg',
  },
];

export const PORTAL_NEWS: readonly PortalAnnouncementDetailItem[] = [
  {
    ...FEATURED_ANNOUNCEMENTS[0],
    author: 'Bộ phận Tuyển sinh IFBBPRO',
    readTimeLabel: '3 phút đọc',
    isFeatured: true,
    sections: [
      {
        heading: 'Lịch khai giảng đợt cuối tháng 12',
        paragraphs: [
          'Nhằm đáp ứng nhu cầu ôn tập chuẩn đầu ra dịp cuối năm, Trung tâm Ngoại ngữ IFBBPRO mở bổ sung 12 lớp IELTS Academic và TOEIC với các khung giờ tối 2-4-6, 3-5-7 và tăng tốc cuối tuần.',
        ],
      },
      {
        heading: 'Quyền lợi khi đăng ký trong đợt này',
        bullets: [
          'Miễn phí kiểm tra xếp lớp 4 kỹ năng trước ngày khai giảng.',
          'Giảm học phí đến 25% cho học viên cũ và nhóm đăng ký từ 03 bạn.',
          'Cấp quyền truy cập thư viện đề luyện và theo dõi chuyên cần trực tuyến.',
        ],
      },
    ],
  },
  {
    ...FEATURED_ANNOUNCEMENTS[1],
    author: 'Ban Khảo thí IFBBPRO',
    readTimeLabel: '4 phút đọc',
    isFeatured: true,
    sections: [
      {
        heading: 'Lưu ý trước giờ làm bài',
        paragraphs: [
          'Thí sinh dự thi đánh giá năng lực trên máy tính cần có mặt trước giờ bắt đầu ít nhất 20 phút tại Phòng Lab 201 để hoàn tất đối chiếu giấy tờ tùy thân và kiểm tra thiết bị âm thanh.',
        ],
      },
      {
        heading: 'Giấy tờ cần mang theo',
        bullets: [
          'CCCD hoặc Thẻ sinh viên còn hiệu lực (bản gốc).',
          'Email xác nhận mã ca thi hoặc phiếu đăng ký dự thi.',
          'Không mang tài liệu, đồng hồ thông minh hoặc điện thoại vào khu vực làm bài.',
        ],
      },
    ],
  },
  {
    ...FEATURED_ANNOUNCEMENTS[2],
    author: 'Phòng Tài chính & Tuyển sinh',
    readTimeLabel: '3 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Các mức ưu đãi đang áp dụng',
        bullets: [
          'Giảm 10% khi hoàn tất học phí trước ngày khai giảng 14 ngày.',
          'Giảm 15% dành cho sinh viên xuất trình thẻ còn hiệu lực.',
          'Giảm 20% cho nhóm đăng ký từ 03 học viên trở lên.',
          'Giảm 30% cho lộ trình combo 02 khóa liên tiếp.',
        ],
      },
      {
        heading: 'Hình thức hỗ trợ học phí linh hoạt',
        paragraphs: [
          'Học viên có thể đăng ký chia học phí thành 02 đợt không phát sinh phụ phí. Vui lòng liên hệ văn phòng ghi danh để nhận bảng dự toán chi tiết theo từng chương trình.',
        ],
      },
    ],
  },
  {
    ...FEATURED_ANNOUNCEMENTS[3],
    author: 'Ban Học thuật IFBBPRO',
    readTimeLabel: '2 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Lịch sinh hoạt CLB tháng 12',
        paragraphs: [
          'Câu lạc bộ Tiếng Anh Giao tiếp và Workshop phát âm chuẩn sinh hoạt định kỳ vào sáng Chủ nhật tuần thứ 2 và tuần thứ 4 hằng tháng (09:00 – 11:00) tại Cơ sở 1.',
        ],
      },
      {
        heading: 'Nội dung buổi chuyên đề',
        bullets: [
          'Khởi động phản xạ qua trò chơi tình huống nhóm nhỏ.',
          'Sửa lỗi trọng âm và nối âm phổ biến của người Việt.',
          'Thực hành thuyết trình ngắn và nhận phản hồi trực tiếp từ giảng viên.',
        ],
      },
    ],
  },
  {
    ...FEATURED_ANNOUNCEMENTS[4],
    author: 'Phòng Học vụ IFBBPRO',
    readTimeLabel: '3 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Thời hạn gửi yêu cầu',
        paragraphs: [
          'Học viên có nhu cầu chuyển ca học, học bù hoặc bảo lưu học phần cần gửi biểu mẫu trước tối thiểu 03 ngày làm việc để bộ phận học vụ rà soát lớp tương đương.',
        ],
      },
      {
        heading: 'Các bước thực hiện',
        bullets: [
          'Tải biểu mẫu học vụ tại trang Tài liệu hoặc nhận trực tiếp tại quầy hỗ trợ.',
          'Gửi yêu cầu kèm mã lớp hiện tại qua email tuyensinh@ifbbpro.edu.vn.',
          'Nhận phản hồi xác nhận và lịch học mới trong vòng 24 giờ làm việc.',
        ],
      },
    ],
  },
  {
    ...FEATURED_ANNOUNCEMENTS[5],
    author: 'Bộ phận Tuyển sinh IFBBPRO',
    readTimeLabel: '3 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Thiết kế riêng cho người bắt đầu từ số 0',
        paragraphs: [
          'Hai chương trình Tiếng Nhật JLPT N5-N4 và Tiếng Hàn TOPIK I kết hợp chặt chẽ giữa phát âm chuẩn, cấu trúc ngữ pháp cốt lõi và thực hành hội thoại thực tế ngay từ những buổi đầu tiên.',
        ],
      },
    ],
  },
  {
    id: 7,
    category: 'ky_thi',
    categoryLabel: 'Kỳ thi',
    title: 'Công bố kết quả kỳ thi thử VSTEP B1 - B2 đợt tháng 11/2026',
    slug: 'cong-bo-ket-qua-thi-thu-vstep-thang-11-2026',
    excerpt:
      'Thí sinh dự thi ngày 29/11 kiểm tra email đăng ký để nhận phiếu điểm 4 kỹ năng và khuyến nghị ôn tập cá nhân hóa.',
    publishedAt: '02/12/2026',
    thumbnailUrl: '/images/exam-center.jpg',
    author: 'Ban Khảo thí IFBBPRO',
    readTimeLabel: '2 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Cách nhận phiếu điểm chi tiết',
        paragraphs: [
          'Ban Khảo thí đã gửi kết quả từng kỹ năng Nghe – Nói – Đọc – Viết qua email đăng ký của thí sinh. Trường hợp cần đối soát thông tin hoặc hỗ trợ tư vấn lộ trình học tiếp, vui lòng liên hệ hotline 1900 638 240.',
        ],
      },
    ],
  },
  {
    id: 8,
    category: 'khai_giang',
    categoryLabel: 'Khai giảng',
    title: 'Mở lớp luyện thi VSTEP B1 - B2 - C1 tăng cường trên phòng máy tháng 01/2027',
    slug: 'mo-lop-vstep-tang-cuong-thang-01-2027',
    excerpt:
      'Thời lượng 24 buổi bám sát đề thi thực tế, sửa trực tiếp kỹ năng viết thư, luận và phỏng vấn 3 phần.',
    publishedAt: '01/12/2026',
    thumbnailUrl: '/images/course-academic.jpg',
    author: 'Bộ phận Tuyển sinh IFBBPRO',
    readTimeLabel: '3 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Lịch học và hình thức luyện tập',
        paragraphs: [
          'Lớp khai giảng ngày 05/01/2027 vào tối 3-5-7 (19:00 – 20:45) tại Cơ sở 1, dành riêng cho học viên muốn rèn tốc độ gõ bài và phân bổ thời gian hiệu quả trên phòng máy.',
        ],
      },
    ],
  },
  {
    id: 9,
    category: 'uu_dai',
    categoryLabel: 'Ưu đãi',
    title: 'Chương trình học bổng đầu vào 35% dành cho thí sinh đạt điểm xếp lớp xuất sắc',
    slug: 'hoc-bong-dau-vao-35-phan-tram-thang-01',
    excerpt:
      'Xét trao trực tiếp dựa trên kết quả kiểm tra đầu vào tại IFBBPRO trước ngày 15/01/2027, áp dụng cho mọi nhóm ngoại ngữ.',
    publishedAt: '28/11/2026',
    thumbnailUrl: '/images/gallery-workshop.jpg',
    author: 'Phòng Tài chính & Tuyển sinh',
    readTimeLabel: '2 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Điều kiện xét duyệt',
        paragraphs: [
          'Học viên hoàn thành bài kiểm tra đầu vào 4 kỹ năng trong thời gian xét học bổng và đạt nhóm điểm xuất sắc sẽ nhận ngay mức hỗ trợ 35% học phí cho khóa học đầu tiên.',
        ],
      },
    ],
  },
  {
    id: 10,
    category: 'hoc_vu',
    categoryLabel: 'Học vụ',
    title: 'Thông báo lịch nghỉ lễ và kế hoạch học bù các lớp tối dịp cuối năm',
    slug: 'lich-nghi-le-va-ke-hoach-hoc-bu-cuoi-nam',
    excerpt:
      'Cập nhật ngày nghỉ chính thức và hướng dẫn xem lịch học bù trên cổng thông tin học viên IFBBPRO.',
    publishedAt: '25/11/2026',
    thumbnailUrl: '/images/hero-campus.jpg',
    author: 'Phòng Học vụ IFBBPRO',
    readTimeLabel: '2 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Nguyên tắc bố trí buổi học bù',
        paragraphs: [
          'Toàn bộ buổi học trùng ngày nghỉ lễ được tự động dời sang tuần kế tiếp để đảm bảo đủ số buổi cam kết của khóa học. Học viên có thể theo dõi chi tiết tại mục Lịch học trong cổng tài khoản.',
        ],
      },
    ],
  },
  {
    id: 11,
    category: 'ky_thi',
    categoryLabel: 'Kỳ thi',
    title: 'Khai trương thêm phòng khảo thí máy tính Lab 202 phục vụ thi thử hàng tuần',
    slug: 'khai-truong-phong-khao-thi-lab-202',
    excerpt:
      'Bổ sung 40 máy cấu hình ổn định, vách ngăn cách âm và tai nghe chuyên dụng nâng cao chất lượng thi Nghe - Nói.',
    publishedAt: '22/11/2026',
    thumbnailUrl: '/images/exam-center.jpg',
    author: 'Ban Khảo thí IFBBPRO',
    readTimeLabel: '3 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Nâng cấp hạ tầng khảo thí',
        paragraphs: [
          'Phòng Lab 202 đi vào hoạt động từ tháng 12/2026 giúp tăng gấp đôi công suất tổ chức thi thử IELTS, VSTEP, VEPT và kiểm tra xếp lớp vào dịp cuối tuần.',
        ],
      },
    ],
  },
  {
    id: 12,
    category: 'hoc_vu',
    categoryLabel: 'Học vụ',
    title: 'Hướng dẫn sử dụng cổng học viên IFBBPRO để theo dõi điểm danh và học phí',
    slug: 'huong-dan-su-dung-cong-hoc-vien-ifbbpro',
    excerpt:
      'Chi tiết cách đăng nhập, kiểm tra lịch học, gửi yêu cầu đăng ký lớp mới và tra cứu bảng điểm từng học phần.',
    publishedAt: '20/11/2026',
    thumbnailUrl: '/images/support-desk.jpg',
    author: 'Phòng Học vụ IFBBPRO',
    readTimeLabel: '4 phút đọc',
    isFeatured: false,
    sections: [
      {
        heading: 'Các tính năng chính cho học viên',
        bullets: [
          'Xem lịch học theo lớp đã xác nhận và trạng thái điểm danh từng buổi.',
          'Đăng ký lớp đang mở và theo dõi tình trạng duyệt ghi danh.',
          'Kiểm tra học phí, phiếu thu và đăng ký các đợt thi thử gần nhất.',
        ],
      },
    ],
  },
];

export const ABOUT_PILLARS: readonly PortalAboutPillar[] = [
  {
    id: 'pil-1',
    code: '01 / CHUẨN ĐẦU RA',
    title: 'Đào tạo bám sát mục tiêu đo lường',
    description:
      'Mỗi khóa học đều công khai số buổi, giáo trình, bài kiểm tra giữa kỳ và tiêu chí đánh giá đầu ra theo khung năng lực quốc tế.',
  },
  {
    id: 'pil-2',
    code: '02 / HỖ TRỢ ĐỒNG BỘ',
    title: 'Quản lý học vụ minh bạch 24/7',
    description:
      'Theo dõi lịch học, chuyên cần, bảng điểm, hóa đơn học phí và đăng ký thi thử trên một hệ thống thống nhất của IFBBPRO.',
  },
  {
    id: 'pil-3',
    code: '03 / GIẢNG VIÊN THỰC CHIẾN',
    title: 'Đội ngũ chuyên môn tận tâm',
    description:
      'Giảng viên sở hữu chứng chỉ giảng dạy quốc tế, giàu kinh nghiệm luyện thi và luôn sửa bài sát sao trong lớp sĩ số nhỏ.',
  },
];

export const ABOUT_INSTRUCTORS: readonly PortalInstructorItem[] = [
  {
    id: 'ins-1',
    name: 'ThS. Đặng Minh Tuấn',
    title: 'Trưởng bộ môn Tiếng Anh Học thuật',
    specialty: 'IELTS Academic & Writing',
    credentials: 'Thạc sĩ Lý luận giảng dạy Tiếng Anh, IELTS 8.5',
    experienceYears: '09+ năm giảng dạy',
    initials: 'MT',
  },
  {
    id: 'ins-2',
    name: 'ThS. Bùi Thu Hà',
    title: 'Giảng viên cao cấp TOEIC & VSTEP',
    specialty: 'TOEIC 4 kỹ năng & VSTEP B1–C1',
    credentials: 'Chứng chỉ TESOL Quốc tế, TOEIC 975',
    experienceYears: '08+ năm giảng dạy',
    initials: 'TH',
  },
  {
    id: 'ins-3',
    name: 'CN. Phan Quốc Huy',
    title: 'Giảng viên Giao tiếp & Phát âm',
    specialty: 'Tiếng Anh Giao tiếp Ứng dụng',
    credentials: 'Chứng chỉ CELTA, Chuyên gia huấn luyện phát âm IPA',
    experienceYears: '06+ năm giảng dạy',
    initials: 'QH',
  },
  {
    id: 'ins-4',
    name: 'ThS. Ngô Bảo Trâm',
    title: 'Phụ trách khối Tiếng Nhật JLPT',
    specialty: 'JLPT N5 – N3 & Kaiwa',
    credentials: 'JLPT N1, Thạc sĩ Ngôn ngữ Nhật Bản',
    experienceYears: '07+ năm giảng dạy',
    initials: 'BT',
  },
  {
    id: 'ins-5',
    name: 'ThS. Vũ Đức Anh',
    title: 'Phụ trách khối Tiếng Hàn TOPIK',
    specialty: 'TOPIK I – II & Hàn ngữ doanh nghiệp',
    credentials: 'TOPIK cấp 6, Kinh nghiệm đào tạo doanh nghiệp',
    experienceYears: '06+ năm giảng dạy',
    initials: 'ĐA',
  },
  {
    id: 'ins-6',
    name: 'CN. Hoàng Mai Linh',
    title: 'Phụ trách khối Tiếng Trung HSK',
    specialty: 'HSK 1 – 5 & Thương mại',
    credentials: 'HSK 6, HSKK Cao cấp',
    experienceYears: '07+ năm giảng dạy',
    initials: 'ML',
  },
];

export const SUPPORT_FAQS: readonly PortalFaqItem[] = [
  {
    id: 'faq-1',
    category: 'Tuyển sinh',
    question: 'Học viên mới có bắt buộc kiểm tra xếp lớp trước khi đăng ký không?',
    answer:
      'Trung tâm khuyến nghị mọi học viên thực hiện bài kiểm tra đầu vào miễn phí (45 phút) để xếp đúng lớp, đúng mục tiêu điểm số. Nếu đã có chứng chỉ còn hiệu lực, bộ phận tuyển sinh sẽ tư vấn lớp tương ứng ngay.',
  },
  {
    id: 'faq-2',
    category: 'Tuyển sinh',
    question: 'Tôi có thể đăng ký tư vấn hoặc giữ chỗ lớp học trực tuyến bằng cách nào?',
    answer:
      'Bạn có thể gửi thông tin qua biểu mẫu ở trang Liên hệ, gọi tổng đài 1900 638 240 hoặc đăng ký tài khoản học viên để chọn lớp đang mở trực tiếp trên cổng thông tin.',
  },
  {
    id: 'faq-3',
    category: 'Khóa học & Lịch học',
    question: 'Khi trùng lịch thi học kỳ hoặc công tác thì có được học bù không?',
    answer:
      'Có. Học viên thông báo trước cho phòng Học vụ để được xếp buổi học bù tại lớp cùng cấp độ và cùng tiến độ bài giảng hoàn toàn miễn phí.',
  },
  {
    id: 'faq-4',
    category: 'Khóa học & Lịch học',
    question: 'Sĩ số tối đa của một lớp học tại IFBBPRO là bao nhiêu?',
    answer:
      'Mỗi lớp duy trì từ 14 đến 16 học viên nhằm đảm bảo giảng viên có đủ thời gian chỉnh phát âm, sửa bài viết và tương tác trực tiếp trong từng buổi học.',
  },
  {
    id: 'faq-5',
    category: 'Lịch thi & Kết quả',
    question: 'Thí sinh nhận kết quả thi thử phòng máy sau bao lâu?',
    answer:
      'Với kỳ thi thử IELTS và TOEIC nội bộ, phiếu điểm phân tích chi tiết được gửi trong vòng 02 ngày làm việc qua email. Các kỳ đánh giá chứng chỉ 4 kỹ năng trả kết quả sau 03 – 05 ngày làm việc.',
  },
  {
    id: 'faq-6',
    category: 'Lịch thi & Kết quả',
    question: 'Cần mang giấy tờ gì khi vào phòng thi khảo thí?',
    answer:
      'Thí sinh vui lòng mang theo CCCD hoặc thẻ sinh viên bản gốc còn hiệu lực cùng thông báo mã ca thi để hoàn tất điểm danh trước giờ làm bài 20 phút.',
  },
  {
    id: 'faq-7',
    category: 'Học phí & Bảo lưu',
    question: 'Trung tâm có hỗ trợ chia đợt đóng học phí hoặc ưu đãi nhóm không?',
    answer:
      'Có. Học viên được giảm từ 10% đến 35% tùy điều kiện (đăng ký sớm, sinh viên, nhóm từ 03 người, học viên cũ hoặc combo 02 khóa) và hỗ trợ chia học phí làm 02 đợt không phụ phí.',
  },
  {
    id: 'faq-8',
    category: 'Học phí & Bảo lưu',
    question: 'Thủ tục bảo lưu học phần được xử lý trong bao lâu?',
    answer:
      'Bạn gửi biểu mẫu bảo lưu trước tối thiểu 03 ngày làm việc qua quầy Học vụ hoặc email tuyensinh@ifbbpro.edu.vn. Hồ sơ được xác nhận và phản hồi trong vòng 24 giờ làm việc.',
  },
];

export const SUPPORT_WORKFLOW_STEPS: readonly PortalSupportGuideStep[] = [
  {
    step: '01',
    title: 'Chọn đúng đầu mối hỗ trợ',
    description:
      'Xác định nhóm nhu cầu (Tuyển sinh, Học vụ, Khảo thí hoặc Tài chính) để gửi yêu cầu trực tiếp tới bộ phận phụ trách.',
  },
  {
    step: '02',
    title: 'Cung cấp mã lớp / mã kỳ thi',
    description:
      'Ghi rõ họ tên, số điện thoại liên hệ và mã lớp hoặc mã kỳ thi (ví dụ EX-2026-12A) để chuyên viên tra cứu nhanh chóng.',
  },
  {
    step: '03',
    title: 'Nhận phản hồi trong 24 giờ',
    description:
      'Kết quả xử lý, lịch học bù hoặc hướng dẫn bổ sung hồ sơ được gửi qua email và thông báo trên cổng học viên IFBBPRO.',
  },
];

export const CAMPUS_LOCATIONS: readonly PortalCampusLocation[] = [
  {
    id: 'cs-1',
    code: 'CƠ SỞ 01',
    name: 'Trụ sở chính & Khu Khảo thí',
    address: BRAND_CONTACT.address,
    phone: BRAND_CONTACT.hotline,
    hours: BRAND_CONTACT.workingHours,
    facilities: [
      '12 phòng học chuẩn âm thanh (tối đa 16 học viên)',
      '02 phòng máy khảo thí Lab 201 & Lab 202',
      'Khu vực tự học mở & quầy tư vấn ghi danh tầng trệt',
    ],
  },
  {
    id: 'cs-2',
    code: 'CƠ SỞ 02',
    name: 'Cơ sở đào tạo trung tâm',
    address: '45 Nguyễn Thị Minh Khai, P. Bến Nghé, TP. Hồ Chí Minh',
    phone: '(028) 3824 9108',
    hours: 'Thứ 2 - Thứ 7: 08:00 - 20:30 | Chủ nhật: 08:30 - 16:30',
    facilities: [
      '08 phòng học giao tiếp & luyện thi chuyên sâu',
      'Phòng chuyên đề CLB Tiếng Anh & Workshop cuối tuần',
      'Quầy tiếp nhận kiểm tra xếp lớp trực tiếp',
    ],
  },
];

export const CONSULTATION_CLASS_OPTIONS: readonly string[] = [
  'IELTS Academic 5.5 -> 6.5+ (IFB-IEL65-T12A)',
  'TOEIC 4 Kỹ Năng 700+ (IFB-TOE70-T12A)',
  'TOEIC 2 Kỹ Năng 500+ (IFB-TOE50-T01A)',
  'Luyện thi VSTEP B1 - B2 - C1 (IFB-VSTB2-T01A)',
  'Tiếng Anh Giao Tiếp Ứng Dụng (IFB-COM01-T01A)',
  'Tiếng Nhật JLPT N5 - N4 (IFB-JPNN4-T01A)',
  'Tiếng Hàn TOPIK I - II (IFB-KORT2-T01A)',
  'Tiếng Trung HSK 3 - 4 (IFB-CHNH4-T01B)',
  'Tiếng Đức Cơ Bản A1 - A2 (IFB-GERA1-T01B)',
  'Chưa rõ lớp — Cần kiểm tra xếp lớp miễn phí',
];
