import type {
  ChangeDetail,
  CompatibilitySummaryResponse,
  ComparisonCreateRequest,
  ComparisonDetail,
  ComparisonSummary,
  RiskReportResponse,
} from '../types/api'
import { apiClient } from './client'

export async function compareSpecifications(
  payload: ComparisonCreateRequest,
): Promise<ComparisonDetail> {
  const response = await apiClient.post<ComparisonDetail>('/api/analyses/compare', payload)
  return response.data
}

export async function listAnalyses(params?: {
  limit?: number
  offset?: number
}): Promise<ComparisonSummary[]> {
  const response = await apiClient.get<ComparisonSummary[]>('/api/analyses', {
    params: {
      limit: params?.limit ?? 100,
      offset: params?.offset ?? 0,
    },
  })
  return response.data
}

export async function getAnalysis(id: string): Promise<ComparisonDetail> {
  const response = await apiClient.get<ComparisonDetail>(`/api/analyses/${id}`)
  return response.data
}

export async function getAnalysisChanges(
  id: string,
  compatibilityStatus?: string,
): Promise<ChangeDetail[]> {
  const response = await apiClient.get<ChangeDetail[]>(`/api/analyses/${id}/changes`, {
    params: compatibilityStatus ? { compatibility_status: compatibilityStatus } : undefined,
  })
  return response.data
}

export async function getAnalysisCompatibility(
  id: string,
): Promise<CompatibilitySummaryResponse> {
  const response = await apiClient.get<CompatibilitySummaryResponse>(
    `/api/analyses/${id}/compatibility`,
  )
  return response.data
}

export async function getAnalysisRisk(id: string): Promise<RiskReportResponse> {
  const response = await apiClient.get<RiskReportResponse>(`/api/analyses/${id}/risk`)
  return response.data
}
