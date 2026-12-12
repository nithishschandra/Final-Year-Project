import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from './layouts/AppLayout';
import AIAnalyticsChatPage from './pages/AIAnalyticsChatPage';
import AIInsightsPage from './pages/AIInsightsPage';
import CreateHubPage from './pages/CreateHubPage';
import DashboardEditorPage from './pages/DashboardEditorPage';
import DataPrepStudioPage from './pages/DataPrepStudioPage';
import DataSourceManagerPage from './pages/DataSourceManagerPage';
import DatasetExplorerPage from './pages/DatasetExplorerPage';
import LoginPage from './pages/LoginPage';
import MainOverviewPage from './pages/MainOverviewPage';
import PredictiveAnalyticsPage from './pages/PredictiveAnalyticsPage';
import RegisterPage from './pages/RegisterPage';
import ReportCenterPage from './pages/ReportCenterPage';
import SavedDashboardsPage from './pages/SavedDashboardsPage';
import SettingsPage from './pages/SettingsPage';
import UserProfilePage from './pages/UserProfilePage';
import VisualizationStudioPage from './pages/VisualizationStudioPage';
import WorkspacePage from './pages/WorkspacePage';
import { useAuthStore } from './stores/authStore';

function ProtectedRoute({ children }: { children: JSX.Element }) {
  const { token, user, initializing } = useAuthStore();
  if (initializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface-950 text-sm text-slate-400">
        Initializing Cogniviz Workspace...
      </div>
    );
  }
  if (!token || !user) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  const initialize = useAuthStore((s) => s.initialize);

  useEffect(() => {
    initialize();
  }, [initialize]);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        <Route
          path="/"
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<MainOverviewPage />} />
          <Route path="workspace" element={<WorkspacePage />} />
          <Route path="create" element={<CreateHubPage />} />
          <Route path="data-sources" element={<DataSourceManagerPage />} />
          <Route path="datasets" element={<DatasetExplorerPage />} />
          <Route path="datasets/:id" element={<DatasetExplorerPage />} />
          <Route path="prepare" element={<DataPrepStudioPage />} />
          <Route path="prepare/:id" element={<DataPrepStudioPage />} />
          <Route path="visualize" element={<VisualizationStudioPage />} />
          <Route path="ai-chat" element={<AIAnalyticsChatPage />} />
          <Route path="insights" element={<AIInsightsPage />} />
          <Route path="predict" element={<PredictiveAnalyticsPage />} />
          <Route path="dashboards" element={<SavedDashboardsPage />} />
          <Route path="dashboards/:id" element={<DashboardEditorPage />} />
          <Route path="reports" element={<ReportCenterPage />} />
          <Route path="profile" element={<UserProfilePage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
