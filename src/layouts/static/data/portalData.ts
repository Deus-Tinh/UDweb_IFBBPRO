export interface BrandContactInfo {
  brandShort: string;
  brandFull: string;
  subBrand: string;
  hotline: string;
  hotlineHref: string;
  email: string;
  address: string;
  workingHours: string;
}

export interface MegaMenuCardItem {
  id: string;
  code: string;
  title: string;
  description: string;
  href: string;
}

export interface NavItem {
  id: string;
  label: string;
  href: string;
  megaTitle?: string;
  megaSubtitle?: string;
  megaAllHref?: string;
  megaItems?: readonly MegaMenuCardItem[];
}

export interface HeroSlideItem {
  id: string;
  eyebrow: string;
  title: string;
  subtitle: string;
  primaryCtaLabel: string;
  primaryCtaHref: string;
  secondaryCtaLabel: string;
  secondaryCtaHref: string;
  imageUrl: string;
  imageAlt: string;
  captionCode: string;
  captionText: string;
}

export interface ProgramGroupItem {
  id: string;
  code: string;
  title: string;
  courseCountLabel: string;
  summary: string;
  href: string;
}

/** Khớp cấu trúc bảng MySQL `courses` trong docs/database/schema.sql */
export interface PortalCourseItem {
  id: number;
  slug: string;
  courseCode: string;
  languageGroup: string;
  title: string;
  summary: string;
  levelLabel: string;
  durationWeeks: number;
  sessionsCount: number;
  originalFee: number;
  promoFee: number;
  discountPercent: number;
  enrollmentStatus: 'open' | 'upcoming' | 'closed';
  thumbnailUrl: string;
}

export interface WhyChooseItem {
  id: string;
  indexLabel: string;
  title: string;
  description: string;
}

export interface FeedbackItem {
  id: string;
  studentName: string;
  courseLabel: string;
  achievement: string;
  quote: string;
  rating: number;
}

export interface GalleryPhotoItem {
  id: string;
  title: string;
  category: string;
  imageUrl: string;
  alt: string;
}

export interface StatMetricItem {
  id: string;
  value: string;
  label: string;
}

export interface SupportChannelItem {
  id: string;
  department: string;
  title: string;
  detail: string;
  schedule: string;
  actionLabel: string;
  href: string;
  imageUrl: string;
}

/** Khớp cấu trúc bảng MySQL `schedules` (schedule_type = 'exam') */
export interface ExamScheduleItem {
  id: number;
  slug: string;
  scheduleCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  location: string;
  registrationStatus: 'open' | 'closing_soon' | 'upcoming' | 'closed';
  summary: string;
  thumbnailUrl: string;
}

export interface QuickContactCardItem {
  id: string;
  title: string;
  value: string;
  description: string;
  actionLabel: string;
  href: string;
}

/** Khớp cấu trúc bảng MySQL `announcements` */
export interface AnnouncementItem {
  id: number;
  category: 'hoc_vu' | 'khai_giang' | 'ky_thi' | 'uu_dai';
  categoryLabel: string;
  title: string;
  slug: string;
  excerpt: string;
  publishedAt: string;
  thumbnailUrl: string;
}

export const BRAND_CONTACT: BrandContactInfo = {
  brandShort: 'IFBBPRO',
  brandFull: 'TRUNG TÂM NGOẠI NGỮ IFBBPRO',
  subBrand: 'HỆ THỐNG ĐÀO TẠO & KHẢO THÍ NGÔN NGỮ ỨNG DỤNG',
  hotline: '1900 638 240',
  hotlineHref: 'tel:1900638240',
  email: 'tuyensinh@ifbbpro.edu.vn',
  address: '128 Nguyễn Văn Cừ, P. Chợ Quán, TP. Hồ Chí Minh',
  workingHours: 'Thứ 2 - Thứ 7: 07:30 - 20:30 | Chủ nhật: 08:00 - 17:00',
};

