import { apiClient } from './client'
import { API_CONFIG } from './config'

export interface HealthResponse {
  status: string
  service: string
  version: string
  environment: string
}

export function getBackendHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiClient.get<HealthResponse>(`${API_CONFIG.v1Prefix}/health`, { signal })
}
