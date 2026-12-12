export interface HealthResponse {
  status: 'ok' | 'degraded';
  app: string;
  environment: string;
  database: 'connected' | 'unreachable';
}