export const PORTAL_NAV_ITEMS: readonly NavItem[] = [
  { id: 'home', label: 'Trang chủ', href: '/' },
  {
    id: 'exams',
    label: 'Lịch thi',
    href: '/exams',
    megaTitle: 'Lịch thi & Đánh giá năng lực',
    megaSubtitle: 'Lịch thi định kỳ, thi thử phòng máy và hướng dẫn đăng ký dự thi tại IFBBPRO',
    megaAllHref: '/exams',
    megaItems: [
      {
        id: 'exam-ielts',
        code: 'EX-01',
        title: 'Thi thử IELTS 4 kỹ năng trên máy tính',
        description: 'Mô phỏng trọn vẹn 4 kỹ năng, trả điểm chi tiết trong 48 giờ.',
        href: '/exams/thi-thu-ielts-academic-4-ky-nang-thang-12',
      },
      {
        id: 'exam-toeic',
        code: 'EX-02',
        title: 'Đánh giá đầu ra TOEIC Nghe - Đọc',
        description: 'Kiểm tra theo chuẩn đề thực tế, phân tích chi tiết Part 1 đến Part 7.',
        href: '/exams/danh-gia-nang-luc-toeic-nghe-doc-chuan-dau-ra',
      },
      {
        id: 'exam-vept',
        code: 'EX-03',
        title: 'Chứng chỉ tiếng Anh quốc tế VEPT',
        description: 'Kỳ thi đánh giá năng lực 4 kỹ năng trên máy tính với phiếu điểm chuẩn.',
        href: '/exams/ky-thi-chung-chi-tieng-anh-quoc-te-vept',
      },
      {
        id: 'exam-vstep',
        code: 'EX-04',
        title: 'Đánh giá năng lực tiếng Anh B2 - C1',
        description: 'Đợt thi định kỳ phục vụ xét chuẩn đầu ra và hồ sơ học thuật.',
        href: '/exams/danh-gia-nang-luc-tieng-anh-b2-c1-dot-thang-01',
      },
      {
        id: 'exam-placement',
        code: 'EX-05',
        title: 'Kiểm tra xếp lớp miễn phí',
        description: 'Đo chính xác trình độ Tiếng Anh, Nhật, Hàn, Trung để xếp lớp phù hợp.',
        href: '/exams/kiem-tra-xep-lop-mien-phi-dau-thang-01',
      },
      {
        id: 'exam-b1',
        code: 'EX-06',
        title: 'Thi thử VSTEP B1 - B2 - C1',
        description: 'Tổng ôn cấu trúc đề mới và thực hành làm bài trên phòng máy khảo thí.',
        href: '/exams/thi-thu-vstep-b1-b2-dot-thang-11',
      },
    ],
  },
  {
    id: 'courses',
    label: 'Khóa học',
    href: '/courses',
    megaTitle: 'Chương trình đào tạo IFBBPRO',
    megaSubtitle: 'Các khóa học ngoại ngữ đang mở tuyển sinh theo khung năng lực chuẩn quốc tế',
    megaAllHref: '/courses',
    megaItems: [
      {
        id: 'c-ielts',
        code: 'IELTS',
        title: 'IELTS Academic 5.5 -> 6.5+',
        description: 'Lộ trình từ nền tảng tới luyện đề chuyên sâu 4 kỹ năng.',
        href: '/courses/ielts-academic-55-65',
      },
      {
        id: 'c-toeic-4',
        code: 'TOEIC',
        title: 'TOEIC 4 Kỹ Năng Mục Tiêu 700+',
        description: 'Tối ưu điểm số cho sinh viên xét chuẩn đầu ra và người đi làm.',
        href: '/courses/toeic-4-ky-nang-700',
      },
      {
        id: 'c-toeic-2',
        code: 'TOEIC',
        title: 'TOEIC 2 Kỹ Năng Mục Tiêu 500+',
        description: 'Nắm vững cấu trúc Part 1-7, chiến thuật làm bài nhanh và chính xác.',
        href: '/courses/toeic-2-ky-nang-500',
      },
      {
        id: 'c-vstep',
        code: 'VSTEP',
        title: 'Luyện thi VSTEP B1 - B2 - C1',
        description: 'Bám sát định dạng đề thi đánh giá năng lực 6 bậc tại Việt Nam.',
        href: '/courses/luyen-thi-vstep-b1-c1',
      },
      {
        id: 'c-comm',
        code: 'COMM',
        title: 'Tiếng Anh Giao Tiếp Ứng Dụng',
        description: 'Phản xạ thực tế, phát âm chuẩn và thuyết trình tự tin.',
        href: '/courses/tieng-anh-giao-tiep-ung-dung',
      },
      {
        id: 'c-jpn',
        code: 'JLPT',
        title: 'Tiếng Nhật Sơ Cấp JLPT N5 - N4',
        description: 'Kết hợp hội thoại hằng ngày và ôn thi chứng chỉ N5 - N4.',
        href: '/courses/tieng-nhat-so-cap-jlpt-n5-n4',
      },
      {
        id: 'c-kor',
        code: 'TOPIK',
        title: 'Tiếng Hàn Tổng Hợp TOPIK I - II',
        description: 'Từ nhập môn bảng chữ Hangul đến giao tiếp doanh nghiệp.',
        href: '/courses/tieng-han-tong-hop-topik-1-2',
      },
      {
        id: 'c-chn',
        code: 'HSK',
        title: 'Tiếng Trung Thương Mại HSK 3 - 4',
        description: 'Học Hán tự logic theo bộ thủ, ứng dụng đàm phán và công việc.',
        href: '/courses/tieng-trung-thuong-mai-hsk-3-4',
      },
      {
        id: 'c-ger',
        code: 'GER',
        title: 'Tiếng Đức Cơ Bản A1 - A2',
        description: 'Nền tảng phát âm, ngữ pháp và giao tiếp sinh hoạt chuẩn CEFR.',
        href: '/courses/tieng-duc-co-ban-a1-a2',
      },
    ],
  },
  { id: 'materials', label: 'Tài liệu', href: '/documents' },
  {
    id: 'news',
    label: 'Tin tức',
    href: '/news',
    megaTitle: 'Thông báo & Học vụ',
    megaSubtitle: 'Lịch khai giảng, chính sách học bổng và thông tin học vụ mới nhất',
    megaAllHref: '/news',
    megaItems: [
      {
        id: 'n-open',
        code: 'KG',
        title: 'Lịch khai giảng khóa mới',
        description: 'Danh sách lớp sáng, tối và cuối tuần tại 2 cơ sở IFBBPRO.',
        href: '/news?category=khai_giang',
      },
      {
        id: 'n-exam',
        code: 'KT',
        title: 'Thông báo kỳ thi & khảo thí',
        description: 'Hướng dẫn quy trình phòng máy, lịch thi thử và trả kết quả.',
        href: '/news?category=ky_thi',
      },
      {
        id: 'n-promo',
        code: 'UD',
        title: 'Chính sách ưu đãi học phí',
        description: 'Giảm học phí theo nhóm đăng ký, học viên cũ và sinh viên.',
        href: '/news?category=uu_dai',
      },
      {
        id: 'n-policy',
        code: 'HV',
        title: 'Hoạt động & quy định học vụ',
        description: 'Thủ tục bảo lưu, chuyển ca và lịch câu lạc bộ ngoại ngữ.',
        href: '/news?category=hoc_vu',
      },
    ],
  },
  { id: 'about', label: 'Giới thiệu', href: '/about' },
  { id: 'support', label: 'Hỗ trợ', href: '/support' },
  { id: 'contact', label: 'Liên hệ', href: '/contact' },
];

