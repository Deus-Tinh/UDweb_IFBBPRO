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
  scheduleCode: string;
  title: string;
  eventDate: string;
  timeSlot: string;
  location: string;
  registrationStatus: 'open' | 'closing_soon' | 'closed';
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
  { id: 'home', label: 'Trang chủ', href: '#hero-portal' },
  {
    id: 'exams',
    label: 'Kỳ thi',
    href: '#exam-schedules',
    megaTitle: 'Kỳ thi & Đánh giá năng lực',
    megaSubtitle: 'Lịch thi định kỳ, thi thử phòng máy và hướng dẫn nhận chứng chỉ tại IFBBPRO',
    megaAllHref: '#exam-schedules',
    megaItems: [
      {
        id: 'exam-ielts',
        code: 'EX-01',
        title: 'Thi thử IELTS trên máy tính',
        description: 'Mô phỏng trọn vẹn 4 kỹ năng, trả điểm chi tiết trong 48 giờ.',
        href: '#exam-schedules',
      },
      {
        id: 'exam-toeic',
        code: 'EX-02',
        title: 'Đánh giá đầu ra TOEIC nội bộ',
        description: 'Kiểm tra Nghe - Đọc và 4 kỹ năng cho sinh viên và người đi làm.',
        href: '#exam-schedules',
      },
      {
        id: 'exam-placement',
        code: 'EX-03',
        title: 'Kiểm tra xếp lớp miễn phí',
        description: 'Đo chính xác trình độ hiện tại để thiết kế lộ trình cá nhân hóa.',
        href: '#consultation-register',
      },
      {
        id: 'exam-jlpt',
        code: 'EX-04',
        title: 'Luyện đề chuẩn JLPT N5 - N3',
        description: 'Tổng ôn ngữ pháp, Kanji và kỹ năng phân bổ thời gian làm bài.',
        href: '#exam-schedules',
      },
      {
        id: 'exam-topik',
        code: 'EX-05',
        title: 'Thi thử TOPIK I - II định kỳ',
        description: 'Chấm điểm tự động và nhận xét kỹ năng viết từ giảng viên.',
        href: '#exam-schedules',
      },
      {
        id: 'exam-hsk',
        code: 'EX-06',
        title: 'Đánh giá năng lực HSK 3 - 5',
        description: 'Cập nhật cấu trúc đề mới và tiêu chuẩn đầu ra thương mại.',
        href: '#exam-schedules',
      },
    ],
  },
  {
    id: 'courses',
    label: 'Khóa học',
    href: '#featured-courses',
    megaTitle: 'Chương trình đào tạo IFBBPRO',
    megaSubtitle: '6 nhóm ngoại ngữ trọng tâm thiết kế theo khung năng lực chuẩn quốc tế',
    megaAllHref: '#featured-courses',
    megaItems: [
      {
        id: 'c-ielts',
        code: 'IELTS',
        title: 'IELTS Học thuật 5.0 - 7.5+',
        description: 'Lộ trình từ nền tảng tới luyện đề chuyên sâu 4 kỹ năng.',
        href: '#featured-courses',
      },
      {
        id: 'c-toeic',
        code: 'TOEIC',
        title: 'TOEIC 2 & 4 Kỹ năng',
        description: 'Tối ưu điểm số từ 500 đến 800+ cho sinh viên và nhân sự văn phòng.',
        href: '#featured-courses',
      },
      {
        id: 'c-comm',
        code: 'COMM',
        title: 'Tiếng Anh Giao tiếp Ứng dụng',
        description: 'Phản xạ thực tế, phát âm chuẩn và thuyết trình tự tin.',
        href: '#featured-courses',
      },
      {
        id: 'c-jpn',
        code: 'JLPT',
        title: 'Tiếng Nhật Sơ - Trung cấp',
        description: 'Kết hợp hội thoại hằng ngày và ôn thi chứng chỉ N5 - N3.',
        href: '#featured-courses',
      },
      {
        id: 'c-kor',
        code: 'TOPIK',
        title: 'Tiếng Hàn Tổng hợp',
        description: 'Từ nhập môn bảng chữ Hangul đến giao tiếp doanh nghiệp.',
        href: '#featured-courses',
      },
      {
        id: 'c-chn',
        code: 'HSK',
        title: 'Tiếng Trung Thương mại',
        description: 'Học Hán tự logic theo bộ thủ, ứng dụng đàm phán và công việc.',
        href: '#featured-courses',
      },
    ],
  },
  { id: 'materials', label: 'Tài liệu', href: '#program-groups' },
  {
    id: 'news',
    label: 'Tin tức',
    href: '#featured-news',
    megaTitle: 'Thông báo & Học vụ',
    megaSubtitle: 'Lịch khai giảng, chính sách học bổng và thông tin học vụ mới nhất',
    megaAllHref: '#featured-news',
    megaItems: [
      {
        id: 'n-open',
        code: 'KG',
        title: 'Lịch khai giảng tháng mới',
        description: 'Danh sách lớp sáng, tối và cuối tuần tại 2 cơ sở IFBBPRO.',
        href: '#featured-news',
      },
      {
        id: 'n-policy',
        code: 'HV',
        title: 'Quy định bảo lưu & chuyển lớp',
        description: 'Hướng dẫn thủ tục học vụ minh bạch, xử lý trong 24 giờ.',
        href: '#featured-news',
      },
      {
        id: 'n-promo',
        code: 'UD',
        title: 'Chính sách ưu đãi học phí',
        description: 'Giảm học phí theo nhóm đăng ký, học viên cũ và sinh viên.',
        href: '#tuition-promo',
      },
    ],
  },
  { id: 'about', label: 'Giới thiệu', href: '#about-center' },
  { id: 'support', label: 'Hỗ trợ', href: '#support-channels' },
  { id: 'contact', label: 'Liên hệ', href: '#quick-contact' },
];

