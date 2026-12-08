import type {
  SpecificationDetail,
  SpecificationSummary,
  SpecificationUploadResponse,
} from '../types/api'
import { apiClient } from './client'

export async function listSpecifications(params?: {
  limit?: number
  offset?: number
}): Promise<SpecificationSummary[]> {
  const response = await apiClient.get<SpecificationSummary[]>('/api/specifications', {
    params: {
      limit: params?.limit ?? 100,
      offset: params?.offset ?? 0,
    },
  })
  return response.data
}

export async function getSpecification(id: string): Promise<SpecificationDetail> {
  const response = await apiClient.get<SpecificationDetail>(`/api/specifications/${id}`)
  return response.data
}

export async function uploadSpecification(file: File, name?: string): Promise<SpecificationUploadResponse> {
  const formData = new FormData()
  formData.append('file', file)
  if (name?.trim()) {
    formData.append('name', name.trim())
  }

  const response = await apiClient.post<SpecificationUploadResponse>(
    '/api/specifications/upload',
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    },
  )
  return response.data
}

export async function deleteSpecification(id: string): Promise<void> {
  await apiClient.delete(`/api/specifications/${id}`)
}