export const HERO_SLIDES: readonly HeroSlideItem[] = [
  {
    id: 'slide-1',
    eyebrow: 'TUYỂN SINH 2026',
    title: 'Chinh phục ngoại ngữ bài bản',
    subtitle: 'IELTS · TOEIC · Nhật · Hàn · Trung — Lớp nhỏ tối đa 16 học viên.',
    primaryCtaLabel: 'Đăng ký tư vấn',
    primaryCtaHref: '/contact#consultation-form',
    secondaryCtaLabel: 'Xem khóa học',
    secondaryCtaHref: '/courses',
    imageUrl: '/images/hero-campus.jpg',
    imageAlt: 'Không gian phòng học hiện đại tại Trung tâm Ngoại ngữ IFBBPRO',
    captionCode: 'CS-01',
    captionText: 'Lớp tối đa 16 học viên',
  },
  {
    id: 'slide-2',
    eyebrow: 'KHẢO THÍ PHÒNG MÁY',
    title: 'Thi thử chuẩn hóa 4 kỹ năng',
    subtitle: 'Mô phỏng đề thi thật, trả điểm phân tích trong 48 giờ.',
    primaryCtaLabel: 'Xem lịch thi',
    primaryCtaHref: '/exams',
    secondaryCtaLabel: 'Hỗ trợ khảo thí',
    secondaryCtaHref: '/support',
    imageUrl: '/images/exam-center.jpg',
    imageAlt: 'Phòng thi trên máy tính tại Trung tâm Ngoại ngữ IFBBPRO',
    captionCode: 'LAB-04',
    captionText: 'Thi thử định kỳ hàng tuần',
  },
  {
    id: 'slide-3',
    eyebrow: 'ƯU ĐÃI HỌC PHÍ',
    title: 'Hỗ trợ học phí đến 35%',
    subtitle: 'Áp dụng cho sinh viên, nhóm từ 3 bạn và combo 2 khóa.',
    primaryCtaLabel: 'Xem ưu đãi',
    primaryCtaHref: '/news?category=uu_dai',
    secondaryCtaLabel: 'Xem khóa học',
    secondaryCtaHref: '/courses',
    imageUrl: '/images/gallery-workshop.jpg',
    imageAlt: 'Buổi chuyên đề thực hành giao tiếp tại IFBBPRO',
    captionCode: 'PROMO',
    captionText: 'Chia kỳ & bảo lưu linh hoạt',
  },
];

