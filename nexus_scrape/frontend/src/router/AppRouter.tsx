import { createBrowserRouter, Navigate } from 'react-router-dom';
import { Dashboard } from '@/pages/Dashboard';
import { Investigate } from '@/pages/Investigate';
import { EntityDetail } from '@/pages/EntityDetail';
import { Jobs } from '@/pages/Jobs';
import { Settings } from '@/pages/Settings';

export const AppRouter = createBrowserRouter([
  {
    path: '/',
    element: <Navigate to="/dashboard" replace />,
  },
  {
    path: '/dashboard',
    element: <Dashboard />,
  },
  {
    path: '/investigate',
    element: <Investigate />,
  },
  {
    path: '/entity/:entityId',
    element: <EntityDetail />,
  },
  {
    path: '/jobs',
    element: <Jobs />,
  },
  {
    path: '/settings',
    element: <Settings />,
  },
  {
    path: '*',
    element: <Navigate to="/dashboard" replace />,
  },
]);
