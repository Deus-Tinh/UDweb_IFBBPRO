import { createBrowserRouter } from 'react-router-dom';
import { ProtectedRoute, WORKSPACE_ROUTE_ROLES } from '@/features/auth';
import { MainLayout, WorkspaceLayout } from '@/layouts';
import { AboutPage } from '@/pages/AboutPage';
import { AdminWorkspacePage } from '@/pages/AdminWorkspacePage';
import { ArchitecturePage } from '@/pages/ArchitecturePage';
import { ContactPage } from '@/pages/ContactPage';
import { CourseDetailPage } from '@/pages/CourseDetailPage';
import { CoursesPage } from '@/pages/CoursesPage';
import { DocumentsPage } from '@/pages/DocumentsPage';
import { ExamDetailPage } from '@/pages/ExamDetailPage';
import { ExamsPage } from '@/pages/ExamsPage';
import { ForbiddenPage } from '@/pages/ForbiddenPage';
import { HomePage } from '@/pages/HomePage';
import { LoginPage } from '@/pages/LoginPage';
import { NewsDetailPage } from '@/pages/NewsDetailPage';
import { NewsPage } from '@/pages/NewsPage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { PortalShellPage } from '@/pages/PortalShellPage';
import { StaffWorkspacePage } from '@/pages/StaffWorkspacePage';
import { StudentWorkspacePage } from '@/pages/StudentWorkspacePage';
import { SupportPage } from '@/pages/SupportPage';
import { TeacherWorkspacePage } from '@/pages/TeacherWorkspacePage';
import { ROUTES } from '@/shared/constants';

export const router = createBrowserRouter([
  {
    path: ROUTES.HOME,
    element: <PortalShellPage />,
    children: [
      {
        index: true,
        element: <HomePage />,
      },
      {
        path: 'static',
        element: <HomePage />,
      },
      {
        path: 'exams',
        element: <ExamsPage />,
      },
      {
        path: 'exams/:slug',
        element: <ExamDetailPage />,
      },
      {
        path: 'courses',
        element: <CoursesPage />,
      },
      {
        path: 'courses/:slug',
        element: <CourseDetailPage />,
      },
      {
        path: 'documents',
        element: <DocumentsPage />,
      },
      {
        path: 'news',
        element: <NewsPage />,
      },
      {
        path: 'news/:slug',
        element: <NewsDetailPage />,
      },
      {
        path: 'about',
        element: <AboutPage />,
      },
      {
        path: 'support',
        element: <SupportPage />,
      },
      {
        path: 'contact',
        element: <ContactPage />,
      },
      {
        path: '*',
        element: <NotFoundPage />,
      },
    ],
  },
  {
    path: ROUTES.LOGIN,
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <LoginPage />,
      },
    ],
  },
  {
    path: ROUTES.FORBIDDEN,
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <ForbiddenPage />,
      },
    ],
  },
  {
    path: ROUTES.ARCHITECTURE,
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <ArchitecturePage />,
      },
    ],
  },
  {
    path: ROUTES.ADMIN,
    element: <ProtectedRoute allowedRoles={WORKSPACE_ROUTE_ROLES.admin} />,
    children: [
      {
        element: <WorkspaceLayout />,
        children: [
          {
            index: true,
            element: <AdminWorkspacePage />,
          },
        ],
      },
    ],
  },
  {
    path: ROUTES.STAFF,
    element: <ProtectedRoute allowedRoles={WORKSPACE_ROUTE_ROLES.staff} />,
    children: [
      {
        index: true,
        element: <StaffWorkspacePage />,
      },
    ],
  },
  {
    path: ROUTES.TEACHER,
    element: <ProtectedRoute allowedRoles={WORKSPACE_ROUTE_ROLES.teacher} />,
    children: [
      {
        index: true,
        element: <TeacherWorkspacePage />,
      },
    ],
  },
  {
    path: ROUTES.STUDENT,
    element: <ProtectedRoute allowedRoles={WORKSPACE_ROUTE_ROLES.student} />,
    children: [
      {
        index: true,
        element: <StudentWorkspacePage />,
      },
    ],
  },
]);