export const PROGRAM_GROUPS: readonly ProgramGroupItem[] = [
  {
    id: 'grp-ielts',
    code: '01 / IELTS',
    title: 'IELTS Học thuật',
    courseCountLabel: '04 cấp độ (4.5 -> 7.5+)',
    summary: 'Luyện 4 kỹ năng chuyên sâu, sửa bài Writing chi tiết và thực hành Speaking 1-1.',
    href: '/courses?group=IELTS',
  },
  {
    id: 'grp-toeic',
    code: '02 / TOEIC',
    title: 'TOEIC Chuẩn đầu ra',
    courseCountLabel: '04 cấp độ (450 -> 800+)',
    summary:
      'Bám sát cấu trúc đề thực tế, tối ưu chiến thuật nghe đọc và phản xạ giao tiếp công sở.',
    href: '/courses?group=TOEIC',
  },
  {
    id: 'grp-comm',
    code: '03 / COMM',
    title: 'Tiếng Anh Giao tiếp',
    courseCountLabel: '03 cấp độ ứng dụng',
    summary: 'Chỉnh phát âm chuẩn, luyện phản xạ thuyết trình, phỏng vấn và hội thoại tình huống.',
    href: '/courses?group=Giao%20ti%E1%BA%BFp',
  },
  {
    id: 'grp-jpn',
    code: '04 / JLPT',
    title: 'Tiếng Nhật JLPT',
    courseCountLabel: 'N5, N4, N3 tổng hợp',
    summary: 'Giáo trình chuẩn Nhật kết hợp câu lạc bộ hội thoại và luyện đề thi định kỳ.',
    href: '/courses?group=Ti%E1%BA%BFng%20Nh%E1%BA%ADt',
  },
  {
    id: 'grp-kor',
    code: '05 / TOPIK',
    title: 'Tiếng Hàn TOPIK',
    courseCountLabel: 'TOPIK I & II',
    summary: 'Học bài bản phát âm, ngữ pháp ứng dụng và văn hóa làm việc tại doanh nghiệp Hàn.',
    href: '/courses?group=Ti%E1%BA%BFng%20H%C3%A0n',
  },
  {
    id: 'grp-chn',
    code: '06 / HSK',
    title: 'Tiếng Trung HSK',
    courseCountLabel: 'HSK 1 -> HSK 5',
    summary: 'Ghi nhớ Hán tự theo hệ thống bộ thủ, nghe nói thực tế phục vụ thương mại.',
    href: '/courses?group=Ti%E1%BA%BFng%20Trung',
  },
];

export const TUITION_DISCOUNT_TIERS: readonly { label: string; condition: string }[] = [
  { label: '-10%', condition: 'Đăng ký trước khai giảng 14 ngày' },
  { label: '-15%', condition: 'Sinh viên có thẻ còn hiệu lực' },
  { label: '-20%', condition: 'Nhóm đăng ký từ 03 học viên' },
  { label: '-25%', condition: 'Học viên cũ học tiếp cấp độ' },
  { label: '-30%', condition: 'Đăng ký combo 02 khóa liên tiếp' },
  { label: '-35%', condition: 'Học bổng đầu vào điểm xuất sắc' },
];

