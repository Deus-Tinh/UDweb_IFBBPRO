import type { FeatureModuleInfo } from '@/shared/types';

export const PROJECT_MODULES: readonly FeatureModuleInfo[] = [
  {
    id: 'auth',
    name: 'Authentication & Authorization',
    directory: 'src/features/auth',
    description: 'Đăng nhập, phân quyền vai trò và quản lý phiên làm việc.',
  },
  {
    id: 'students',
    name: 'Students',
    directory: 'src/features/students',
    description: 'Hồ sơ học viên, trạng thái học tập và lịch sử liên hệ.',
  },
  {
    id: 'teachers',
    name: 'Teachers',
    directory: 'src/features/teachers',
    description: 'Hồ sơ giảng viên, chuyên môn và phân công giảng dạy.',
  },
  {
    id: 'courses',
    name: 'Courses',
    directory: 'src/features/courses',
    description: 'Danh mục khóa học, trình độ, lộ trình và học phí chuẩn.',
  },
  {
    id: 'classes',
    name: 'Classes',
    directory: 'src/features/classes',
    description: 'Quản lý lớp học, sĩ số, phòng học và trạng thái mở lớp.',
  },
  {
    id: 'schedules',
    name: 'Schedules',
    directory: 'src/features/schedules',
    description: 'Thời khóa biểu, ca học và phân bổ lịch dạy/học.',
  },
  {
    id: 'enrollments',
    name: 'Enrollments',
    directory: 'src/features/enrollments',
    description: 'Đăng ký khóa học, xếp lớp, chuyển lớp và bảo lưu.',
  },
  {
    id: 'tuition',
    name: 'Tuition',
    directory: 'src/features/tuition',
    description: 'Hóa đơn học phí, công nợ và trạng thái thanh toán.',
  },
  {
    id: 'attendance',
    name: 'Attendance',
    directory: 'src/features/attendance',
    description: 'Điểm danh theo buổi học và theo dõi chuyên cần.',
  },
  {
    id: 'grades',
    name: 'Grades',
    directory: 'src/features/grades',
    description: 'Nhập điểm kiểm tra, đánh giá cuối khóa và kết quả học tập.',
  },
  {
    id: 'reports',
    name: 'Reports',
    directory: 'src/features/reports',
    description: 'Thống kê doanh thu, sĩ số, chuyên cần và báo cáo vận hành.',
  },
] as const;