export const HERO_SLIDES: readonly HeroSlideItem[] = [
  {
    id: 'slide-1',
    eyebrow: 'TUYỂN SINH KHÓA MỚI | ĐÀO TẠO NGOẠI NGỮ',
    title: 'Lộ trình ngoại ngữ bài bản, cam kết tiến bộ theo từng chặng',
    subtitle:
      'Chương trình IELTS, TOEIC, Giao tiếp và Nhật - Hàn - Trung với sĩ số lớp nhỏ, kiểm tra đầu vào miễn phí và theo dõi chuyên cần minh bạch.',
    primaryCtaLabel: 'Đăng ký tư vấn ngay',
    primaryCtaHref: '#consultation-register',
    secondaryCtaLabel: 'Xem lịch khai giảng',
    secondaryCtaHref: '#featured-courses',
    imageUrl: '/images/hero-campus.jpg',
    imageAlt: 'Không gian phòng học hiện đại tại Trung tâm Ngoại ngữ IFBBPRO',
    captionCode: 'CS-01',
    captionText: 'Phòng học chuẩn âm thanh & lớp tối đa 16 học viên',
  },
  {
    id: 'slide-2',
    eyebrow: 'KHẢO THÍ & ĐÁNH GIÁ NĂNG LỰC',
    title: 'Hệ thống thi thử phòng máy chuẩn hóa kết quả 4 kỹ năng',
    subtitle:
      'Trải nghiệm quy trình thi nghiêm túc, phân tích điểm mạnh yếu theo từng tiêu chí và nhận khuyến nghị học bù trực tiếp từ giảng viên.',
    primaryCtaLabel: 'Xem lịch thi gần nhất',
    primaryCtaHref: '#exam-schedules',
    secondaryCtaLabel: 'Kênh hỗ trợ khảo thí',
    secondaryCtaHref: '#support-channels',
    imageUrl: '/images/exam-center.jpg',
    imageAlt: 'Phòng thi trên máy tính tại Trung tâm Ngoại ngữ IFBBPRO',
    captionCode: 'LAB-04',
    captionText: 'Hệ thống phòng máy đánh giá đầu vào & thi thử hàng tuần',
  },
  {
    id: 'slide-3',
    eyebrow: 'ƯU ĐÃI HỌC PHÍ HỌC KỲ MỚI',
    title: 'Chính sách hỗ trợ học phí linh hoạt đến 35% cho học viên',
    subtitle:
      'Áp dụng cho sinh viên đăng ký sớm, đăng ký theo nhóm từ 3 bạn và học viên đăng ký trọn lộ trình hai cấp độ liên tiếp.',
    primaryCtaLabel: 'Xem chính sách ưu đãi',
    primaryCtaHref: '#tuition-promo',
    secondaryCtaLabel: 'Khám phá khóa học',
    secondaryCtaHref: '#featured-courses',
    imageUrl: '/images/gallery-workshop.jpg',
    imageAlt: 'Buổi chuyên đề thực hành giao tiếp tại IFBBPRO',
    captionCode: 'PROMO',
    captionText: 'Hỗ trợ chia kỳ học phí và bảo lưu linh hoạt',
  },
];