export const FEATURED_COURSES: readonly PortalCourseItem[] = [
  {
    id: 1,
    slug: 'ielts-academic-55-65',
    courseCode: 'IFB-IEL-65',
    languageGroup: 'IELTS',
    title: 'IELTS Academic 5.5 -> 6.5+',
    summary:
      'Luyện chuyên sâu 4 kỹ năng với bộ đề cập nhật, chấm chữa Writing chi tiết và thi thử phòng máy hằng tuần.',
    levelLabel: 'Trung cấp',
    durationWeeks: 10,
    sessionsCount: 30,
    originalFee: 5800000,
    promoFee: 4060000,
    discountPercent: 30,
    enrollmentStatus: 'open',
    thumbnailUrl: '/images/course-academic.jpg',
  },
  {
    id: 2,
    slug: 'toeic-4-ky-nang-700',
    courseCode: 'IFB-TOE-70',
    languageGroup: 'TOEIC',
    title: 'TOEIC 4 Kỹ Năng Mục Tiêu 700+',
    summary:
      'Củng cố ngữ pháp trọng tâm, phản xạ nghe hiểu Part 1-4 và luyện Speaking/Writing chuẩn công sở.',
    levelLabel: 'Cơ bản -> Khá',
    durationWeeks: 8,
    sessionsCount: 24,
    originalFee: 3900000,
    promoFee: 2925000,
    discountPercent: 25,
    enrollmentStatus: 'open',
    thumbnailUrl: '/images/hero-campus.jpg',
  },
  {
    id: 3,
    slug: 'tieng-anh-giao-tiep-ung-dung',
    courseCode: 'IFB-COM-01',
    languageGroup: 'Giao tiếp',
    title: 'Tiếng Anh Giao Tiếp Ứng Dụng',
    summary:
      'Thực hành tình huống phỏng vấn, thuyết trình và hội thoại nhóm nhỏ tối đa 14 học viên mỗi lớp.',
    levelLabel: 'Mọi trình độ',
    durationWeeks: 8,
    sessionsCount: 24,
    originalFee: 3400000,
    promoFee: 2720000,
    discountPercent: 20,
    enrollmentStatus: 'open',
    thumbnailUrl: '/images/about-students.jpg',
  },
  {
    id: 4,
    slug: 'tieng-nhat-so-cap-jlpt-n5-n4',
    courseCode: 'IFB-JPN-N4',
    languageGroup: 'Tiếng Nhật',
    title: 'Tiếng Nhật Sơ Cấp JLPT N5 - N4',
    summary:
      'Xây dựng nền tảng bảng chữ cái, mẫu câu giao tiếp thực tế và giải đề đọc hiểu JLPT theo lộ trình.',
    levelLabel: 'Sơ cấp',
    durationWeeks: 12,
    sessionsCount: 36,
    originalFee: 4600000,
    promoFee: 3680000,
    discountPercent: 20,
    enrollmentStatus: 'open',
    thumbnailUrl: '/images/gallery-workshop.jpg',
  },
  {
    id: 5,
    slug: 'tieng-han-tong-hop-topik-1-2',
    courseCode: 'IFB-KOR-T2',
    languageGroup: 'Tiếng Hàn',
    title: 'Tiếng Hàn Tổng Hợp TOPIK I - II',
    summary:
      'Phát âm chuẩn ngay từ buổi đầu, luyện viết đoạn ngắn và hệ thống từ vựng giao tiếp doanh nghiệp.',
    levelLabel: 'Sơ - Trung cấp',
    durationWeeks: 10,
    sessionsCount: 30,
    originalFee: 4400000,
    promoFee: 3520000,
    discountPercent: 20,
    enrollmentStatus: 'open',
    thumbnailUrl: '/images/support-desk.jpg',
  },
  {
    id: 6,
    slug: 'tieng-trung-thuong-mai-hsk-3-4',
    courseCode: 'IFB-CHN-H4',
    languageGroup: 'Tiếng Trung',
    title: 'Tiếng Trung Thương Mại HSK 3 - 4',
    summary:
      'Tập trung phản xạ nghe nói, nhận diện Hán tự theo bộ thủ và từ vựng giao dịch thương mại thực tế.',
    levelLabel: 'Trung cấp',
    durationWeeks: 10,
    sessionsCount: 30,
    originalFee: 4500000,
    promoFee: 3600000,
    discountPercent: 20,
    enrollmentStatus: 'upcoming',
    thumbnailUrl: '/images/exam-center.jpg',
  },
];

export const WHY_CHOOSE_ITEMS: readonly WhyChooseItem[] = [
  {
    id: 'why-1',
    indexLabel: '01',
    title: 'Lộ trình đo lường rõ ràng',
    description:
      'Mọi học viên đều kiểm tra đầu vào, theo dõi điểm chuyên cần và đánh giá giữa kỳ minh bạch.',
  },
  {
    id: 'why-2',
    indexLabel: '02',
    title: 'Sĩ số lớp nhỏ, tương tác cao',
    description:
      'Giới hạn 14 - 16 học viên/lớp để giảng viên kèm phát âm và sửa bài trực tiếp trong từng buổi.',
  },
  {
    id: 'why-3',
    indexLabel: '03',
    title: 'Lịch học và lịch thi linh hoạt',
    description:
      'Bố trí đều các ca sáng, tối 2-4-6 / 3-5-7 và cuối tuần, hỗ trợ chuyển ca khi trùng lịch học chính khóa.',
  },
  {
    id: 'why-4',
    indexLabel: '04',
    title: 'Học vụ đồng hành xuyên suốt',
    description:
      'Thông báo lịch học, nhắc lịch kiểm tra và tiếp nhận hỗ trợ bảo lưu nhanh qua nhiều kênh trực tuyến.',
  },
];

