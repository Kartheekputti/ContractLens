import axios from 'axios'
import type { ApiErrorBody } from '../types/api'

export class ApiClientError extends Error {
  status?: number
  code: string
  details?: unknown

  constructor(message: string, options?: { status?: number; code?: string; details?: unknown }) {
    super(message)
    this.name = 'ApiClientError'
    this.status = options?.status
    this.code = options?.code ?? 'UNKNOWN_ERROR'
    this.details = options?.details
  }
}

function isApiErrorBody(value: unknown): value is ApiErrorBody {
  if (!value || typeof value !== 'object') return false
  const record = value as Record<string, unknown>
  const error = record.error
  if (!error || typeof error !== 'object') return false
  const errorRecord = error as Record<string, unknown>
  return typeof errorRecord.message === 'string'
}

export function getErrorMessage(error: unknown, fallback = 'Something went wrong.'): string {
  if (error instanceof ApiClientError) {
    return error.message
  }

  if (axios.isAxiosError(error)) {
    if (!error.response) {
      if (error.code === 'ECONNABORTED') {
        return 'The request timed out. Please try again.'
      }
      return 'Unable to reach the ContractLens backend. Confirm the API is running and VITE_API_BASE_URL is correct.'
    }

    const data = error.response.data
    if (isApiErrorBody(data)) {
      return data.error.message
    }

    if (typeof data === 'string' && data.trim()) {
      return data
    }

    return `Request failed with status ${error.response.status}.`
  }

  if (error instanceof Error && error.message) {
    return error.message
  }

  return fallback
}

export function toApiClientError(error: unknown): ApiClientError {
  if (error instanceof ApiClientError) {
    return error
  }

  if (axios.isAxiosError(error)) {
    const data = error.response?.data
    if (isApiErrorBody(data)) {
      return new ApiClientError(data.error.message, {
        status: error.response?.status,
        code: data.error.code,
        details: data.error.details,
      })
    }

    return new ApiClientError(getErrorMessage(error), {
      status: error.response?.status,
      code: error.response ? 'HTTP_ERROR' : 'NETWORK_ERROR',
    })
  }

  return new ApiClientError(getErrorMessage(error))
}
