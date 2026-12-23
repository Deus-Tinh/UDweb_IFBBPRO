import { createBrowserRouter } from 'react-router-dom';
import { ProtectedRoute, WORKSPACE_ROUTE_ROLES } from '@/features/auth';
import { MainLayout, WorkspaceLayout } from '@/layouts';
import { AdminWorkspacePage } from '@/pages/AdminWorkspacePage';
import { ArchitecturePage } from '@/pages/ArchitecturePage';
import { ForbiddenPage } from '@/pages/ForbiddenPage';
import { HomePage } from '@/pages/HomePage';
import { LoginPage } from '@/pages/LoginPage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { PortalShellPage } from '@/pages/PortalShellPage';
import { StaffWorkspacePage } from '@/pages/StaffWorkspacePage';
import { StudentWorkspacePage } from '@/pages/StudentWorkspacePage';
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
        element: <WorkspaceLayout />,
        children: [
          {
            index: true,
            element: <StaffWorkspacePage />,
          },
        ],
      },
    ],
  },
  {
    path: ROUTES.TEACHER,
    element: <ProtectedRoute allowedRoles={WORKSPACE_ROUTE_ROLES.teacher} />,
    children: [
      {
        element: <WorkspaceLayout />,
        children: [
          {
            index: true,
            element: <TeacherWorkspacePage />,
          },
        ],
      },
    ],
  },
  {
    path: ROUTES.STUDENT,
    element: <ProtectedRoute allowedRoles={WORKSPACE_ROUTE_ROLES.student} />,
    children: [
      {
        element: <WorkspaceLayout />,
        children: [
          {
            index: true,
            element: <StudentWorkspacePage />,
          },
        ],
      },
    ],
  },
]);