export const STUDENT_FEEDBACKS: readonly FeedbackItem[] = [
  {
    id: 'fb-1',
    studentName: 'Nguyễn Minh Khang',
    courseLabel: 'Lớp IELTS Academic IFB-IEL-65',
    achievement: 'Đạt 7.0 IELTS sau 10 tuần',
    quote:
      'Giảng viên sửa từng đoạn Writing rất kỹ và chỉ rõ lỗi lập luận. Nhờ thi thử phòng máy mỗi tuần nên vào phòng thi thật mình giữ tâm lý rất vững.',
    rating: 5,
  },
  {
    id: 'fb-2',
    studentName: 'Trần Ngọc Thảo Vy',
    courseLabel: 'Lớp TOEIC 4 Kỹ Năng IFB-TOE-70',
    achievement: 'Đạt 785 điểm TOEIC',
    quote:
      'Tài liệu tóm gọn trọng tâm, không lan man. Bộ phận học vụ nhắc lịch học bù và gửi kết quả kiểm tra giữa kỳ rất kịp thời.',
    rating: 5,
  },
  {
    id: 'fb-3',
    studentName: 'Lê Hoàng Gia Bảo',
    courseLabel: 'Lớp Tiếng Nhật JLPT N4',
    achievement: 'Đỗ JLPT N4 ngay lần thi đầu',
    quote:
      'Lớp ít người nên buổi nào cũng được luyện hội thoại với giáo viên. Cách phân tách Kanji theo nhóm giúp mình nhớ từ nhanh hơn hẳn.',
    rating: 5,
  },
  {
    id: 'fb-4',
    studentName: 'Phạm Quỳnh Anh',
    courseLabel: 'Lớp Giao tiếp Ứng dụng',
    achievement: 'Tự tin thuyết trình tiếng Anh',
    quote:
      'Trước đây mình rất ngại nói vì sợ sai ngữ pháp. Sau 2 tháng thực hành tình huống thực tế ở IFBBPRO, mình đã vượt qua vòng phỏng vấn tiếng Anh.',
    rating: 5,
  },
  {
    id: 'fb-5',
    studentName: 'Đỗ Quốc Thịnh',
    courseLabel: 'Lớp Tiếng Hàn TOPIK I - II',
    achievement: 'Đạt TOPIK cấp 3',
    quote:
      'Lịch học buổi tối cực kỳ phù hợp với sinh viên đi thực tập. Học phí minh bạch ngay từ đầu và được hỗ trợ chia đợt rất thoải mái.',
    rating: 5,
  },
  {
    id: 'fb-6',
    studentName: 'Võ Thị Thanh Trúc',
    courseLabel: 'Lớp Tiếng Trung Thương mại HSK 4',
    achievement: 'Hoàn thành HSK 4 - 268/300',
    quote:
      'Các chủ đề giao dịch, email và đàm phán trong giáo trình áp dụng ngay được vào công việc hằng ngày tại công ty xuất nhập khẩu.',
    rating: 5,
  },
];

export const GALLERY_PHOTOS: readonly GalleryPhotoItem[] = [
  {
    id: 'gal-1',
    title: 'Không gian học tập & tự học mở',
    category: 'Cơ sở vật chất',
    imageUrl: '/images/hero-campus.jpg',
    alt: 'Phòng học rộng sáng của Trung tâm Ngoại ngữ IFBBPRO',
  },
  {
    id: 'gal-2',
    title: 'Chuyên đề thực hành kỹ năng nói',
    category: 'Hoạt động học thuật',
    imageUrl: '/images/gallery-workshop.jpg',
    alt: 'Giảng viên điều phối buổi thảo luận tiếng Anh tại IFBBPRO',
  },
  {
    id: 'gal-3',
    title: 'Phòng thi đánh giá năng lực trên máy',
    category: 'Khảo thí chuẩn hóa',
    imageUrl: '/images/exam-center.jpg',
    alt: 'Phòng máy phục vụ kỳ thi thử và kiểm tra xếp lớp',
  },
];

export const PORTAL_STATS: readonly StatMetricItem[] = [
  { id: 'st-1', value: '06+', label: 'Chương trình ngoại ngữ đang đào tạo' },
  { id: 'st-2', value: '24+', label: 'Lớp khai giảng đều đặn mỗi tháng' },
  { id: 'st-3', value: '04', label: 'Kênh hỗ trợ học vụ & khảo thí trực tuyến' },
  { id: 'st-4', value: '02', label: 'Cơ sở phòng học & phòng thi máy tại TP.HCM' },
];

