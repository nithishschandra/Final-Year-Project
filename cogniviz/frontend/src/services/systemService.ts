import { api } from './api';
import type { HealthResponse } from '../types/system';

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>('/health');
  return data;
}