export const PROGRAM_GROUPS: readonly ProgramGroupItem[] = [
  {
    id: 'grp-ielts',
    code: '01 / IELTS',
    title: 'IELTS Học thuật',
    courseCountLabel: '04 cấp độ (4.5 -> 7.5+)',
    summary: 'Luyện 4 kỹ năng chuyên sâu, sửa bài Writing chi tiết và thực hành Speaking 1-1.',
    href: '#featured-courses',
  },
  {
    id: 'grp-toeic',
    code: '02 / TOEIC',
    title: 'TOEIC Chuẩn đầu ra',
    courseCountLabel: '04 cấp độ (450 -> 800+)',
    summary:
      'Bám sát cấu trúc đề thực tế, tối ưu chiến thuật nghe đọc và phản xạ giao tiếp công sở.',
    href: '#featured-courses',
  },
  {
    id: 'grp-comm',
    code: '03 / COMM',
    title: 'Tiếng Anh Giao tiếp',
    courseCountLabel: '03 cấp độ ứng dụng',
    summary: 'Chỉnh phát âm chuẩn, luyện phản xạ thuyết trình, phỏng vấn và hội thoại tình huống.',
    href: '#featured-courses',
  },
  {
    id: 'grp-jpn',
    code: '04 / JLPT',
    title: 'Tiếng Nhật JLPT',
    courseCountLabel: 'N5, N4, N3 tổng hợp',
    summary: 'Giáo trình chuẩn Nhật kết hợp câu lạc bộ hội thoại và luyện đề thi định kỳ.',
    href: '#featured-courses',
  },
  {
    id: 'grp-kor',
    code: '05 / TOPIK',
    title: 'Tiếng Hàn TOPIK',
    courseCountLabel: 'TOPIK I & II',
    summary: 'Học bài bản phát âm, ngữ pháp ứng dụng và văn hóa làm việc tại doanh nghiệp Hàn.',
    href: '#featured-courses',
  },
  {
    id: 'grp-chn',
    code: '06 / HSK',
    title: 'Tiếng Trung HSK',
    courseCountLabel: 'HSK 1 -> HSK 5',
    summary: 'Ghi nhớ Hán tự theo hệ thống bộ thủ, nghe nói thực tế phục vụ thương mại.',
    href: '#featured-courses',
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
    href: '#consultation-register',
    imageUrl: '/images/support-desk.jpg',
  },
  {
    id: 'sup-2',
    department: 'HỌC VỤ',
    title: 'Chuyển lớp, học bù & bảo lưu',
    detail: 'Tiếp nhận và xử lý hồ sơ học vụ minh bạch trong vòng 24 giờ làm việc.',
    schedule: 'Thứ 2 - Thứ 7',
    actionLabel: 'Xem thông báo học vụ',
    href: '#featured-news',
    imageUrl: '/images/about-students.jpg',
  },
  {
    id: 'sup-3',
    department: 'KHẢO THÍ',
    title: 'Đăng ký thi thử & tra cứu điểm',
    detail: 'Hướng dẫn lịch thi định kỳ, phòng thi, danh sách dự thi và nhận phiếu điểm.',
    schedule: 'Thứ 2 - Chủ nhật',
    actionLabel: 'Xem lịch thi',
    href: '#exam-schedules',
    imageUrl: '/images/exam-center.jpg',
  },
  {
    id: 'sup-4',
    department: 'TÀI CHÍNH',
    title: 'Học phí, hóa đơn & ưu đãi',
    detail: 'Giải đáp chính sách giảm học phí theo nhóm, chia kỳ và xuất hóa đơn điện tử.',
    schedule: '08:00 - 17:30 (T2 - T7)',
    actionLabel: 'Xem mức ưu đãi',
    href: '#tuition-promo',
    imageUrl: '/images/course-academic.jpg',
  },
];

export const EXAM_SCHEDULES: readonly ExamScheduleItem[] = [
  {
    id: 1,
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
    href: '#consultation-register',
  },
  {
    id: 'qc-4',
    title: 'Thông báo học vụ',
    value: 'Cập nhật hàng tuần',
    description: 'Theo dõi lịch khai giảng, lịch thi thử và chính sách học bổng.',
    actionLabel: 'Xem thông báo',
    href: '#featured-news',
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