export const SUPPORT_CHANNELS: readonly SupportChannelItem[] = [
  {
    id: 'sup-1',
    department: 'TUYỂN SINH',
    title: 'Tư vấn lộ trình & xếp lớp',
    detail: 'Hỗ trợ chọn khóa học phù hợp mục tiêu điểm số và lịch trống cá nhân.',
    schedule: '07:30 - 20:30 hằng ngày',
    actionLabel: 'Đặt lịch tư vấn',
    href: '/contact#consultation-form',
    imageUrl: '/images/support-desk.jpg',
  },
  {
    id: 'sup-2',
    department: 'HỌC VỤ',
    title: 'Chuyển lớp, học bù & bảo lưu',
    detail: 'Tiếp nhận và xử lý hồ sơ học vụ minh bạch trong vòng 24 giờ làm việc.',
    schedule: 'Thứ 2 - Thứ 7',
    actionLabel: 'Xem thông báo học vụ',
    href: '/news?category=hoc_vu',
    imageUrl: '/images/about-students.jpg',
  },
  {
    id: 'sup-3',
    department: 'KHẢO THÍ',
    title: 'Đăng ký thi thử & tra cứu điểm',
    detail: 'Hướng dẫn lịch thi định kỳ, phòng thi, danh sách dự thi và nhận phiếu điểm.',
    schedule: 'Thứ 2 - Chủ nhật',
    actionLabel: 'Xem lịch thi',
    href: '/exams',
    imageUrl: '/images/exam-center.jpg',
  },
  {
    id: 'sup-4',
    department: 'TÀI CHÍNH',
    title: 'Học phí, hóa đơn & ưu đãi',
    detail: 'Giải đáp chính sách giảm học phí theo nhóm, chia kỳ và xuất hóa đơn điện tử.',
    schedule: '08:00 - 17:30 (T2 - T7)',
    actionLabel: 'Xem mức ưu đãi',
    href: '/news?category=uu_dai',
    imageUrl: '/images/course-academic.jpg',
  },
];

export const EXAM_SCHEDULES: readonly ExamScheduleItem[] = [
  {
    id: 1,
    slug: 'thi-thu-ielts-academic-4-ky-nang-thang-12',
    scheduleCode: 'EX-2026-12A',
    title: 'Kỳ thi thử IELTS Academic 4 kỹ năng trên máy tính (Đợt tháng 12)',
    eventDate: '20/12/2026',
    timeSlot: '08:00 - 11:30',
    location: 'Phòng Lab 201 - Cơ sở 1, 128 Nguyễn Văn Cừ',
    registrationStatus: 'open',
    summary:
      'Thi trọn bộ Listening, Reading, Writing trên giao diện máy tính tiêu chuẩn và Speaking 1-1 cùng giảng viên.',
    thumbnailUrl: '/images/exam-center.jpg',
  },
  {
    id: 2,
    slug: 'danh-gia-nang-luc-toeic-nghe-doc-chuan-dau-ra',
    scheduleCode: 'EX-2026-12B',
    title: 'Đợt đánh giá năng lực TOEIC Nghe - Đọc chuẩn đầu ra',
    eventDate: '27/12/2026',
    timeSlot: '13:30 - 16:00',
    location: 'Hội trường B - Cơ sở 1, 128 Nguyễn Văn Cừ',
    registrationStatus: 'closing_soon',
    summary:
      'Cấp phiếu phân tích chi tiết tỷ lệ đúng theo từng dạng câu hỏi Part 1 đến Part 7 sau 02 ngày làm việc.',
    thumbnailUrl: '/images/course-academic.jpg',
  },
  {
    id: 3,
    slug: 'kiem-tra-xep-lop-mien-phi-dau-thang-01',
    scheduleCode: 'EX-2027-01A',
    title: 'Kiểm tra xếp lớp miễn phí khóa khai giảng đầu tháng 01',
    eventDate: '03/01/2027',
    timeSlot: '08:30 - 17:00 (nhiều ca)',
    location: 'Khu vực Khảo thí tầng 1 - Cơ sở 1 & Cơ sở 2',
    registrationStatus: 'open',
    summary:
      'Dành cho học viên mới muốn xác định chính xác trình độ Tiếng Anh, Nhật, Hàn hoặc Trung trước khi ghi danh.',
    thumbnailUrl: '/images/support-desk.jpg',
  },
];

