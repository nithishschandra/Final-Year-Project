export interface RoleSummary {
  id: string;
  name: string;
  description: string;
}

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  job_title: string;
  organization: string;
  is_active: boolean;
  role: RoleSummary | null;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserSummary;
  default_workspace_id: string;
}

export interface UserPreferences {
  id: string;
  user_id: string;
  theme: string;
  accent_color: string;
  default_chart_library: string;
  llm_provider: string;
  llm_model: string;
  llm_base_url: string;
  has_llm_api_key: boolean;
  ui_settings: Record<string, unknown>;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string;
  owner_id: string;
  settings: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceMember {
  id: string;
  user_id: string;
  role_name: string;
  user_email: string;
  user_name: string;
  created_at: string;
}

export interface ActivityItem {
  id: string;
  action_type: string;
  entity_type: string;
  entity_id: string;
  description: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface WorkspaceOverview {
  workspace: Workspace;
  stats: {
    datasets: number;
    dashboards: number;
    reports: number;
    data_sources: number;
  };
  recent_datasets: Array<{
    id: string;
    name: string;
    row_count: number;
    column_count: number;
    source_format: string;
    quality_score: number | null;
    updated_at: string;
  }>;
  recent_dashboards: Array<{
    id: string;
    title: string;
    is_auto_generated: boolean;
    widget_count: number;
    updated_at: string;
  }>;
  recent_reports: Array<{
    id: string;
    title: string;
    report_format: string;
    report_type: string;
    created_at: string;
  }>;
  data_sources: Array<{
    id: string;
    name: string;
    source_type: string;
    status: string;
    last_tested_at: string;
  }>;
  activity_history: ActivityItem[];
}

export interface DataSource {
  id: string;
  workspace_id: string;
  name: string;
  source_type: 'csv' | 'excel' | 'postgresql' | 'mysql' | 'mssql' | 'rest_api';
  host: string;
  port: number | null;
  database_name: string;
  username: string;
  base_url: string;
  config: Record<string, unknown>;
  status: string;
  last_tested_at: string;
  last_error: string;
  created_at: string;
  updated_at: string;
}

export interface ColumnMeta {
  name: string;
  dtype: string;
  semantic_type: 'numeric' | 'categorical' | 'datetime' | 'boolean' | 'text' | 'identifier' | 'geo';
  nullable: boolean;
  missing_count: number;
  missing_pct: number;
  unique_count: number;
  sample_values: unknown[];
}

export interface Dataset {
  id: string;
  workspace_id: string;
  data_source_id: string | null;
  name: string;
  description: string;
  source_format: string;
  original_filename: string;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  current_version: number;
  columns_metadata: ColumnMeta[];
  quality_score: number | null;
  created_at: string;
  updated_at: string;
}

export interface DatasetVersion {
  id: string;
  dataset_id: string;
  version_number: number;
  row_count: number;
  column_count: number;
  columns_metadata: ColumnMeta[];
  transformation_steps: Array<{ operation: string; params: Record<string, unknown> }>;
  notes: string;
  created_at: string;
}

export interface DatasetProfile {
  overview: {
    row_count: number;
    column_count: number;
    numeric_columns: number;
    categorical_columns: number;
    datetime_columns: number;
    missing_cells: number;
    missing_pct: number;
    duplicate_rows: number;
    duplicate_pct: number;
    total_outliers: number;
    quality_score: number;
    quality_dimensions: {
      completeness: number;
      uniqueness: number;
      outlier_cleanliness: number;
    };
  };
  columns: Array<{
    name: string;
    dtype: string;
    semantic_type: string;
    missing_count: number;
    missing_pct: number;
    unique_count: number;
    non_null_count: number;
    stats?: Record<string, number>;
    outliers?: { count: number; pct: number; lower_bound: number; upper_bound: number };
    distribution?: Array<{ range: string; count: number }>;
    top_values?: Array<{ value: string; count: number; pct: number }>;
    date_range?: { min: string; max: string };
  }>;
  correlations: { columns: string[]; matrix: number[][] };
  relationships: Array<Record<string, unknown>>;
}

export type ChartType =
  | 'bar'
  | 'line'
  | 'pie'
  | 'doughnut'
  | 'scatter'
  | 'histogram'
  | 'heatmap'
  | 'area'
  | 'box'
  | 'kpi'
  | 'geo';

export interface ChartFilter {
  column: string;
  operator: 'eq' | 'neq' | 'gt' | 'gte' | 'lt' | 'lte' | 'contains' | 'in';
  value: unknown;
}

export interface ChartConfig {
  x_column?: string | null;
  y_column?: string | null;
  y_columns?: string[];
  group_by?: string | null;
  aggregation: 'sum' | 'avg' | 'mean' | 'count' | 'min' | 'max' | 'median' | 'none';
  sort_order: 'asc' | 'desc' | 'none';
  limit: number;
  bins?: number;
  filters?: ChartFilter[];
  x_label?: string | null;
  y_label?: string | null;
}

export interface ChartDataPayload {
  chart_type: ChartType;
  empty?: boolean;
  error?: string;
  categories?: string[];
  series?: Array<{ name: string; data: Array<number | null> }>;
  rows?: Array<{ label: string; value: number }>;
  points?: Array<[number, number]>;
  groups?: string[];
  box_groups?: Array<{ name: string; values: number[] }>;
  x_categories?: string[];
  y_categories?: string[];
  matrix?: number[][];
  value?: number;
  formatted_value?: string;
  label?: string;
  row_count?: number;
  x_label?: string;
  y_label?: string;
}

export interface ChartRecommendation {
  title: string;
  chart_type: ChartType;
  reason: string;
  score: number;
  config: ChartConfig;
  preview_data: ChartDataPayload;
}

export interface DashboardWidget {
  id: string;
  dashboard_id: string;
  visualization_id: string | null;
  dataset_id: string | null;
  widget_type: string;
  title: string;
  chart_type: ChartType;
  config: ChartConfig;
  grid_x: number;
  grid_y: number;
  grid_w: number;
  grid_h: number;
  sort_order: number;
}

export interface Dashboard {
  id: string;
  workspace_id: string;
  dataset_id: string | null;
  title: string;
  description: string;
  summary: string;
  is_auto_generated: boolean;
  global_filters: Record<string, unknown>;
  layout_config: Record<string, unknown>;
  widgets: DashboardWidget[];
  created_at: string;
  updated_at: string;
}

export interface NLQueryResult {
  id: string;
  dataset_id: string;
  question: string;
  intent: string;
  provider_used: string;
  query_plan: Record<string, unknown>;
  answer_summary: string;
  result_payload: {
    rows?: Array<Record<string, unknown>>;
    findings?: Array<Record<string, unknown>>;
    metrics?: Record<string, unknown>;
  };
  chart_spec: {
    chart_type?: ChartType;
    title?: string;
    data?: ChartDataPayload;
  };
  created_at: string;
}

export interface DatasetInsights {
  dataset_name: string;
  executive_summary: string;
  overview: DatasetProfile['overview'];
  findings: Array<{ category: string; title: string; detail: string; severity: string }>;
  growth_trends: Array<Record<string, unknown>>;
  declining_trends: Array<Record<string, unknown>>;
  correlations: Array<Record<string, unknown>>;
  anomalies: Array<Record<string, unknown>>;
  recommendations: string[];
}

export interface ModelRun {
  id: string;
  workspace_id: string;
  dataset_id: string;
  task_type: 'regression' | 'classification' | 'clustering' | 'anomaly_detection' | 'forecasting';
  algorithm: string;
  target_column: string;
  feature_columns: string[];
  status: string;
  primary_metric_name: string;
  primary_metric_value: number | null;
  metrics: Record<string, unknown>;
  predictions_preview: Array<Record<string, unknown>>;
  chart_data: ChartDataPayload;
  summary: string;
  created_at: string;
}

export interface ReportItem {
  id: string;
  workspace_id: string;
  dataset_id: string | null;
  dashboard_id: string | null;
  title: string;
  report_format: 'pdf' | 'xlsx';
  report_type: string;
  file_size_bytes: number;
  executive_summary: string;
  report_metadata: Record<string, unknown>;
  created_at: string;
}
