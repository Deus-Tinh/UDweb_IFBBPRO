import { createBrowserRouter } from 'react-router-dom';
import { MainLayout, StaticLayout } from '@/layouts';
import { HomePage } from '@/pages/HomePage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { StaticPreviewPage } from '@/pages/StaticPreviewPage';
import { ROUTES } from '@/shared/constants';

export const router = createBrowserRouter([
  {
    path: ROUTES.HOME,
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <HomePage />,
      },
      {
        path: '*',
        element: <NotFoundPage />,
      },
    ],
  },
  {
    path: ROUTES.STATIC_PREVIEW,
    element: <StaticLayout />,
    children: [
      {
        index: true,
        element: <StaticPreviewPage />,
      },
    ],
  },
]);