export const QUICK_CONTACT_CARDS: readonly QuickContactCardItem[] = [
  {
    id: 'qc-1',
    title: 'Tổng đài tư vấn',
    value: BRAND_CONTACT.hotline,
    description: 'Tiếp nhận thắc mắc tuyển sinh, xếp lớp và lịch khai giảng mới nhất.',
    actionLabel: 'Gọi tư vấn ngay',
    href: BRAND_CONTACT.hotlineHref,
  },
  {
    id: 'qc-2',
    title: 'Email phòng học vụ',
    value: BRAND_CONTACT.email,
    description: 'Gửi yêu cầu bảo lưu, chuyển ca, xác nhận chứng nhận học tập.',
    actionLabel: 'Gửi email hỗ trợ',
    href: `mailto:${BRAND_CONTACT.email}`,
  },
  {
    id: 'qc-3',
    title: 'Văn phòng ghi danh',
    value: '128 Nguyễn Văn Cừ',
    description: 'Mở cửa từ Thứ 2 đến Chủ nhật, hỗ trợ kiểm tra trình độ trực tiếp.',
    actionLabel: 'Đăng ký hẹn lịch',
    href: '/contact#consultation-form',
  },
  {
    id: 'qc-4',
    title: 'Thông báo học vụ',
    value: 'Cập nhật hàng tuần',
    description: 'Theo dõi lịch khai giảng, lịch thi thử và chính sách học bổng.',
    actionLabel: 'Xem thông báo',
    href: '/news',
  },
];

export const FEATURED_ANNOUNCEMENTS: readonly AnnouncementItem[] = [
  {
    id: 1,
    category: 'khai_giang',
    categoryLabel: 'Khai giảng',
    title: 'Thông báo mở đăng ký các lớp IELTS & TOEIC khai giảng đợt cuối tháng 12',
    slug: 'khai-giang-ielts-toeic-dot-cuoi-thang-12',
    excerpt:
      'Bổ sung 12 lớp ca tối 2-4-6, 3-5-7 và lớp tăng tốc cuối tuần dành cho sinh viên chuẩn bị xét chuẩn đầu ra.',
    publishedAt: '15/12/2026',
    thumbnailUrl: '/images/hero-campus.jpg',
  },
  {
    id: 2,
    category: 'ky_thi',
    categoryLabel: 'Kỳ thi',
    title: 'Hướng dẫn quy trình dự thi đánh giá năng lực trên máy tính tại Phòng Lab 201',
    slug: 'huong-dan-quy-trinh-du-thi-phong-lab-201',
    excerpt:
      'Lưu ý giấy tờ tùy thân cần mang theo, thời gian có mặt làm thủ tục và quy định phòng thi chuẩn hóa.',
    publishedAt: '14/12/2026',
    thumbnailUrl: '/images/exam-center.jpg',
  },
  {
    id: 3,
    category: 'uu_dai',
    categoryLabel: 'Ưu đãi',
    title: 'Chính sách hỗ trợ học phí theo nhóm sinh viên và đăng ký sớm học kỳ mới',
    slug: 'chinh-sach-ho-tro-hoc-phi-nhom-sinh-vien',
    excerpt:
      'Áp dụng mức giảm từ 10% đến 35% tùy điều kiện hồ sơ, hỗ trợ chia học phí 2 đợt không phát sinh phụ phí.',
    publishedAt: '12/12/2026',
    thumbnailUrl: '/images/course-academic.jpg',
  },
  {
    id: 4,
    category: 'hoc_vu',
    categoryLabel: 'Học vụ',
    title: 'Lịch sinh hoạt Câu lạc bộ Tiếng Anh Giao tiếp & Workshop phát âm chuẩn',
    slug: 'lich-clb-tieng-anh-giao-tiep-thang-12',
    excerpt:
      'Mở cửa miễn phí cho toàn bộ học viên đang theo học tại IFBBPRO vào sáng Chủ nhật tuần thứ 2 và tuần thứ 4.',
    publishedAt: '10/12/2026',
    thumbnailUrl: '/images/gallery-workshop.jpg',
  },
  {
    id: 5,
    category: 'hoc_vu',
    categoryLabel: 'Học vụ',
    title: 'Cập nhật quy trình đăng ký chuyển ca học và bảo lưu học phần trực tuyến',
    slug: 'cap-nhat-quy-trinh-chuyen-ca-bao-luu',
    excerpt:
      'Học viên gửi yêu cầu trước tối thiểu 03 ngày làm việc để bộ phận học vụ sắp xếp lớp tương đương phù hợp.',
    publishedAt: '08/12/2026',
    thumbnailUrl: '/images/support-desk.jpg',
  },
  {
    id: 6,
    category: 'khai_giang',
    categoryLabel: 'Khai giảng',
    title: 'Mở lớp tiếng Nhật JLPT N5-N4 và tiếng Hàn TOPIK I dành cho người mới bắt đầu',
    slug: 'mo-lop-tieng-nhat-jlpt-tieng-han-topik',
    excerpt:
      'Thiết kế riêng cho người học từ con số 0, kết hợp thực hành giao tiếp thực tế và ôn luyện cấu trúc đề thi.',
    publishedAt: '06/12/2026',
    thumbnailUrl: '/images/about-students.jpg',
  },
];

export function formatVnd(amount: number): string {
  return `${new Intl.NumberFormat('vi-VN').format(amount)} đ`;
}
