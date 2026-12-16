import { createBrowserRouter } from 'react-router-dom';
import { MainLayout, StaticLayout } from '@/layouts';
import { ArchitecturePage } from '@/pages/ArchitecturePage';
import { HomePage } from '@/pages/HomePage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { ROUTES } from '@/shared/constants';

export const router = createBrowserRouter([
  {
    path: ROUTES.HOME,
    element: <StaticLayout />,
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
    path: ROUTES.ARCHITECTURE,
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <ArchitecturePage />,
      },
    ],
  },
]);
