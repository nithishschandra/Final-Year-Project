import { api } from './api';
import type {
  AuthResponse,
  ChartConfig,
  ChartDataPayload,
  ChartRecommendation,
  ChartType,
  Dashboard,
  DashboardWidget,
  DataSource,
  Dataset,
  DatasetInsights,
  DatasetProfile,
  DatasetVersion,
  ModelRun,
  NLQueryResult,
  ReportItem,
  UserPreferences,
  UserSummary,
  Workspace,
  WorkspaceMember,
  WorkspaceOverview,
} from '../types';

export const cognivizApi = {
  // Auth
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    job_title?: string;
    organization?: string;
    workspace_name?: string;
  }) => api.post<AuthResponse>('/auth/register', payload).then((r) => r.data),

  login: (payload: { email: string; password: string }) =>
    api.post<AuthResponse>('/auth/login', payload).then((r) => r.data),

  logout: () => api.post('/auth/logout').then((r) => r.data),
  getMe: () => api.get<UserSummary>('/auth/me').then((r) => r.data),
  updateProfile: (payload: { full_name?: string; job_title?: string; organization?: string }) =>
    api.put<UserSummary>('/auth/profile', payload).then((r) => r.data),
  changePassword: (payload: { current_password: string; new_password: string }) =>
    api.post('/auth/change-password', payload).then((r) => r.data),
  getPreferences: () => api.get<UserPreferences>('/auth/preferences').then((r) => r.data),
  updatePreferences: (payload: Partial<UserPreferences> & { llm_api_key?: string }) =>
    api.put<UserPreferences>('/auth/preferences', payload).then((r) => r.data),

  // Workspaces
  listWorkspaces: () => api.get<Workspace[]>('/workspaces').then((r) => r.data),
  createWorkspace: (payload: { name: string; description?: string }) =>
    api.post<Workspace>('/workspaces', payload).then((r) => r.data),
  getOverview: (workspaceId?: string) =>
    api
      .get<WorkspaceOverview>('/workspaces/overview', {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then((r) => r.data),
  updateWorkspace: (workspaceId: string, payload: { name?: string; description?: string }) =>
    api.put<Workspace>(`/workspaces/${workspaceId}`, payload).then((r) => r.data),
  listMembers: (workspaceId: string) =>
    api.get<WorkspaceMember[]>(`/workspaces/${workspaceId}/members`).then((r) => r.data),
  addMember: (workspaceId: string, payload: { email: string; role_name: string }) =>
    api.post<WorkspaceMember>(`/workspaces/${workspaceId}/members`, payload).then((r) => r.data),

  // Data Sources
  listDataSources: (workspaceId?: string) =>
    api
      .get<DataSource[]>('/data-sources', {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then((r) => r.data),
  createDataSource: (payload: Record<string, unknown>) =>
    api.post<DataSource>('/data-sources', payload).then((r) => r.data),
  testDataSource: (sourceId: string) =>
    api
      .post<{
        success: boolean;
        status: string;
        message: string;
        latency_ms?: number;
        sample_tables: string[];
      }>(`/data-sources/${sourceId}/test`)
      .then((r) => r.data),
  importDataSource: (
    sourceId: string,
    payload: { dataset_name: string; table_or_endpoint?: string; query?: string; limit?: number },
  ) => api.post<Dataset>(`/data-sources/${sourceId}/import`, payload).then((r) => r.data),
  deleteDataSource: (sourceId: string) => api.delete(`/data-sources/${sourceId}`),

  // Datasets
  listDatasets: (workspaceId?: string) =>
    api
      .get<Dataset[]>('/datasets', {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then((r) => r.data),
  uploadDataset: (file: File, name?: string, description?: string, workspaceId?: string) => {
    const form = new FormData();
    form.append('file', file);
    if (name) form.append('name', name);
    if (description) form.append('description', description);
    if (workspaceId) form.append('workspace_id', workspaceId);
    return api
      .post<Dataset>('/datasets/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
  getDataset: (datasetId: string) => api.get<Dataset>(`/datasets/${datasetId}`).then((r) => r.data),
  previewDataset: (
    datasetId: string,
    params?: { offset?: number; limit?: number; search?: string; sort_by?: string; sort_dir?: string; version?: number },
  ) =>
    api
      .get<{
        dataset: Dataset;
        columns: Dataset['columns_metadata'];
        rows: Array<Record<string, unknown>>;
        total_rows: number;
      }>(`/datasets/${datasetId}/preview`, { params })
      .then((r) => r.data),
  listVersions: (datasetId: string) =>
    api.get<DatasetVersion[]>(`/datasets/${datasetId}/versions`).then((r) => r.data),
  profileDataset: (datasetId: string, force = false) =>
    api
      .post<DatasetProfile>(`/datasets/${datasetId}/profile`, null, { params: { force } })
      .then((r) => r.data),
  previewPreparation: (
    datasetId: string,
    steps: Array<{ operation: string; params: Record<string, unknown> }>,
  ) =>
    api
      .post<{
        before_shape: { rows: number; columns: number };
        after_shape: { rows: number; columns: number };
        columns: Dataset['columns_metadata'];
        preview_rows: Array<Record<string, unknown>>;
        applied_steps_summary: string[];
      }>(`/datasets/${datasetId}/prepare/preview`, { steps })
      .then((r) => r.data),
  applyPreparation: (
    datasetId: string,
    steps: Array<{ operation: string; params: Record<string, unknown> }>,
    notes: string,
  ) =>
    api
      .post<Dataset>(`/datasets/${datasetId}/prepare/apply`, { steps, notes })
      .then((r) => r.data),
  getInsights: (datasetId: string) =>
    api.get<DatasetInsights>(`/datasets/${datasetId}/insights`).then((r) => r.data),
  deleteDataset: (datasetId: string) => api.delete(`/datasets/${datasetId}`),

  // Visualizations
  listVisualizations: (workspaceId?: string) =>
    api
      .get('/visualizations', {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then((r) => r.data),
  renderChart: (datasetId: string, chartType: ChartType, config: ChartConfig) =>
    api
      .post<ChartDataPayload>('/visualizations/render', {
        dataset_id: datasetId,
        chart_type: chartType,
        config,
      })
      .then((r) => r.data),
  recommendCharts: (datasetId: string) =>
    api.get<ChartRecommendation[]>(`/visualizations/recommend/${datasetId}`).then((r) => r.data),
  saveVisualization: (payload: {
    workspace_id?: string;
    dataset_id: string;
    title: string;
    description?: string;
    chart_type: ChartType;
    config: ChartConfig;
    is_recommended?: boolean;
  }) => api.post('/visualizations', payload).then((r) => r.data),

  // Dashboards
  listDashboards: (workspaceId?: string) =>
    api
      .get<Dashboard[]>('/dashboards', {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then((r) => r.data),
  createDashboard: (payload: {
    workspace_id?: string;
    dataset_id?: string;
    title: string;
    description?: string;
  }) => api.post<Dashboard>('/dashboards', payload).then((r) => r.data),
  autoGenerateDashboard: (datasetId: string, title?: string, workspaceId?: string) =>
    api
      .post<Dashboard>('/dashboards/auto-generate', {
        dataset_id: datasetId,
        title,
        workspace_id: workspaceId,
      })
      .then((r) => r.data),
  renderDashboard: (dashboardId: string, filters?: Record<string, unknown>) =>
    api
      .post<{
        dashboard: Dashboard;
        rendered_widgets: Array<{ widget: DashboardWidget; data: ChartDataPayload }>;
        available_filters: Array<{ name: string; type: string; options?: string[] }>;
      }>(`/dashboards/${dashboardId}/render`, filters ?? null)
      .then((r) => r.data),
  updateDashboard: (
    dashboardId: string,
    payload: {
      title?: string;
      description?: string;
      global_filters?: Record<string, unknown>;
      widgets?: Array<{ id: string; grid_x: number; grid_y: number; grid_w: number; grid_h: number }>;
    },
  ) => api.put<Dashboard>(`/dashboards/${dashboardId}`, payload).then((r) => r.data),
  addDashboardWidget: (
    dashboardId: string,
    payload: {
      dataset_id?: string;
      widget_type: string;
      title: string;
      chart_type: ChartType;
      config: ChartConfig;
      grid_w?: number;
      grid_h?: number;
    },
  ) => api.post<Dashboard>(`/dashboards/${dashboardId}/widgets`, payload).then((r) => r.data),
  removeDashboardWidget: (dashboardId: string, widgetId: string) =>
    api.delete<Dashboard>(`/dashboards/${dashboardId}/widgets/${widgetId}`).then((r) => r.data),
  duplicateDashboard: (dashboardId: string) =>
    api.post<Dashboard>(`/dashboards/${dashboardId}/duplicate`).then((r) => r.data),
  deleteDashboard: (dashboardId: string) => api.delete(`/dashboards/${dashboardId}`),
  exportDashboardPdf: async (dashboardId: string, title: string) => {
    const res = await api.get(`/dashboards/${dashboardId}/export-pdf`, { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${title.replace(/\s+/g, '_')}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  },

  // NL Analytics
  askNaturalLanguage: (datasetId: string, question: string, workspaceId?: string) =>
    api
      .post<NLQueryResult>('/analytics/query', {
        dataset_id: datasetId,
        question,
        workspace_id: workspaceId,
      })
      .then((r) => r.data),
  listNLHistory: (workspaceId?: string, datasetId?: string) =>
    api
      .get<NLQueryResult[]>('/analytics/history', {
        params: { workspace_id: workspaceId, dataset_id: datasetId },
      })
      .then((r) => r.data),

  // Predictive ML
  listModelRuns: (workspaceId?: string) =>
    api
      .get<ModelRun[]>('/ml/runs', {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then((r) => r.data),
  trainModel: (payload: Record<string, unknown>) =>
    api.post<ModelRun>('/ml/train', payload).then((r) => r.data),
  predictSingle: (runId: string, features: Record<string, unknown>) =>
    api
      .post<{ target: string; prediction: unknown; probabilities?: Record<string, number> }>(
        `/ml/runs/${runId}/predict`,
        { features },
      )
      .then((r) => r.data),
  deleteModelRun: (runId: string) => api.delete(`/ml/runs/${runId}`),

  // Reports
  listReports: (workspaceId?: string) =>
    api
      .get<ReportItem[]>('/reports', {
        params: workspaceId ? { workspace_id: workspaceId } : undefined,
      })
      .then((r) => r.data),
  generateReport: (payload: {
    workspace_id?: string;
    dataset_id?: string;
    dashboard_id?: string;
    title: string;
    report_format: 'pdf' | 'xlsx';
    report_type: string;
  }) => api.post<ReportItem>('/reports/generate', payload).then((r) => r.data),
  downloadReport: async (report: ReportItem) => {
    const res = await api.get(`/reports/${report.id}/download`, { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${report.title.replace(/\s+/g, '_')}.${report.report_format}`;
    a.click();
    URL.revokeObjectURL(url);
  },
  deleteReport: (reportId: string) => api.delete(`/reports/${reportId}`),
};
